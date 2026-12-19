"""Measure repeatable end-to-end Bob still batches. Use the same host for comparisons."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

from bob_review import ROOT


def measure(args):
    env = dict(os.environ, OMP_NUM_THREADS=str(args.threads), OPENBLAS_NUM_THREADS='1',
               OPUS_NO_CACHE='0')
    fixture = hashlib.sha256(args.glb.read_bytes()).hexdigest()
    palette = hashlib.sha256(args.materials.read_bytes()).hexdigest() if args.materials else None
    settings = dict(glb=fixture, materials=palette, size=args.size, threads=args.threads,
                    quality=args.quality, samples=args.samples, shot=args.shot)
    cmd = [sys.executable, ROOT/'render_v2.py', args.glb, '--size', str(args.size),
           '--samples', str(args.samples), '--quality', args.quality]
    if args.shot:
        cmd.extend(['--shot', str(args.shot)])
    if args.materials:
        cmd.extend(['--materials', args.materials])
    with tempfile.TemporaryDirectory() as folder:
        env['OPUS_CACHE_DIR'] = str(Path(folder)/'cache')
        times = []
        for attempt in range(args.runs+1):
            with tempfile.TemporaryDirectory(dir=folder) as work:
                start = time.perf_counter()
                result = subprocess.run(cmd+['--out', work], env=env, stderr=subprocess.PIPE,
                                        stdout=subprocess.DEVNULL, text=True)
                times.append(time.perf_counter()-start)
                if result.returncode or result.stderr.count('static scene ready') != 1:
                    raise RuntimeError(result.stderr)
                hashes = [hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in sorted(Path(work).glob('*.png'))]
                if not attempt:
                    expected = hashes
                if not hashes or hashes != expected:
                    raise ValueError('Inconsistent images between repetitions')
    return dict(settings=settings, cold_s=times[0], warm_s=times[1:],
                median_s=statistics.median(times[1:]), png_sha256=expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('glb', type=Path)
    parser.add_argument('--materials', type=Path)
    parser.add_argument('--shot', type=int)
    parser.add_argument('--size', type=int, default=640)
    parser.add_argument('--samples', type=int, default=14)
    parser.add_argument('--quality', choices=['studio','realistic'], default='realistic')
    parser.add_argument('--threads', type=int, default=8)
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--against', type=Path, help='Previous JSON from the same machine')
    parser.add_argument('--max-slowdown', type=float, default=.20)
    args = parser.parse_args()
    if args.threads < 1 or args.runs < 1 or not 0 <= args.max_slowdown < 100:
        parser.error('Invalid threads, repetitions or slowdown')
    result = measure(args)
    print(json.dumps(result, indent=2))
    if args.against:
        baseline = json.loads(args.against.read_text())
        if baseline['settings'] != result['settings']:
            parser.error('Different benchmark inputs')
        if result['median_s'] > baseline['median_s']*(1+args.max_slowdown):
            raise SystemExit('Warm render time exceeded the regression budget')


if __name__ == '__main__':
    main()
