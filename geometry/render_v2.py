"""Render a static Bob review with V2, from its calibrated cameras or a Scout export."""
import argparse
from fnmatch import fnmatchcase
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

import numpy as np
from PIL import Image

from bob_review import EQUIRECTANGULAR, camera, parse_glb, triangles
from native_build import build_native

FINISH = dict(plain=0, wall=1, wood=2, wood_horizontal=3, stone=4, tile=5,
              reeded=6, glass=7, light=8, metal=9, sky=10, floor=12, mirror=13)


def bounded(value, lo, hi):
    if type(value) not in (int, float) or not lo <= value <= hi:
        raise ValueError(f'Expected a number in [{lo}, {hi}]')
    return value


def color(values):
    r, g, b = values
    return tuple(bounded(v, 0, 1) for v in (r, g, b))


def material(src):
    pbr = src['pbrMetallicRoughness']
    rgb = color(pbr['baseColorFactor'][:3])
    metallic = bounded(pbr['metallicFactor'], 0, 1)
    rough = bounded(pbr['roughnessFactor'], 0, 1)
    trans = src.get('extensions', {}).get('KHR_materials_transmission', {})
    emission = color(src.get('emissiveFactor', [0]*3))
    if any(emission):
        return (*emission, 0, FINISH['light'])
    if trans.get('transmissionFactor', 0) > 0:
        return (*rgb, .05, FINISH['glass'])
    wood = src.get('extras', {}).get('bob_shader') == 'wood'
    kind = 'metal' if metallic > .5 else 'wood' if wood else 'plain'
    spec = (.04 + .82*metallic) * (1 - .7*rough)
    return (*rgb, spec, FINISH[kind])


def expand_parts(rules, names):
    """Resolve exact names and ordered wildcards to one value per mesh."""
    assignments = {}
    for pattern, value in rules.items():
        matches = ([pattern] if pattern in names else
                   [n for n in names if fnmatchcase(n, pattern)])
        if not matches:
            raise ValueError(f'No part matches {pattern}')
        for name in matches:
            assignments[name] = value
    return assignments


def overrides(path, names):
    if not path:
        return {}
    data = json.loads(path.read_text(encoding='utf8'))
    palette = {}
    for key, item in data['materials'].items():
        hex_color = item['color']
        if not re.fullmatch('#[0-9a-fA-F]{6}', hex_color):
            raise ValueError(f'Invalid #RRGGBB color for {key}')
        rgb = [(v/255)**2.2 for v in bytes.fromhex(hex_color[1:])]
        finish = item.get('finish', 'plain')
        if finish == 'mirror':
            if 'specular' in item:
                raise ValueError(f'Use reflectivity instead of specular for mirror {key}')
            strength = item.get('reflectivity', .92)
        else:
            if 'reflectivity' in item:
                raise ValueError(f'Reflectivity requires mirror finish for {key}')
            strength = item.get('specular', .03)
        palette[key] = (*rgb, bounded(strength, 0, 1), FINISH[finish])
    return expand_parts({pattern: palette[key] for pattern, key in data['parts'].items()}, names)


def write_cache(work, doc, binary, finishes, *, styles=None):
    # V2's in-memory layout is little endian. Use one identity group and
    # a static pose; the primary rays get the calibrated projection separately.
    nodes = [n for n in doc['nodes'] if 'mesh' in n]
    names = {n['name'] for n in nodes}
    indices = [n['mesh'] for n in nodes]
    if (not names or len(names) != len(nodes) or
            any(type(i) is not int for i in indices) or
            sorted(indices) != list(range(len(doc['meshes'])))):
        raise ValueError('Expected named, distinct Bob meshes')
    for n in doc['nodes']:
        if 'children' in n and (n.get('name') != 'Glazing' or set(n) != {'name','children'}):
            raise ValueError('Unsupported group transform')
    custom = overrides(finishes, names) if styles is None else styles
    items, count = [], 0
    for name, points, ns, prim in triangles(doc, binary, normals=True):
        count += len(points)
        if count > 3000000 or np.abs(points).max() > 1e6:
            raise ValueError('Scene exceeds the static review limits')
        style = custom.get(name) or material(doc['materials'][prim['material']])
        items.append((points, ns, style))
    with (work/'k.bin').open('wb') as f:
        f.write(struct.pack('<3i', len(items), 1, len(items)))
        for _, _, style in items:
            f.write(struct.pack('<5f', *style))
        for i, (points, ns, _) in enumerate(items):
            f.write(struct.pack('<4i', 0, i, 3*len(points), len(points)))
            f.write(points.astype('<f4', copy=False).tobytes())
            f.write(np.arange(3*len(points), dtype='<i4').tobytes())
            f.write(ns.astype('<f4', copy=False).tobytes())
        f.write(struct.pack('<14f', 0,-1,0, 0,0,0, 36, 0,0,0,0, 1,1,1)*360)
    return count


