"""Reuse the Linux or macOS Bob executables. Scene data always lives in the job folder."""
import fcntl
import hashlib
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
FLAGS = ('-std=c++17', '-O3', '-fopenmp')
EMBREE = 'libembree4.so.4'


def _key(compiler, command, sources):
    def query(flag):
        try:
            return subprocess.check_output([compiler, flag], text=True).strip()
        except subprocess.CalledProcessError as error:
            raise OSError('Cannot identify build tools') from error

    def identity(path):
        path = Path(path).resolve(strict=True)
        info = path.stat()
        return str(path), info.st_size, info.st_mtime_ns, info.st_ctime_ns

    env = tuple(os.getenv(k) for k in ('PATH', 'GCC_EXEC_PREFIX', 'COMPILER_PATH',
                                        'CPATH', 'CPLUS_INCLUDE_PATH', 'LIBRARY_PATH',
                                        'LD_LIBRARY_PATH', 'LD_PRELOAD'))
    if sys.platform == 'darwin':
        tools = [compiler, *[p for p in command if str(p).endswith('.dylib')]]
        inputs = (command, env, os.uname().machine, query('--version'),
                  os.getenv('SDKROOT'), os.getenv('MACOSX_DEPLOYMENT_TARGET'),
                  [identity(tool) for tool in tools])
    else:
        tools = [compiler, query('-print-prog-name=cc1plus')]
        tools += [query('-print-file-name=' + lib) for lib in (EMBREE, 'libgomp.so', 'libstdc++.so')]
        inputs = (command, env, os.uname().machine, query('-dumpmachine'), query('-dumpfullversion'),
                  [identity(tool) for tool in tools])
    key = hashlib.sha256(repr(inputs).encode())
    for path in sources:
        key.update(hashlib.sha256(path.read_bytes()).digest())
    return key.digest()


def _slot(target):
    root = os.getenv('CLAY_CACHE_DIR')
    if not root:
        base = os.getenv('XDG_CACHE_HOME') or Path.home() / '.cache'
        root = Path(base) / 'clay-renderer'
    folder = Path(root)
    if not folder.is_absolute():
        raise OSError('Cache path must be absolute')
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory = os.open(folder, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(directory)
        if info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise OSError('Unsafe cache directory')
        flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
        fd = os.open(f'clay-{target}-v1.cache', flags, 0o600, dir_fd=directory)
    finally:
        os.close(directory)
    info = os.fstat(fd)
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
            or info.st_nlink != 1 or info.st_mode & 0o077):
        os.close(fd)
        raise OSError('Unsafe cache entry')
    return os.fdopen(fd, 'r+b')


def build_native(target, work):
    """Place a private executable in work, falling back to the normal build on cache errors."""
    source = {'render': ROOT.parent / 'render.cpp', 'clay': ROOT / 'clay.cpp'}[target]
    sources = [source, ROOT / 'bob_v2.hpp'] if target == 'render' else [source]
    if sys.platform == 'darwin':
        # Apple Clang uses Homebrew's OpenMP headers and runtime. Keep FP
        # contraction disabled to match the generic Linux x86-64 build.
        prefix = os.getenv('HOMEBREW_PREFIX') or ('/opt/homebrew' if os.uname().machine == 'arm64'
                                                   else '/usr/local')
        opt = Path(prefix) / 'opt'
        compiler = shutil.which('clang++') or 'clang++'
        command = [compiler, *[f for f in FLAGS if f != '-fopenmp'],
                   '-ffp-contract=off', '-Xpreprocessor', '-fopenmp',
                   '-I', opt / 'libomp/include']
        libraries = [opt / 'libomp/lib/libomp.dylib', opt / 'embree/lib/libembree4.4.dylib']
    else:
        compiler = shutil.which('g++') or 'g++'
        command = [compiler, *FLAGS]
        libraries = ['-l:' + EMBREE]
    if target == 'render':
        command.append('-DRENDER_BOB')
    command.extend([source, *libraries, '-o'])
    output = work / target

    def compile_job():
        subprocess.run([*command, output], check=True)
        return output

    if os.getenv('CLAY_NO_CACHE') == '1':
        return compile_job()
    compiled = False
    try:
        with _slot(target) as slot:
            # One slot per target bounds disk use. Readers wait for the first build.
            fcntl.flock(slot, fcntl.LOCK_EX)
            key = _key(compiler, command, sources)
            signature, binary = slot.read(32), slot.read()
            if binary and signature == hashlib.sha256(key + binary).digest():
                output.write_bytes(binary)
                output.chmod(0o700)
                return output
            compile_job()
            compiled = True
            # Never publish a binary built while its sources were changing.
            if key == _key(compiler, command, sources):
                binary = output.read_bytes()
                slot.seek(0)
                slot.write(hashlib.sha256(key + binary).digest() + binary)
                slot.truncate()
    except (OSError, RuntimeError):
        if not compiled:
            return compile_job()
    return output
