"""Static Bob geometry, in metres. Only reads the flat GLB layout emitted by Bob."""
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
BOARD = [('front', 2004, 1002), ('left', 1000, 752),
         ('right', 1000, 752), ('detail', 1000, 752)]


def unit(vector):
    length = np.linalg.norm(vector)
    if length < 1e-9 or not np.isfinite(length):
        raise ValueError('Invalid camera direction')
    return vector / length


def camera(spec, plan=False):
    eye, target = (np.asarray(spec[k], dtype=float) for k in ('eye', 'target'))
    if eye.shape != (3,) or target.shape != (3,):
        raise ValueError('Use three coordinates per point')
    forward = unit(target - eye)
    ortho = 'ortho' in spec
    if ortho == ('lens' in spec):
        raise ValueError('Choose either lens or ortho')
    if plan and (not ortho or forward[2] > -.999999):
        raise ValueError('A floor plan needs a top-down orthographic camera')
    default = [0, 1, 0] if abs(forward[2]) > .999999 else [0, 0, 1]
    hint = np.asarray(spec.get('up', default), dtype=float)
    if hint.shape != (3,):
        raise ValueError('Use three coordinates for up')
    right = unit(np.cross(forward, hint))
    up = np.cross(right, forward)
    # Horizontal sensor fit, as in the Workbench demo. Shifts are fractions of width.
    distance = float(spec['ortho'] if ortho else spec['lens'])
    if distance <= 0 or not math.isfinite(distance):
        raise ValueError('Invalid focal length or scale')
    span = distance if ortho else 36 / distance
    near = float(spec.get('near', .01))
    sx, sy = spec.get('shift', [0, 0])
    if not np.isfinite([span, sx, sy, near]).all() or span <= 0 or not 0 < near < 500:
        raise ValueError('Invalid camera settings')
    return [*eye, *right, *up, *forward, span, sx, sy, near], ortho


def shots(job, *, require_board=True):
    specs = job['cameras']
    for ref in job['views'] + job['plans']:
        name = ref['camera']
        if name not in specs:
            raise ValueError(f'Missing camera: {name}')
        yield name, ref['key'], ref['width'], ref['height'], camera(specs[name], ref in job['plans'])
    for key, w, h in BOARD:
        name = 'CAM_' + key.upper()
        if name not in specs:
            if require_board:
                raise ValueError(f'Missing camera: {name}')
            continue
        yield name, key, w, h, camera(specs[name])


def read_glb(path):
    return parse_glb(path.read_bytes())


def parse_glb(data):
    magic, version, size, length, kind = struct.unpack_from('<4sIII4s', data)
    if (magic, version, size, kind) != (b'glTF', 2, len(data), b'JSON'):
        raise ValueError('Invalid GLB')
    doc = json.loads(data[20:20+length])
    n, tag = struct.unpack_from('<I4s', data, 20+length)
    binary = data[28+length:]
    if tag != b'BIN\0' or n != len(binary) or doc['asset']['generator'] != 'bob':
        raise ValueError('Unsupported Bob format')
    return doc, binary


def triangles(doc, binary, *, normals=False):
    def array(index, kind, code, dtype):
        a = doc['accessors'][index]
        b = doc['bufferViews'][a['bufferView']]
        if (a['type'], a['componentType']) != (kind, code) or 'byteStride' in b or 'sparse' in a:
            raise ValueError('Unsupported vertex layout')
        offset = b.get('byteOffset', 0) + a.get('byteOffset', 0)
        count = a['count'] * (3 if kind == 'VEC3' else 1)
        if count < 1 or offset < 0 or count * 4 + a.get('byteOffset', 0) > b['byteLength']:
            raise ValueError('GLB accessor out of bounds')
        return np.frombuffer(binary, dtype, count, offset)

    for node in doc['nodes']:
        if 'mesh' not in node:
            continue
        if any(k in node for k in ('matrix', 'rotation', 'translation', 'scale', 'children')):
            raise ValueError('Expected meshes in world coordinates')
        prim, = doc['meshes'][node['mesh']]['primitives']
        if prim.get('mode', 4) != 4:
            raise ValueError('Expected triangles')
        xyz = array(prim['attributes']['POSITION'], 'VEC3', 5126, '<f4').reshape(-1, 3)
        idx = array(prim['indices'], 'SCALAR', 5125, '<u4')
        vs = xyz[idx].reshape(-1, 3, 3)
        if not len(vs) or not np.isfinite(vs).all():
            raise ValueError(node['name'])
        # glTF Y-up to project Z-up
        flip = np.array([1, -1, 1], dtype='f')
        points = vs[:, :, [0, 2, 1]] * flip
        if normals:
            ns = array(prim['attributes']['NORMAL'], 'VEC3', 5126, '<f4').reshape(-1, 3)
            if ns.shape != xyz.shape or not np.isfinite(ns).all():
                raise ValueError('Invalid normals')
            yield node['name'], points, ns[idx].reshape(-1, 3, 3)[:, :, [0, 2, 1]] * flip, prim
        else:
            yield node['name'], points


def gltf_camera(name, w, h, params, ortho):
    eye, right, up, forward = np.array(params[:12]).reshape(4, 3)
    span, sx, sy, near = params[12:]
    aspect = w / h
    matrix = np.eye(4)
    matrix[:3] = np.column_stack((right, up, -forward, eye))[[0,2,1]]
    matrix[2] *= -1
    config = dict(name=name, extras=dict(shiftX=sx, shiftY=sy, width=w, height=h))
    if ortho:
        config.update(type='orthographic', orthographic=dict(
            xmag=span/2, ymag=span/(2*aspect), znear=near, zfar=500))
    else:
        config.update(type='perspective', perspective=dict(
            aspectRatio=aspect, yfov=2*math.atan(span/(2*aspect)), znear=near, zfar=500))
    return config, matrix.flatten(order='F').tolist()