def surface_maps(work, doc, binary, overrides_by_name, manifest):
    """Read Bob's embedded RGB maps and split UVs in write_cache triangle order."""
    import io
    nodes = [node for node in doc['nodes'] if 'mesh' in node]
    maps, bindings = {}, []
    pixels = 0

    def buffer(index):
        view = doc['bufferViews'][index]
        start, size = view.get('byteOffset', 0), view['byteLength']
        if (view.get('buffer', 0) != 0 or 'byteStride' in view or
                start < 0 or size < 0 or start + size > len(binary)):
            raise ValueError('Invalid embedded texture buffer')
        return memoryview(binary)[start:start+size]

    def array(index, uv):
        acc = doc['accessors'][index]
        layout = ('VEC2', 5126) if uv else ('SCALAR', 5125)
        if ((acc['type'], acc['componentType']) != layout or 'sparse' in acc
                or not 0 < acc['count'] <= 9_000_000 or acc.get('byteOffset', 0) < 0):
            raise ValueError('Expected packed Bob UVs and indices')
        return np.frombuffer(buffer(acc['bufferView']), '<f4' if uv else '<u4',
                             acc['count'] * (2 if uv else 1), acc.get('byteOffset', 0))

    # A named palette override replaces the entire finish, including the map.
    with (work/'viewport.bin').open('wb') as out:
        for part, node in enumerate(nodes):
            if node['name'] in overrides_by_name:
                continue
            prim, = doc['meshes'][node['mesh']]['primitives']
            src = doc['materials'][prim['material']]
            pbr = src['pbrMetallicRoughness']
            ref = pbr.get('baseColorTexture')
            if ref is None:
                continue
            kind = material(src)[-1]
            if kind == FINISH['glass'] or (kind == FINISH['light'] and manifest['quality'] != 'viewport'):
                continue
            texture = doc['textures'][ref['index']]
            if ref.get('texCoord', 0) != 0 or 'extensions' in ref or 'sampler' in texture:
                raise ValueError('V2 expects the default Bob texture sampler and TEXCOORD_0')
            source = texture['source']
            if source not in maps:
                img = doc['images'][source]
                with Image.open(io.BytesIO(buffer(img['bufferView'])), formats=['PNG','JPEG']) as image:
                    size = image.width*image.height
                    if pixels + size > 32_000_000 and manifest['quality'] != 'viewport':
                        manifest.setdefault('textureBudgetFallback', []).append(node['name'])
                        continue
                    pixels += size
                    if pixels > 32_000_000 or image.mode != 'RGB':
                        raise ValueError('Expected opaque RGB maps, at most 32 megapixels in total')
                    maps[source] = len(maps)
                    out.write(struct.pack('<iii', -1, image.width, image.height))
                    out.write(image.tobytes())
            uv = array(prim['attributes']['TEXCOORD_0'], True).reshape(-1, 2)
            ids = array(prim['indices'], False)
            if ids.max() >= len(uv) or not np.isfinite(uv).all() or np.abs(uv).max() > 1e6:
                raise ValueError('Invalid texture coordinates')
            out.write(struct.pack('<iii', part, maps[source], len(ids)))
            out.write(uv[ids].tobytes())
            bindings.append(node['name'])
        out.write(struct.pack('<iii', -2, 0, 0))
    return bindings


