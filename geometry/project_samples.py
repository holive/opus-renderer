"""Find interior samples from calibrated reference cameras using the native V2 first hit."""
from fnmatch import fnmatchcase
import json
from pathlib import Path
import struct
import subprocess
import tempfile

import numpy as np
from PIL import Image

from bob_review import read_glb
from native_build import build_native
from render_v2 import dimensions, embedded, write_cache


def patches(labels, names, patterns, image, scale):
    from scipy.ndimage import distance_transform_cdt, find_objects

    # A distance to the nearest outside pixel of r guarantees an interior square
    # of radius r-1. Leave extra space for imprecise camera alignment.
    selected = {}
    for index, region in enumerate(find_objects(labels, max_label=len(names)), 1):
        name = names[index-1]
        if region is None:
            continue
        # As in overrides(), the last matching rule owns the part.
        key = next((k for k in reversed(patterns) if fnmatchcase(name, k)), None)
        if key is None:
            continue
        mask = labels[region] == index
        dist = distance_transform_cdt(np.pad(mask, 1), metric='chessboard')
        i, j = np.unravel_index(dist.argmax(), dist.shape)
        radius = int(dist[i, j])
        if radius < 10:
            continue
        x, y = j-1+region[1].start, i-1+region[0].start
        half = int(radius*.65)
        box = [round(float(n)*s) for n,s in zip((x-half,y-half,x+half,y+half), scale*2)]
        if radius > selected.get(key, (0,))[0]:
            selected[key] = radius, dict(image=image, box=box, part=name)
    return {key: pair[1] for key,pair in selected.items()}


def project(config, folder, glb):
    if glb.stat().st_size > 100*1024**2:
        raise ValueError('GLB exceeds 100 MiB')
    doc, binary = read_glb(glb)
    names = [node['name'] for node in doc['nodes'] if 'mesh' in node]
    cameras = {name:(ratio,params) for name,ratio,(params,ortho) in embedded(doc) if not ortho}
    needed = {key: [] for key, obj in config['objects'].items()
              if obj.get('finish') != 'mirror' and not obj.get('samples')}
    if not needed:
        return
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        # V2 assigns a separate material index to every mesh, in node order.
        neutral = work/'neutral.json'
        neutral.write_text(json.dumps(dict(materials=dict(base=dict(color='#FFFFFF')),
                                           parts={'*':'base'})))
        write_cache(work, doc, binary, neutral)
        exe = build_native('render', work)
        for camera, image in config['views'].items():
            if camera not in cameras:
                raise ValueError(f'Unknown perspective camera {camera}')
            ratio, params = cameras[camera]
            with Image.open(folder/image) as im:
                width, height = im.size
            if abs(width-height*ratio) > 2*max(1,ratio):
                raise ValueError(f'Aspect ratio mismatch for {camera}')
            w, h = dimensions(min(2048, max(width,height)), ratio)
            result = subprocess.run([exe, '--part-ids'], cwd=work, check=True,
                                    input=struct.pack('<16f3i', *params, w,h,0),
                                    stdout=subprocess.PIPE)
            labels = np.frombuffer(result.stdout, '<i4').reshape(h,w)
            visible = patches(labels, names, config['objects'], image, (width/w,height/h))
            for pattern, sample in visible.items():
                if pattern in needed:
                    needed[pattern].append(sample)
    for pattern,samples in needed.items():
        if not samples:
            raise ValueError(f'No clear view of {pattern}. Supply manual samples.')
        config['objects'][pattern]['samples'] = samples
