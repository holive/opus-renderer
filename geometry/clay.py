"""Blender Workbench review in a disposable process. Never save over the input."""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

job_path = Path(sys.argv[sys.argv.index('--') + 1])
job = json.loads(job_path.read_text(encoding='utf-8'))
out = job_path.parent
scene = bpy.context.scene
scene.frame_set(job.get('frame', scene.frame_current))
r = scene.render
r.engine = 'BLENDER_WORKBENCH'
r.resolution_percentage = 100
r.image_settings.file_format = 'PNG'
r.image_settings.color_mode = 'RGB'
r.image_settings.color_depth = '8'
r.film_transparent = r.use_border = r.use_compositing = r.use_sequencer = False
r.use_multiview = False
r.pixel_aspect_x = r.pixel_aspect_y = 1
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.view_settings.exposure = 0
scene.view_settings.gamma = 1
display = scene.display
a = display.shading
a.light = 'STUDIO'
a.studio_light = 'paint.sl'
a.color_type = 'SINGLE'
a.single_color = (.64, .63, .60)
a.show_cavity = True
a.cavity_type = 'BOTH'
a.curvature_ridge_factor = 1.05
a.curvature_valley_factor = 1.2
display.matcap_ssao_distance = .16
display.matcap_ssao_samples = 24
a.cavity_ridge_factor = .4
a.cavity_valley_factor = 1.38
a.show_specular_highlight = a.show_shadows = False
display.render_aa = '16'


def demo_camera(name, eye, target, lens):
    camera = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    scene.collection.objects.link(camera)
    camera.data.lens = lens
    camera.data.sensor_fit = 'HORIZONTAL'
    camera.location = eye
    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat('-Z', 'Y').to_euler()


if job.get('demo'):
    demo_camera('CAM_FRONT', (-.16, -5.68, 1.35), (-.16, -.32, 1.35), 27.7)
    demo_camera('CAM_LEFT', (-3.05, -3.18, 1.51), (-.07, -.42, 1.35), 30)
    demo_camera('CAM_RIGHT', (2.58, -3.38, 1.5), (-.48, -.28, 1.39), 30)
    demo_camera('CAM_DETAIL', (-2.5, -1.88, 1.46), (-1.06, -.35, 1.37), 47)

views = [('front', 2004, 1002), ('left', 1000, 752),
         ('right', 1000, 752), ('detail', 1000, 752)]
cameras = ['CAM_' + key.upper() for key, _, _ in views]
cameras += [ref['camera'] for ref in job['views'] + job['plans']]
for name in cameras:
    obj = scene.objects.get(name)
    if obj is None and job.get('camera_aliases'):
        old = job['camera_aliases'].get(name, name.replace('CAM_PLAN_', 'CAM_PLANTA_', 1))
        obj = scene.objects.get(old)
        if obj:
            obj.name = name
    if obj is None or obj.type != 'CAMERA':
        raise ValueError(f'Camera missing from active scene: {name}')


def render(name, w, h, filename):
    scene.camera = scene.objects[name]
    r.resolution_x, r.resolution_y = w, h
    r.filepath = str(out / (filename + '.png'))
    bpy.ops.render.render(write_still=True)


# Compare the complete scene first. Only the four review views may omit glazing.
for ref in job['plans']:
    if scene.objects[ref['camera']].data.type != 'ORTHO':
        raise ValueError(f"Use an orthographic camera for {ref['camera']}")
for ref in job['views'] + job['plans']:
    render(ref['camera'], ref['width'], ref['height'], ref['key'])
glass = set(job.get('glass_materials', []))
hidden = 0
for obj in scene.objects:
    if obj.type == 'MESH' and obj.active_material and obj.active_material.name in glass:
        if len(obj.material_slots) != 1:
            raise ValueError(f'Separate the glass pane from the frame in {obj.name}')
        obj.hide_render = True
        hidden += 1
if glass and not hidden:
    raise ValueError('No glass panes found. Check the material names.')
for key, width, height in views:
    render('CAM_' + key.upper(), width, height, key)
