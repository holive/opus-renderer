"""Blender background script. Flatten the visible frame to a texture-free static GLB."""
import bpy
import json
import struct
import hashlib
import sys
from pathlib import Path
import numpy as np
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
out = Path(args[0]).resolve()
out.mkdir(exist_ok=True, parents=True)
s = bpy.context.scene
if len(args) > 1:
    s.frame_set(int(args[1]))
dg = bpy.context.evaluated_depsgraph_get()
groups = [[], []]
glass_names = {'Reeded glass', 'Scout glass', 'Vidro Scout'}
units = s.unit_settings.scale_length if s.unit_settings.system != 'NONE' else 1.0


def array(items, attr, n, dtype='f4'):
    a = np.empty((len(items), n), dtype=dtype)
    items.foreach_get(attr, a.ravel())
    return a


for inst in dg.object_instances:
    ob = inst.object
    if ob.type not in {'MESH', 'CURVE', 'SURFACE', 'FONT', 'META'} or ob.hide_render or not inst.show_self:
        continue
    mat = np.array(inst.matrix_world, dtype='f8')
    A = mat[:3, :3]
    det = np.linalg.det(A)
    if abs(det) < 1e-14:
        continue
    mesh = ob.to_mesh()
    try:
        if not mesh or not len(mesh.polygons):
            continue
        mesh.calc_loop_triangles()
        pos = array(mesh.vertices, 'co', 3) @ A.T + mat[:3, 3]
        vertices = array(mesh.loops, 'vertex_index', 1, 'i4').ravel()
        norms = array(mesh.corner_normals, 'vector', 3) @ np.linalg.inv(A)
        norms /= np.maximum(1e-10, np.linalg.norm(norms, axis=1, keepdims=True))
        corners = array(mesh.loop_triangles, 'loops', 3, 'i4')
        if det < 0:
            corners = corners[:, ::-1]
        corners = corners.ravel()
        # Blender Z-up to glTF Y-up, with lengths expressed in meters.
        def yup(a):
            return a[:, [0, 2, 1]] * [1, 1, -1]
        values = np.column_stack((yup(pos[vertices[corners]] * units), yup(norms[corners])))
        group = int(bool(ob.active_material and ob.active_material.name in glass_names and len(ob.material_slots) == 1))
        groups[group].append(values.astype('<f4'))
    finally:
        ob.to_mesh_clear()

if not groups[0]:
    raise RuntimeError("No visible meshes in the active frame")
buf = bytearray()
gltf = dict(asset=dict(version="2.0", generator="Scout"), scene=0, scenes=[dict(nodes=[])],
            nodes=[], meshes=[], materials=[], bufferViews=[], accessors=[])


def accessor(a, target, kind, component, bounds=False):
    i = len(gltf['accessors'])
    gltf['bufferViews'].append(dict(buffer=0, byteOffset=len(buf), byteLength=a.nbytes, target=target))
    buf.extend(a.tobytes())
    buf.extend(bytes(-len(buf) % 4))
    spec = dict(bufferView=i, componentType=component, count=len(a), type=kind)
    if bounds:
        spec.update(min=a.min(axis=0).tolist(), max=a.max(axis=0).tolist())
    gltf['accessors'].append(spec)
    return i


for i, group in enumerate(groups):
    if not group:
        continue
    name = ['Clay', 'Glazing'][i]
    coords, idx = np.unique(np.concatenate(group), axis=0, return_inverse=True)
    idx = idx.ravel().astype('<u4')
    attrs = dict(POSITION=accessor(coords[:, :3], 34962, 'VEC3', 5126, True),
                 NORMAL=accessor(coords[:, 3:], 34962, 'VEC3', 5126))
    prim = dict(attributes=attrs, indices=accessor(idx, 34963, 'SCALAR', 5125), material=i)
    gltf['meshes'].append(dict(name=name, primitives=[prim]))
    gltf['materials'].append(dict(name=name, doubleSided=True, alphaMode='BLEND' if i else 'OPAQUE',
        pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=1, baseColorFactor=[.78,.75,.70,.12 if i else 1])))
    gltf['nodes'].append(dict(name=name, mesh=i))
    gltf['scenes'][0]['nodes'].append(i)
    print(name, len(idx)//3, 'triangles')
gltf['buffers'] = [dict(byteLength=len(buf))]
header = json.dumps(gltf, separators=(',', ':'), allow_nan=False).encode()
header += b' ' * (-len(header) % 4)
glb = struct.pack('<4s4I', b'glTF', 2, 28 + len(header) + len(buf), len(header), 0x4E4F534A)
glb += header + struct.pack('<II', len(buf), 0x004E4942) + buf
(out / 'scene.glb').write_bytes(glb)
info = dict(sceneId=hashlib.sha256(glb).hexdigest()[:24], frame=s.frame_current, metersPerUnit=units,
            glass=bool(groups[1]), cameras=[])
# These are upright architectural starting views. Orbit/navigation keep world up.
for ob in sorted(s.objects, key=lambda o: (o != s.camera, o.name)):
    if ob.type != 'CAMERA' or ob.data.type != 'PERSP':
        continue
    c = ob.evaluated_get(dg)
    eye = c.matrix_world.translation * units
    forward = c.matrix_world.to_quaternion() @ Vector((0,0,-1))
    if abs(forward.z) > .997:
        continue
    ratio = s.render.resolution_x * s.render.pixel_aspect_x / (s.render.resolution_y * s.render.pixel_aspect_y)
    if ob.name in ('CAM_FRONT', 'CAM_LEFT', 'CAM_RIGHT', 'CAM_DETAIL',
                   'CAM_FRENTE', 'CAM_ESQUERDA', 'CAM_DIREITA', 'CAM_DETALHE'):
        ratio = 2 if ob.name in ('CAM_FRONT', 'CAM_FRENTE') else 1000/752
    v = c.data.sensor_fit == 'VERTICAL'
    scale = (max(1,ratio) if v else max(1,1/ratio) if c.data.sensor_fit=='HORIZONTAL' else 1)
    focal = c.data.lens * 36 / ((c.data.sensor_height if v else c.data.sensor_width) * scale)
    info['cameras'].append(dict(name=ob.name, position=list(eye), target=list(eye+forward*3),
        focal=focal, aspect=ratio, shift=c.data.shift_y/scale, shiftX=c.data.shift_x/scale,
        near=max(.01,c.data.clip_start*units), glass=False))
(out / 'scene.json').write_text(json.dumps(info, ensure_ascii=False), encoding='utf8')