def embedded(doc):
    for node in doc['nodes']:
        if 'camera' not in node:
            continue
        cam = doc['cameras'][node['camera']]
        ext = cam['extras']
        ratio = ext['width']/ext['height']
        matrix = np.asarray(node['matrix'], dtype=float).reshape((4,4), order='F')
        # glTF camera axes are +X right, +Y up and -Z forward.
        axes = matrix[[0,2,1], :]*np.array([[1],[-1],[1]])
        basis = axes[:, :3]
        if (not np.isfinite(matrix).all() or not np.allclose(matrix[3], [0,0,0,1]) or
                not np.allclose(basis.T @ basis, np.eye(3), atol=1e-5) or np.linalg.det(basis) < 0):
            raise ValueError('Invalid camera matrix')
        right, up, back, eye = axes.T
        params = dict(eye=eye, target=eye-back, up=up, shift=[ext['shiftX'],ext['shiftY']])
        lens = cam[cam['type']]
        params['near'] = lens['znear']
        if cam['type']=='orthographic':
            params['ortho'] = 2*lens['xmag']
        else:
            params['lens'] = 18/(ratio*math.tan(lens['yfov']/2))
        yield node['name'], ratio, camera(params)


def scout(path, scene_id):
    data = json.loads(path.read_text(encoding='utf8'))
    return scout_views(data, scene_id)


def scout_views(data, scene_id):
    if data['sceneId'] != scene_id:
        raise ValueError('Scout sceneId does not match this GLB')
    # Older v1 exports have a vendor prefix.
    if not re.fullmatch(r'(?:[a-z]+-)?scout/1', str(data.get('format'))):
        raise ValueError('Expected a Scout v1 camera export')
    required = dict(frame=None, metersPerUnit=1,
                    units='meters', up='Z', sensorFit='AUTO', sensorMM=36, far=500)
    if any(data[k] != value for k,value in required.items()):
        raise ValueError('Use a static, metre-scale Scout Web export')
    if not 1 <= len(data['shots']) <= 100:
        raise ValueError('Choose 1 to 100 Scout shots')
    for shot in data['shots']:
        name = shot['name']
        if not isinstance(name, str) or not name.strip() or len(name) > 120:
            raise ValueError('Invalid Scout camera name')
        for key in ('position', 'target'):
            point = shot[key]
            if (not isinstance(point, list) or len(point) != 3 or
                    any(type(x) not in (int, float) or not abs(x) < 1e6 for x in point)):
                raise ValueError('Invalid Scout coordinates')
        delta = np.subtract(shot['target'], shot['position'])
        length = np.linalg.norm(delta)
        if length < .001 or abs(delta[2]) > .9999*length:
            raise ValueError('Invalid Scout direction')
        ratio = bounded(shot['aspect'], .05, 20)
        # Scout measures focal length and shifts on the longer edge.
        gate = min(1, ratio)
        shifts = [bounded(shot[k], -5, 5)/gate for k in ('shiftX','shift')]
        params = dict(eye=shot['position'], target=shot['target'], shift=shifts,
                      lens=bounded(shot['focal'], 1, 1000)/gate,
                      near=bounded(shot['near'], .001, 499))
        yield name, ratio, camera(params)


def dimensions(size, ratio):
    bounded(ratio, .05, 20)
    return math.floor(size*min(1, ratio) + .5), math.floor(size/max(1, ratio) + .5)


def panorama_camera(params):
    """Keep the eye and azimuth, level the horizon and discard lens shifts."""
    x, y, z = params[:3]
    dx, dy = params[9:11]
    if math.hypot(dx, dy) < 1e-6:
        raise ValueError('Panorama needs a camera with a horizontal heading')
    level, _ = camera(dict(eye=(x, y, z), target=(x+dx, y+dy, z), lens=36))
    return level, EQUIRECTANGULAR


def validate_daylight(daylight):
    if (len(daylight) != 3 or not all(math.isfinite(x) and abs(x) <= 1e4 for x in daylight)
            or math.hypot(*daylight) < .0001):
        raise ValueError('Daylight requires a finite, nonzero direction')
    return daylight