def scout_scene(doc, binary, panes, views, path):
    # Keep the original mesh indices. The review uses the JSON cameras, never a .pipe light rig.
    nodes = [n for n in doc['nodes'] if 'mesh' in n]
    roots = [i for i, n in enumerate(nodes) if n['name'] not in panes]
    if any(n['name'] == 'Glazing' for n in nodes):
        raise ValueError('Scout reserves Glazing for the glass group')
    if panes:
        roots.append(len(nodes))
        nodes.append(dict(name='Glazing', children=[i for i,n in enumerate(nodes) if n['name'] in panes]))
    doc.update(nodes=nodes, scenes=[dict(nodes=roots)], scene=0)
    doc['cameras'] = []
    for name, _, w, h, (params, ortho) in views:
        config, matrix = gltf_camera(name, w, h, params, ortho)
        roots.append(len(nodes))
        nodes.append(dict(name=name, camera=len(doc['cameras']), matrix=matrix))
        doc['cameras'].append(config)
    doc.pop('extensions', None)
    for key in ('extensionsUsed', 'extensionsRequired'):
        if key in doc:
            doc[key] = [x for x in doc[key] if x != 'KHR_lights_punctual']
            if not doc[key]:
                del doc[key]
    header = json.dumps(doc, separators=(',', ':')).encode()
    header += b' ' * (-len(header) % 4)
    path.write_bytes(struct.pack('<4sIII4s', b'glTF', 2, 28+len(header)+len(binary),
                                 len(header), b'JSON') + header +
                     struct.pack('<I4s', len(binary), b'BIN\0') + binary)


EQUIRECTANGULAR = 2  # Native camera projection after perspective (0) and ortho (1).


def panorama_rgb(grey):
    # Evaluate the same clay tint once per possible byte, not per 8K pixel.
    shades = np.arange(256, dtype='u1')
    palette = np.stack([shades, shades*.99, shades*.96], axis=1).astype('u1')
    return palette[grey]


def render(work, meshes, selected):
    if not selected:
        return
    mesh = np.concatenate(meshes).astype('<f4', copy=False)
    with (work / 'rays.bin').open('wb') as f:
        f.write(struct.pack('<I', len(mesh)))
        mesh.tofile(f)
        for _, _, w, h, (params, projection) in selected:
            f.write(struct.pack('<16f3I', *params, w, h, projection))
    with (work / 'rays.bin').open('rb') as f:
        result = subprocess.run([work / 'clay'], stdin=f, stdout=subprocess.PIPE, check=True)
    offset = 0
    for _, key, w, h, (_, projection) in selected:
        grey = np.frombuffer(result.stdout, 'u1', w*h, offset).reshape(h,w)
        offset += w*h
        if projection == EQUIRECTANGULAR:
            rgb = panorama_rgb(grey)
        else:
            rgb = np.stack([grey, grey*.99, grey*.96], axis=2).astype('u1')
        Image.fromarray(rgb).save(work / (key+'.png'))


def build_scene(job, work, views):
    """Validate the static Bob scene and write the Scout GLB before any rendering."""
    src = Path(job['pipe'])
    shutil.copyfile(src, work / 'scene.pipe')
    bob = shutil.which(os.environ.get('BOB', 'bob'))
    if not bob:
        raise RuntimeError('Set BOB to the path of the Bob executable')
    result = subprocess.run([str(Path(bob).resolve()), 'eval', '--json', '--scene', '--out',
                             'bob.glb', 'scene.pipe'], cwd=work, stdout=subprocess.PIPE)
    if not result.stdout:
        result.check_returncode()
    report = json.loads(result.stdout)
    if result.returncode or not report['ok']:
        raise ValueError(f"Bob: {report.get('error', result.returncode)}")
    parts = report['parts']
    bad = [k for k, v in parts.items() if not v['watertight']
           or not math.isfinite(v['volume']) or v['volume'] <= 0]
    if not parts or bad:
        raise ValueError(f'Invalid solids or empty scene: {bad[:10]}')
    doc, binary = read_glb(work / 'bob.glb')
    meshes = dict(triangles(doc, binary))
    if meshes.keys() != parts.keys() or len(meshes) != len(doc['meshes']):
        raise ValueError('Bob inventory does not match the GLB')
    if meshes.keys() & job['cameras'].keys():
        raise ValueError('Use different names for parts and cameras')
    panes = set(job['glass_materials'])
    if panes - meshes.keys() or panes == meshes.keys():
        raise ValueError('Check the names of the glass panes')
    print(f'Bob: {len(meshes)} solids. Glass panes: {len(panes)}.', flush=True)
    if job.get('base_color_maps'):
        from glb_textures import embed
        binary = embed(doc, binary, meshes, panes, job['base_color_maps'])
    scout_scene(doc, binary, panes, views, work / 'scene.glb')
    return parts, meshes, panes


def build(job, work):
    from native_build import build_native

    views = list(shots(job))
    parts, meshes, panes = build_scene(job, work, views)
    (work / 'solids.json').write_text(json.dumps(parts, ensure_ascii=False))
    (work / 'cameras.json').write_text(json.dumps(job['cameras'], indent=2))
    build_native('clay', work)
    split = len(views) - len(BOARD)
    render(work, list(meshes.values()), views[:split])
    render(work, [m for k, m in meshes.items() if k not in panes], views[split:])
