"""Import Scout JSON into a new Blender copy and create one scene per shot.

blender -b source.blend --python-exit-code 1 -P import_shots.py -- shots.json shots.blend
"""
import bpy
from mathutils import Vector
import json
import math
import re
from pathlib import Path
import sys


def import_cameras(data):
    if (not re.fullmatch(r'(?:[a-z]+-)?scout/1', str(data.get('format'))) or data.get('up') != 'Z'
            or data.get('sensorFit') != 'AUTO' or data.get('sensorMM') != 36
            or data.get('units') != 'meters' or data.get('far') != 500):
        raise ValueError('Expected a Scout v1 camera export')
    shots = data['shots']
    if not isinstance(shots, list) or not 1 <= len(shots) <= 100:
        raise ValueError('Expected 1 to 100 shots')
    base = bpy.context.scene
    units = base.unit_settings.scale_length if base.unit_settings.system != 'NONE' else 1
    if not math.isclose(units, data['metersPerUnit'], rel_tol=1e-5):
        raise ValueError('Source and shot units differ. Open the matching scene.')
    group = bpy.data.collections.new('Scout')
    base.collection.children.link(group)
    formats = {}
    # A standalone GLB has no Blender timeline. Use the saved source pose.
    frame = base.frame_current if data.get('frame') is None else int(data['frame'])
    for i, shot in enumerate(shots, 1):
        eye = Vector(shot['position']) / units
        target = Vector(shot['target']) / units
        direction = target - eye
        values = [*eye, *target, shot['aspect'], shot['focal'], shot['shift'], shot['shiftX'], shot['near']]
        if not all(math.isfinite(x) for x in values) or len(eye) != 3 or len(target) != 3:
            raise ValueError('Invalid vector')
        if (direction.length < .00001 / units or abs(direction.normalized().z) > .99999
                or not .05 <= shot['aspect'] <= 20 or not 1 <= shot['focal'] <= 1000
                or not .001 <= shot['near'] < 500 or max(abs(shot['shiftX']), abs(shot['shift'])) > 5):
            raise ValueError(f'Invalid shot {i}')
        name = f"Scout {i:02d} · {shot['name']}"
        lens = bpy.data.cameras.new(name)
        lens.type = 'PERSP'
        lens.sensor_fit = 'AUTO'
        lens.sensor_width = lens.sensor_height = 36
        lens.lens = shot['focal']
        lens.shift_x, lens.shift_y = shot['shiftX'], shot['shift']
        lens.clip_end, lens.clip_start = 500 / units, shot['near'] / units
        cam = bpy.data.objects.new(name, lens)
        group.objects.link(cam)
        cam.location = eye
        cam.rotation_mode = 'QUATERNION'
        cam.rotation_quaternion = direction.to_track_quat('-Z', 'Y')
        cam['scout_target_m'] = shot['target']
        cam['scout_ratio'] = shot['aspect']
        cam['scout_glazing_preview'] = bool(shot['glass'])
        cam['scout_scene'] = data['sceneId']
        # Blender's output ratio belongs to the scene. A linked scene per shot
        # allows instant switching without changing another camera's framing.
        aspect = shot['aspect']
        width = round(1920 * min(aspect, 1))
        height = round(1920 * min(1/aspect, 1))
        shot_scene = base.copy()
        shot_scene.use_fake_user = True
        shot_scene.name = name
        shot_scene.render.resolution_percentage = 100
        shot_scene.render.resolution_x, shot_scene.render.resolution_y = width, height
        # Preserve exact aspect for nonstandard gates that need pixel rounding.
        factor = aspect*height/width
        shot_scene.render.pixel_aspect_x = max(1, factor)
        shot_scene.render.pixel_aspect_y = max(1, 1/factor)
        shot_scene.render.use_border = False
        for m in shot_scene.timeline_markers:
            if m.camera:
                m.camera = None
        shot_scene.frame_set(frame)
        shot_scene.camera = cam
        formats[i] = shot_scene
    bpy.context.window.scene = formats[1]
    return formats


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    src, dest = [Path(p).resolve() for p in args]
    if dest.exists() or dest.suffix != '.blend':
        raise ValueError('Choose a new .blend filename')
    shots = import_cameras(json.loads(src.read_text(encoding='utf8')))
    bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True)
    print('Imported', len(shots), 'cameras in', dest)