def mirror_report(work, manifest):
    if manifest['quality'] != 'viewport' or not manifest.get('mirrorParts'):
        return
    for i, shot in enumerate(manifest['shots'], 1):
        total, missed, capped = map(int, (work/f'{i}.ppm.mirrors').read_text().split())
        shot['mirrorSamples'] = dict(total=total, background=missed, bounceLimit=capped)


def incremental(command, stream, work, out, manifest):
    """Keep complete PNGs visible if a later shot fails. Publish the manifest last."""
    from concurrent.futures import ThreadPoolExecutor
    out.mkdir(exist_ok=True)
    (work/'plan.json').write_text(json.dumps(manifest))
    (work/'plan.json').rename(out/'plan.json')
    shots = manifest['shots']

    def encode(index):
        shot = shots[index-1]
        path = work/shot['file']
        with Image.open(work/f'{index}.ppm') as image:
            if image.size != (shot['width'], shot['height']):
                raise ValueError('Unexpected frame dimensions')
            image.save(path)
        path.rename(out/shot['file'])
        (work/f'{index}.ppm').unlink()

    with ThreadPoolExecutor(max_workers=1) as encoder:
        with subprocess.Popen(command, cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              env=dict(os.environ, BOB_FRAME_EVENTS='1')) as proc:
            try:
                proc.stdin.write(stream)
                proc.stdin.close()
                pending = []
                for line in proc.stdout:
                    index = len(pending)+1
                    if index > len(shots) or line != f'{index}\n'.encode():
                        raise ValueError('Invalid V2 frame event')
                    pending.append(encoder.submit(encode, index))
                if proc.wait():
                    raise subprocess.CalledProcessError(proc.returncode, command)
                for future in pending:
                    future.result()
                if len(pending) != len(shots):
                    raise ValueError('Missing V2 frames')
            except BaseException:
                proc.kill()
                raise
    mirror_report(work, manifest)
    (work/'manifest.json').write_text(json.dumps(manifest))
    (work/'manifest.json').rename(out/'manifest.json')


