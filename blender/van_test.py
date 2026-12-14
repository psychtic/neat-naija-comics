"""Blender test: a green Neatnaija-style van drives past a house. Renders 24 frames and prints how long each takes.
Run: blender -b -P blender/van_test.py   (output goes to blender/out/)"""
import bpy, math, time, os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def mat(name, rgb, rough=.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough
    return m
def cube(name, loc, scl, m):
    bpy.ops.mesh.primitive_cube_add(location=loc); o = bpy.context.active_object; o.name = name; o.scale = scl; o.data.materials.append(m); return o
green, white, dark, wall, roof, grass, road = mat("g",(.05,.55,.2)), mat("w",(.95,.95,.92)), mat("d",(.03,.03,.03),.9), mat("wall",(.95,.65,.35)), mat("roof",(.6,.2,.12)), mat("grass",(.45,.7,.35),.9), mat("road",(.12,.12,.14),.9)
cube("ground", (0,0,-.05), (30,30,.05), grass); cube("road", (0,0,0), (30,2.2,.02), road)
cube("house", (0,5.5,1.2), (2.5,2,1.2), wall)
bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=3.9, depth=1.8, location=(0,5.5,3.2), rotation=(0,0,math.pi/4)); bpy.context.active_object.data.materials.append(roof)
van = bpy.data.objects.new("van", None); bpy.context.collection.objects.link(van)
for n, loc, scl, m in [("body",(0,0,1.1),(2.2,1,.9),white),("stripe",(0,0,.7),(2.22,1.02,.3),green),("cab",(2.4,0,.8),(.8,1,.6),white)]:
    o = cube(n, loc, scl, m); o.parent = van
for x in (-1.4, 1.4, 2.6):
    for y in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(radius=.45, depth=.3, location=(x,y,.45), rotation=(math.pi/2,0,0)); w = bpy.context.active_object; w.data.materials.append(dark); w.parent = van
van.location = (-12,-.2,0); van.keyframe_insert("location", frame=1)
van.location = (12,-.2,0); van.keyframe_insert("location", frame=24)
for fc in van.animation_data.action.fcurves:
    for k in fc.keyframe_points: k.interpolation = 'LINEAR'
bpy.ops.object.light_add(type='SUN', location=(5,-5,10)); sun = bpy.context.active_object; sun.data.energy = 4; sun.rotation_euler = (math.radians(50),0,math.radians(30))
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True; sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.6,.8,1,1)
bpy.ops.object.camera_add(location=(0,-14,5), rotation=(math.radians(72),0,0)); sc.camera = bpy.context.active_object
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 24; sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y = 540, 960
sc.frame_start, sc.frame_end = 1, 24; sc.render.fps = 24
sc.render.image_settings.file_format = 'PNG'
t0 = time.time()
for f in (1, 12, 24):
    sc.frame_set(f); sc.render.filepath = os.path.join(OUT, "f%02d.png" % f); t = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME", f, "took %.1f s" % (time.time() - t), flush=True)
print("Blender version", bpy.app.version_string)
print("AVERAGE_SECONDS_PER_FRAME_540x960_24samples", (time.time() - t0) / 3)
