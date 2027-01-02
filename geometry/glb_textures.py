"""Embed opaque base-color maps on the static, flat Bob mesh layout."""
from collections import Counter
from copy import deepcopy
from io import BytesIO
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps


def mappings(data, directory):
    if not isinstance(data, dict):
        raise ValueError('base_color_maps must be an object keyed by part name')
    result = {}
    for part, spec in data.items():
        if (not isinstance(spec, dict) or set(spec) - {'file', 'size_m', 'rotation_deg', 'box'}
                or not isinstance(spec.get('file'), str) or not spec['file']):
            raise ValueError(f'Invalid base-color map for {part}')
        name = Path(spec['file'])
        path = (directory / name).resolve()
        if name.is_absolute() or not path.is_relative_to(directory) or not path.is_file():
            raise ValueError(f'Use a local texture in the project directory for {part}')
        size = spec.get('size_m')
        angle = spec.get('rotation_deg', 0)
        if (not isinstance(size, list) or len(size) != 2
                or any(type(v) not in (float, int) or not math.isfinite(v) for v in [*size, angle])
                or min(size) <= 0):
            raise ValueError(f'Expected positive [width, height] in size_m and finite rotation_deg for {part}')
        box = spec.get('box')
        if 'box' in spec and (not isinstance(box, list) or len(box) != 4
                              or any(type(v) is not int for v in box)
                              or not 0 <= box[0] < box[2] or not 0 <= box[1] < box[3]):
            raise ValueError(f'Invalid texture box for {part}')
        result[part] = (str(path), size, angle)
        if box is not None:
            result[part] += (box,)
    return result


def opaque_png(path, box=None):
    # Only RGB texels travel with the scene. Never include EXIF, file names or paths.
    formats = ['PNG', 'JPEG', 'WEBP'] if box is not None else ['PNG', 'JPEG']
    with Image.open(path, formats=formats) as source:
        if max(source.size) > 4096 or getattr(source, 'is_animated', False):
            raise ValueError('Use a still base-color map of at most 4096 pixels per side')
        image = ImageOps.exif_transpose(source)
        if box is not None:
            if box[2] > image.width or box[3] > image.height:
                raise ValueError(f'Texture box {box} outside upright image {image.size}')
            image = image.crop(box)
        image = image.convert('RGB')
        image.info.clear()
        data = BytesIO()
        image.save(data, format='PNG')
        return data.getvalue()


def project_uv(triangles, size, angle):
    """Box projection in Bob XYZ, in metres. Each face is viewed from outside."""
    lo = triangles.min(axis=(0, 1))
    hi = triangles.max(axis=(0, 1))
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    axis = np.abs(normals).argmax(axis=1)
    uv = np.empty((*triangles.shape[:2], 2), dtype=np.float64)
    # Tangents along +Y, -X, +X on the positive X, Y, Z faces respectively.
    # The image origin in glTF is the top left. The second component points down.
    for i, (u, v) in enumerate(((1, 2), (0, 2), (0, 1))):
        mask = axis == i
        positive = normals[mask, i, None] >= 0
        x, y = triangles[mask, :, u], triangles[mask, :, v]
        right = True if i == 2 else (positive if i == 0 else ~positive)
        down = ~positive if i == 2 else False
        uv[mask, :, 0] = np.where(right, x - lo[u], hi[u] - x)
        uv[mask, :, 1] = np.where(down, y - lo[v], hi[v] - y)
    radians = math.radians(angle % 360)
    c, s = math.cos(radians), math.sin(radians)
    with np.errstate(over='ignore'):
        result = ((uv @ [[c, -s], [s, c]]) / size).astype('<f4')
    if not np.isfinite(result).all():
        raise ValueError('Texture scale exceeds UV precision')
    return result.reshape(-1, 2)


def embed(doc, binary, meshes, panes, maps):
    invalid = maps.keys() - (meshes.keys() - panes)
    if invalid:
        raise ValueError(f'Expected non-glass Bob parts for base-color maps: {sorted(invalid)}')
    output = bytearray(binary)
    textures = {}

    def append(payload, **fields):
        view = dict(buffer=0, byteOffset=len(output), byteLength=len(payload), **fields)
        output.extend(payload)
        output.extend(bytes(-len(output) % 4))
        doc['bufferViews'].append(view)
        return len(doc['bufferViews']) - 1

    owners = Counter(p['material'] for m in doc['meshes'] for p in m['primitives'])
    for node in doc['nodes']:
        name = node.get('name')
        if 'mesh' not in node or name not in maps:
            continue
        path, size, angle, *crop = maps[name]
        box = crop[0] if crop else None
        key = (path, tuple(box) if box is not None else None)
        if key not in textures:
            image = dict(bufferView=append(opaque_png(path, box)), mimeType='image/png')
            doc.setdefault('images', []).append(image)
            doc.setdefault('textures', []).append(dict(source=len(doc['images']) - 1))
            textures[key] = len(doc['textures']) - 1

        prim, = doc['meshes'][node['mesh']]['primitives']
        attrs = prim['attributes']
        # triangles() already validated little-endian packed uint32 indices.
        accessor = doc['accessors'][prim['indices']]
        view = doc['bufferViews'][accessor['bufferView']]
        offset = view.get('byteOffset', 0) + accessor.get('byteOffset', 0)
        indices = np.frombuffer(binary, '<u4', accessor['count'], offset)
        count = doc['accessors'][attrs['POSITION']]['count']
        corners = project_uv(meshes[name], size, angle)
        uv = np.zeros((count, 2), dtype='<f4')
        uv[indices] = corners
        if not np.array_equal(uv[indices], corners):
            raise ValueError(f'Expected split Bob vertices along UV seams on {name}')
        attrs['TEXCOORD_0'] = len(doc['accessors'])
        doc['accessors'].append(dict(bufferView=append(uv.tobytes(), target=34962),
                                     componentType=5126, count=count, type='VEC2'))

        material = doc['materials'][prim['material']]
        if owners[prim['material']] > 1:
            material = deepcopy(material)
            prim['material'] = len(doc['materials'])
            doc['materials'].append(material)
        material['pbrMetallicRoughness']['baseColorTexture'] = dict(index=textures[key])
    doc['buffers'][0]['byteLength'] = len(output)
    return bytes(output)