def render(args):
    validate_daylight(args.daylight)
    width = getattr(args, 'edge_width', None)
    contrast = getattr(args, 'face_contrast', None)
    background = getattr(args, 'background', None)
    if getattr(args, 'quality', None) == 'viewport':
        width = bounded(1.0 if width is None else width, 0, 3)
        contrast = bounded(.12 if contrast is None else contrast, 0, 1)
        background = '#3e3e3e' if background is None else background
        if not re.fullmatch('#[0-9a-fA-F]{6}', background):
            raise ValueError('Expected a viewport background in #RRGGBB')
    elif any(v is not None for v in (width, contrast, background)):
        raise ValueError('Edge width, face contrast and background require --quality viewport')
    panorama = getattr(args, 'panorama', False)
    size = args.size if args.size is not None else (4096 if panorama else 1920)
    bounded(size, 64, 8192 if panorama else 4096)
    if panorama and size % 2:
        raise ValueError('Panorama width must be even')
    out = args.out.resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError('Choose a new or empty output directory')
    if args.glb.stat().st_size > 100*1024**2:
        raise ValueError('GLB exceeds 100 MiB')
    data = args.glb.read_bytes()
    scene_id = hashlib.sha256(data).hexdigest()[:24]
    doc, binary = parse_glb(data)
    views = scout(args.scout, scene_id) if args.scout else embedded(doc)
    shots, stream = [], bytearray()
    for i,(name, ratio, (params, ortho)) in enumerate(views, 1):
        if args.shot is not None and args.shot != i:
            continue
        if not np.isfinite(params).all() or max(map(abs,params)) > 1e6:
            raise ValueError('Camera outside supported range')
        if panorama and ortho:
            if args.shot is not None:
                raise ValueError('Choose a perspective camera for the panorama')
            continue
        if panorama:
            params, projection = panorama_camera(params)
            w, h = size, size//2
        else:
            projection = ortho
            w, h = dimensions(size, ratio)
        stream.extend(struct.pack('<16f3i', *params, w,h,projection))
        shots.append(dict(index=i, name=name, file=f'{i:03d}.png', width=w, height=h))
    if not shots:
        raise ValueError('Camera not found. Use a review GLB or matching Scout export.')
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as folder:
        work = Path(folder)
        styles = overrides(args.materials, {n['name'] for n in doc['nodes'] if 'mesh' in n})
        count = write_cache(work, doc, binary, args.materials, styles=styles)
        exe = build_native('render', work)
        manifest = dict(sceneId=scene_id, parts=len(doc['meshes']), triangles=count, shots=shots,
                        quality=args.quality, samples=args.samples, daylight=args.daylight,
                        adaptive=args.quality=='realistic' and not args.uniform and args.samples>=8)
        if getattr(args, 'pipeline', None):
            manifest['pipeline'] = args.pipeline
        if panorama:
            manifest['projection'] = 'equirectangular'
        command = [exe, str(args.samples), args.quality, *map(str, args.daylight), str(int(not args.uniform))]
        mirrors = sorted(name for name, style in styles.items() if style[-1] == FINISH['mirror'])
        if mirrors:
            manifest['mirrorParts'] = mirrors
        manifest['texturedParts'] = surface_maps(work, doc, binary, styles, manifest)
        if args.quality == 'viewport':
            command.extend(map(str, [width, contrast, *bytes.fromhex(background[1:])]))
            manifest.update(edgeWidth=width, faceContrast=contrast, background=background,
                            coverageSamples=16, samples=0, daylight=None)
        if getattr(args, 'incremental', False):
            incremental(command, stream, work, out, manifest)
            print(out/'manifest.json')
            return
        subprocess.run(command, input=stream, cwd=work, check=True)
        mirror_report(work, manifest)
        staged = work/'result'
        staged.mkdir()
        def save_frame(index):
            shot = shots[index-1]
            with Image.open(work/f'{index}.ppm') as image:
                if image.size != (shot['width'],shot['height']):
                    raise ValueError('Unexpected frame dimensions')
                image.save(staged/shot['file'])
        # Encode independent views together, bounding decoded pixel buffers.
        jobs = min(len(shots), 3, max(1, 12_000_000 // max(s['width']*s['height'] for s in shots)))
        indices = range(1, len(shots)+1)
        if jobs == 1:
            for index in indices:
                save_frame(index)
        else:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=jobs) as pool:
                list(pool.map(save_frame, indices))
        (staged/'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False)+'\n')
        staged.rename(out)
    print(out/'manifest.json')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('glb',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--scout',type=Path)
    parser.add_argument('--materials',type=Path)
    parser.add_argument('--shot',type=int,help='One-based shot index, default all')
    parser.add_argument('--panorama',action='store_true',
                        help='Level 360° equirectangular views from perspective cameras only')
    parser.add_argument('--size',type=int,
                        help='Long edge 64–4096 (default 1920), or even panorama width 64–8192 (default 4096)')
    parser.add_argument('--samples',type=int,default=14,help='Maximum hemisphere samples, 1–128')
    parser.add_argument('--pipeline', choices=['opus-apresentacoes'],
                        help='Prepare input for the Opus Apresentações pipeline')
    parser.add_argument('--quality', choices=['studio','realistic','viewport'],
                        help='Default: viewport for opus-apresentacoes, realistic otherwise')
    parser.add_argument('--edge-width', type=float, help='Viewport stroke width in pixels, 0–3 (default 1)')
    parser.add_argument('--face-contrast', type=float, help='Viewport face tone variation, 0–1 (default .12)')
    parser.add_argument('--background', help='Viewport background #RRGGBB (default #3e3e3e)')
    parser.add_argument('--daylight', type=float, nargs=3, default=[.72,-.49,.24],
                        metavar=('X','Y','Z'), help='Direction toward daylight in world coordinates')
    parser.add_argument('--incremental', action='store_true',
                        help='Atomically publish PNGs as they finish, preserving them on partial failure')
    parser.add_argument('--uniform', action='store_true', help='Disable adaptive irradiance sampling')
    args=parser.parse_args()
    if args.quality is None:
        args.quality = 'viewport' if args.pipeline == 'opus-apresentacoes' else 'realistic'
    try:
        bounded(args.samples,1,128)
        render(args)
    except (ValueError, OSError, KeyError, IndexError, TypeError, ArithmeticError,
            AttributeError, IndexError, Image.DecompressionBombError, struct.error, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
