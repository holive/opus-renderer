"""Temporary fit-out for fixtures/kitchen_reference.py. Run from repo root after
generating Kitchen.blend in a scratch directory (substitute its actual path):
blender -b Kitchen.blend --python-exit-code 1 -P geometry/fixtures/living.py -P geometry/clay360.py -- - furnished.png --camera Living --frame 192 --samples 32
"""
import bmesh
import bpy
from mathutils import Vector

scene = bpy.context.scene
scene.frame_set(192)
camera = bpy.data.objects.new("Living", bpy.data.cameras.new("Living"))
scene.collection.objects.link(camera)
camera.location = (-2.1, -3.42, 1.53)
camera.rotation_euler = Vector((1, 0, 0)).to_track_quat("-Z", "Y").to_euler()


def part(name, x, y, z, w, d, h, radius=.005, round_plan=False):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    if round_plan:
        bmesh.ops.create_cone(bm, cap_ends=True, segments=64,
                              radius1=.5, radius2=.5, depth=1)
    else:
        bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=(w, d, h), verts=list(bm.verts))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    obj.location = (x, y, z)
    bevel = obj.modifiers.new("Edge", "BEVEL")
    bevel.width = radius
    bevel.segments = 6
    obj.modifiers.new("Normals", "WEIGHTED_NORMAL")
    return obj


def disc(name, x, y, z, diameter, height, radius=.004):
    return part(name, x, y, z, diameter, diameter, height, radius, True)


# Close the cutaway behind the lounge and finish the balcony return.
part("Rear wall", 0, -6.81, 1.35, 6.7, .1, 2.7)
part("Return", 2.96, -6.38, 1.35, .1, .77, 2.7)
part("Skirting", 0, -6.745, .045, 6.3, .03, .09)
part("Skirting", -3.285, -3.75, .045, .03, 6, .09)

# Island with a recessed plinth, drawers and two waterfall ends.
part("Plinth", 0, -2.22, .055, 1.94, .72, .11)
part("Carcass", 0, -2.22, .48, 2.09, .82, .76)
part("Counter", 0, -2.22, .88, 2.2, .92, .04)
for x in (-1.08, 1.08):
    part("Waterfall", x, -2.22, .43, .04, .92, .86)
for x in (-.70, 0, .70):
    for z in (.29, .665):
        part("Drawer", x, -2.65, z, .691, .04, .36)
    disc("Cable", x, -2.22, 2.36, .009, .68)
    disc("Pendant", x, -2.22, 1.98, .32, .1, .04)
    disc("Diffuser", x, -2.22, 1.925, .24, .015)
disc("Tray", .56, -2.2, .92, .47, .04)
for x, y, r in ((.45, -2.2, .08), (.6, -2.27, .075), (.6, -2.13, .065)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, .94+r))
    bpy.ops.object.shade_smooth()

# Sofa facing -Y, with separate cushions and low feet.
for x in (-1, 1):
    for y in (-3.99, -4.65):
        disc("Foot", x, y, .08, .065, .16)
    part("Arm", x*1.12, -4.32, .397, .22, .94, .54, .085)
part("Base", 0, -4.32, .215, 2.11, .91, .18, .045)
part("Back", 0, -3.935, .495, 2.24, .2, .65, .075)
for x in (-.5, .5):
    part("Seat", x, -4.41, .385, .996, .76, .18, .075)
    part("Cushion", x, -4.09, .67, .996, .245, .52, .115).rotation_euler.x = -.18
for x in (-.8, .8):
    pillow = part("Pillow", x, -4.36, .65, .41, .19, .42, .09)
    pillow.rotation_euler = (-.29, x*.34, -x*.4)

part("Rug", 0, -5.28, .009, 3.06, 1.92, .018)
for x, y, d, h in ((-.24, -5.52, .73, .36), (.405, -5.35, .49, .44)):
    disc("Pedestal", x, y, h/2, d*.52, h-.035, .018)
    disc("Top", x, y, h, d, .045, .015)
for i in range(3):
    part("Book", -.25, -5.52, .399+i*.03, .29, .21, .029).rotation_euler.z = i*.14

# Floating console, slatted wall and thin TV bezel.
for i in range(26):
    part("Batten", -1.87+i*.035, -6.73, 1.4, .023, .05, 2.6)
part("Console", 0, -6.485, .36, 3.18, .42, .33, .016)
for i in range(5):
    part("Door", (i-2)*.634, -6.26, .36, .628, .028, .308)
part("TV", 0, -6.665, 1.29, 1.66, .067, .95, .018)
part("Screen", 0, -6.629, 1.29, 1.62, .008, .91, .003)
part("Soundbar", 0, -6.45, .567, 1.07, .12, .084, .025)
