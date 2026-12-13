"""Render a Scout selection with the kitchen V1 shaders, using an existing V1 k.bin."""
import argparse
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('selection', type=Path)
parser.add_argument('out', type=Path)
parser.add_argument('--shot', type=int, help='One-based index. Default renders all.')
parser.add_argument('--size', type=int, default=1920)
args = parser.parse_args()
here = Path(__file__).resolve().parent
source = here / 'dist/scene.json'
manifest = json.loads(source.read_text())
data = json.loads(args.selection.read_text())
if (manifest.get('preset') != 'kitchen-v1' or data.get('format') != 'opus-scout/1'
        or manifest['sceneId'] != data.get('sceneId') or data.get('frame') not in (None, 360)):
    raise ValueError('Use the V1 kitchen build and its own camera file')
if not 128 <= args.size <= 4096 or not 1 <= len(data['shots']) <= 100:
    raise ValueError('Invalid image size or camera count')
cache = (here / 'dist/kitchen/k.bin').resolve(strict=True)
jobs, ids = [], []
for i, s in enumerate(data['shots'], 1):
    if args.shot is not None and args.shot != i:
        continue
    a = s['aspect']
    if not .05 <= a <= 20 or len(s['position']) != 3 or len(s['target']) != 3:
        raise ValueError('Invalid shot')
    w, h = round(args.size * min(1, a)), round(args.size * min(1, 1/a))
    fields = [w,h,*s['position'],*s['target'],s['focal'],s['shiftX'],s['shift'],s['near']]
    if not all(math.isfinite(x) for x in fields) or not 1 <= s['focal'] <= 1000:
        raise ValueError('Invalid parameters')
    jobs.append(' '.join(map(str, fields)))
    ids.append(i)
if not jobs:
    raise ValueError('Shot index out of range')
dest = args.out.resolve()
dest.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    cwd = Path(tmp)
    (cwd / 'k.bin').symlink_to(cache)
    subprocess.run(['g++',here/'still.cpp','-o','still','-O3','-march=native','-std=c++17',
                    '-ffast-math','-fopenmp','-l:libembree4.so.4'],cwd=cwd,check=True)
    subprocess.run(['./still'],text=True,input='\n'.join(jobs)+'\n',cwd=cwd,check=True,
                   env={'OMP_NUM_THREADS':'9',**os.environ})
    for j, i in enumerate(ids, 1):
        subprocess.run(['ffmpeg','-v','error','-n','-i',f'{j}.ppm','-frames:v','1','-update','1',
                        dest/f'Scout-{i:02}.png'],cwd=cwd,check=True)
