"""Exercise the cache with small real C++ builds in an isolated workspace."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import native_build as native


class NativeBuildTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.cache = self.base / 'cache'
        root = self.base / 'geometry'
        root.mkdir()
        self.header = root / 'bob_v2.hpp'
        self.header.write_text('#define VALUE 1\n')
        (self.base / 'render.cpp').write_text(
            '#include "geometry/bob_v2.hpp"\n#ifdef RENDER_BOB\nint main(){return VALUE;}\n#endif\n')
        self.clay = root / 'clay.cpp'
        self.clay.write_text('int main(){return 3;}\n')
        run = subprocess.run

        def capture_compile(command, **kwargs):
            if '-o' in command:
                kwargs['stderr'] = subprocess.PIPE
            return run(command, **kwargs)

        for override in (patch.object(native, 'ROOT', root),
                         patch.dict(os.environ, CLAY_CACHE_DIR=str(self.cache), CLAY_NO_CACHE='0'),
                         patch.object(subprocess, 'run', side_effect=capture_compile)):
            override.start()
            self.addCleanup(override.stop)

    def compile_count(self):
        return sum('-o' in call.args[0] for call in subprocess.run.call_args_list)

    def build(self, target):
        work = Path(tempfile.mkdtemp(dir=self.base))
        return native.build_native(target, work)

    def test_parallel_requests_and_private_output(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            outputs = list(pool.map(self.build, ['clay'] * 4))
        self.assertEqual(self.compile_count(), 1)
        self.assertEqual(len({path.read_bytes() for path in outputs}), 1)
        self.assertEqual(len({path.stat().st_ino for path in outputs}), 4)
        self.assertTrue(all(os.access(path, os.X_OK) for path in outputs))
        outputs[0].write_bytes(b'corrupt job')
        self.assertEqual(outputs[1].read_bytes(), self.build('clay').read_bytes())
        self.assertEqual(self.compile_count(), 1)

    def test_source_header_flags_and_environment(self):
        self.assertEqual(subprocess.run([self.build('render')]).returncode, 1)
        self.header.write_text('#define VALUE 2\n')
        self.assertEqual(subprocess.run([self.build('render')]).returncode, 2)
        self.build('clay')
        self.build('render')
        self.assertEqual(self.compile_count(), 3)
        self.clay.write_text('int main(){return 4;}\n')
        self.assertEqual(subprocess.run([self.build('clay')]).returncode, 4)
        with patch.object(native, 'FLAGS', (*native.FLAGS, '-DTEST')):
            self.build('clay')
            os.environ['LIBRARY_PATH'] = str(self.base)
            self.build('clay')
        self.assertEqual(self.compile_count(), 6)

    def test_corrupt_entry_and_disable(self):
        binary = self.build('clay').read_bytes()
        next(self.cache.iterdir()).write_bytes(b'broken')
        self.assertEqual(self.build('clay').read_bytes(), binary)
        self.assertEqual(self.build('clay').read_bytes(), binary)
        self.assertEqual(self.compile_count(), 2)
        os.environ['CLAY_NO_CACHE'] = '1'
        self.assertEqual(self.build('clay').read_bytes(), binary)
        self.assertEqual(self.compile_count(), 3)

    def test_unsafe_cache_falls_back_without_writing(self):
        self.cache.mkdir(mode=0o700)
        self.cache.chmod(0o777)
        self.build('clay')
        self.assertEqual(list(self.cache.iterdir()), [])
        self.cache.chmod(0o700)
        self.build('clay')
        slot = next(self.cache.iterdir())
        slot.unlink()
        slot.symlink_to(self.clay)
        source = self.clay.read_bytes()
        self.build('clay')
        self.assertEqual(self.clay.read_bytes(), source)
        self.assertEqual(self.compile_count(), 3)

    def test_failed_compile_does_not_poison_cache(self):
        binary = self.build('clay').read_bytes()
        original = self.clay.read_bytes()
        self.clay.write_text('int main(){bad syntax}\n')
        with self.assertRaises(subprocess.CalledProcessError):
            self.build('clay')
        self.clay.write_bytes(original)
        self.assertEqual(self.build('clay').read_bytes(), binary)
        self.assertEqual(self.compile_count(), 2)


if __name__ == '__main__':
    unittest.main()
