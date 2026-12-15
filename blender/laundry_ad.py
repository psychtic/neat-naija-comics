"""Neat Naija weekly Blender ad: 'Dirty to fresh' (15 s, 24 fps, 1080x1920).
Four shots: 1 dirty pile (f1-100), 2 washer (101-200), 3 fresh folded stack (201-288), 4 logo (289-360).
Run: FRAMES=1-360 SCALE=100 SAMPLES=40 OUTDIR=blender/frames blender -b -P blender/laundry_ad.py
Text (captions, WhatsApp button) is added afterwards by blender/compose_ad.py."""
import bpy, math, os, random, urllib.request
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
OUTDIR = os.environ.get("OUTDIR", os.path.join(HERE, "frames")); os.makedirs(OUTDIR, exist_ok=True)
SCALE = int(os.environ.get("SCALE", "100")); SAMPLES = int(os.environ.get("SAMPLES", "40"))
FR = os.environ.get("FRAMES", "1-360")
def parse(s):
    out = []
    for part in s.split(","):
        if "-" in part: a, b = part.split("-"); out += list(range(int(a), int(b) + 1))
        else: out.append(int(part))
    return out
FRAMES = parse(FR)
random.seed(5)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 360; sc.render.fps = 24
# ---------- optional free assets from Poly Haven (the runner has internet); falls back to procedural
ASSETS = os.path.join(HERE, "assets"); os.makedirs(ASSETS, exist_ok=True)
def fetch(url, name):
    p = os.path.join(ASSETS, name)
    if os.path.exists(p) and os.path.getsize(p) > 1000: return p
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=40) as r, open(p, "wb") as f: f.write(r.read())
        print("DOWNLOADED", name, os.path.getsize(p)); return p
    except Exception as e:
        print("DOWNLOAD FAILED", name, e); return None
hdri = fetch("https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/studio_small_09_1k.hdr", "studio.hdr")
wood = fetch("https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/wood_floor_deck/wood_floor_deck_diff_1k.jpg", "wood.jpg")
# ---------- helpers
def nodes_of(m): m.use_nodes = True; return m.node_tree.nodes, m.node_tree.links
def principled(m): return m.node_tree.nodes["Principled BSDF"]
def mat(name, rgb, rough=.5, metal=0, **kw):
    m = bpy.data.materials.new(name); n, l = nodes_of(m); b = principled(m)
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    for k, v in kw.items(): b.inputs[k].default_value = v
    return m
def emit_mat(name, rgb, strength):
    m = bpy.data.materials.new(name); n, l = nodes_of(m); n.clear()
    e = n.new("ShaderNodeEmission"); e.inputs["Color"].default_value = (*rgb, 1); e.inputs["Strength"].default_value = strength
    o = n.new("ShaderNodeOutputMaterial"); l.new(e.outputs[0], o.inputs[0]); return m
def fabric(name, rgb, dirty=False, rough=.85):
    m = bpy.data.materials.new(name); n, l = nodes_of(m); b = principled(m)
    b.inputs["Roughness"].default_value = rough; b.inputs["Sheen Weight"].default_value = .6; b.inputs["Sheen Roughness"].default_value = .4
    tc = n.new("ShaderNodeTexCoord"); wv = n.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.inputs["Scale"].default_value = 260; wv.inputs["Distortion"].default_value = 1.5
    l.new(tc.outputs["Object"], wv.inputs["Vector"])
    if not dirty:
        bump = n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = .15; l.new(wv.outputs["Fac"], bump.inputs["Height"]); l.new(bump.outputs["Normal"], b.inputs["Normal"])
    if dirty:
        nz = n.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.5; nz.inputs["Detail"].default_value = 6; nz.inputs["Roughness"].default_value = .7
        l.new(tc.outputs["Object"], nz.inputs["Vector"])
        ramp = n.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].position = .5; ramp.color_ramp.elements[1].position = .58
        ramp.color_ramp.elements[0].color = (.16, .11, .06, 1); ramp.color_ramp.elements[1].color = (*rgb, 1)
        l.new(nz.outputs["Fac"], ramp.inputs["Fac"]); l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*rgb, 1)
    return m
def put(o, m): o.data.materials.append(m); return o
def cube(name, loc, size, m, bevel=0):
    bpy.ops.mesh.primitive_cube_add(location=loc); o = bpy.context.active_object; o.name = name; o.scale = size; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); put(o, m)
    if bevel:
        bv = o.modifiers.new("bv", 'BEVEL'); bv.width = bevel; bv.segments = 4
    bpy.ops.object.shade_smooth(); return o
def cyl(name, loc, r, d, m, rot=(0, 0, 0), v=48):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d, location=loc, rotation=rot, vertices=v); o = bpy.context.active_object; o.name = name; put(o, m); bpy.ops.object.shade_smooth(); return o
def sphere(name, loc, r, m, seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=seg, ring_count=seg // 2); o = bpy.context.active_object; o.name = name; put(o, m); bpy.ops.object.shade_smooth(); return o
def plane(name, loc, size, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot); o = bpy.context.active_object; o.name = name; o.scale = (size[0], size[1], 1); put(o, m); return o
CRUM = bpy.data.textures.new("crum", 'CLOUDS'); CRUM.noise_scale = .22; CRUM.noise_depth = 3
FINE = bpy.data.textures.new("fine", 'CLOUDS'); FINE.noise_scale = .06; FINE.noise_depth = 2
def crumple(o, strength=.07):
    s = o.modifiers.new("sub", 'SUBSURF'); s.levels = 2; s.render_levels = 3
    d = o.modifiers.new("d", 'DISPLACE'); d.texture = CRUM; d.strength = strength; d.mid_level = .5
    d2 = o.modifiers.new("d2", 'DISPLACE'); d2.texture = FINE; d2.strength = strength * .35
def key(o, frame, **kw):
    for k, v in kw.items(): setattr(o, k, v); o.keyframe_insert(k, frame=frame)
def area_light(name, loc, target, energy, size, color=(1, 1, 1)):
    bpy.ops.object.light_add(type='AREA', location=loc); L = bpy.context.active_object; L.name = name; L.data.energy = energy; L.data.size = size; L.data.color = color
    c = L.constraints.new('TRACK_TO'); c.target = target; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'; return L
def empty(name, loc):
    e = bpy.data.objects.new(name, None); e.location = loc; bpy.context.collection.objects.link(e); return e
def camera(name, frame_a, frame_b, p0, p1, t0, t1, fstop=2.8, lens=45):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 36
    cam = bpy.data.objects.new(name, cd); bpy.context.collection.objects.link(cam)
    tgt = empty(name + "_t", t0)
    c = cam.constraints.new('TRACK_TO'); c.target = tgt; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
    cd.dof.use_dof = True; cd.dof.focus_object = tgt; cd.dof.aperture_fstop = fstop
    key(cam, frame_a, location=Vector(p0)); key(cam, frame_b, location=Vector(p1)); key(tgt, frame_a, location=Vector(t0)); key(tgt, frame_b, location=Vector(t1))
    m = sc.timeline_markers.new(name, frame=frame_a); m.camera = cam; return cam
green, darkgreen = (.0, .5, .14), (.0, .3, .1)
# ---------- world
sc.world = bpy.data.worlds.new("w"); wn, wl = nodes_of(sc.world)
bg = wn["Background"]
if hdri:
    env = wn.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(hdri); wl.new(env.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .55
else:
    bg.inputs[0].default_value = (.75, .8, .85, 1); bg.inputs[1].default_value = .5
def floor_mat(rgb, rough):
    if wood:
        m = bpy.data.materials.new("floor"); n, l = nodes_of(m); b = principled(m); im = n.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(wood)
        mp = n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (2.2, 2.2, 2.2); tc = n.new("ShaderNodeTexCoord"); l.new(tc.outputs["UV"], mp.inputs[0]); l.new(mp.outputs[0], im.inputs[0])
        hs = n.new("ShaderNodeHueSaturation"); hs.inputs["Value"].default_value = rgb[0]; hs.inputs["Saturation"].default_value = rgb[1]; l.new(im.outputs["Color"], hs.inputs["Color"]); l.new(hs.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough; return m
    return mat("floor", rgb, rough)
# ====================== SHOT 1: dirty pile  (origin 0,0,0)
O1 = Vector((0, 0, 0))
plane("floor1", O1 + Vector((0, 0, 0)), (14, 14), floor_mat((.5, .45, .5), .8))
plane("wall1", O1 + Vector((0, 3.2, 1.5)), (14, 5), mat("wall1", (.42, .4, .36), .95), rot=(math.pi / 2, 0, 0))
cols = [(.04, .1, .38), (.6, .6, .56), (.5, .06, .05), (.04, .32, .12), (.62, .45, .04), (.3, .3, .33), (.32, .12, .4)]
def sheet(name, loc, w, h, m, wr=.08):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=70, y_subdivisions=70, size=1, location=loc); o = bpy.context.active_object; o.name = name; o.scale = (w, h, 1); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); put(o, m)
    return o
def wrinkle(o, st=.08, bend=0.0, axis='Y'):
    if bend:
        bd = o.modifiers.new("bend", 'SIMPLE_DEFORM'); bd.deform_method = 'BEND'; bd.deform_axis = axis; bd.angle = bend
    d = o.modifiers.new("d", 'DISPLACE'); d.texture = CRUM; d.strength = st; d.mid_level = .5
    d2 = o.modifiers.new("d2", 'DISPLACE'); d2.texture = FINE; d2.strength = st * .3
    so = o.modifiers.new("so", 'SOLIDIFY'); so.thickness = .012
    bpy.ops.object.shade_smooth()
CRUM.noise_scale = .13
for i in range(12):
    c = cols[i % len(cols)]; m = fabric("dirty%d" % i, c, dirty=True)
    r = random.Random(i); x, y = r.uniform(-.2, .2), r.uniform(-.14, .14); z = .03 + (i // 4) * .07 + r.uniform(0, .02)
    o = sheet("g1_%d" % i, O1 + Vector((x, y, z)), r.uniform(.4, .52), r.uniform(.3, .4), m); o.rotation_euler = (r.uniform(-.3, .3), r.uniform(-.3, .3), r.uniform(0, 6.28)); wrinkle(o, .06, r.choice([-1, 1]) * r.uniform(1.2, 2.6), r.choice(['X', 'Y']))
    if i % 2 == 0:
        sl = sheet("g1s_%d" % i, O1 + Vector((x + .12, y + .08, z + .05)), .2, .11, m); sl.rotation_euler = (r.uniform(-.5, .5), r.uniform(-.5, .5), r.uniform(0, 6.28)); wrinkle(sl, .04, r.choice([-1, 1]) * 1.8, 'X')
# dust motes
dm = emit_mat("dust", (1, .95, .8), 6)
motes = []
for i in range(22):
    r = random.Random(100 + i); o = sphere("mote%d" % i, O1 + Vector((r.uniform(-.8, .8), r.uniform(-.7, .6), r.uniform(.1, .9))), .0045, dm, 8); motes.append(o)
    key(o, 1, location=o.location); key(o, 100, location=o.location + Vector((r.uniform(-.15, .15), r.uniform(-.1, .1), r.uniform(.05, .2))))
t1 = empty("t1k", O1 + Vector((0, 0, .15)))
area_light("key1", O1 + Vector((1.6, -1.8, 1.6)), t1, 260, 1.2, (1, .88, .7)); area_light("fill1", O1 + Vector((-1.8, -1.2, .9)), t1, 60, 1.5, (.75, .85, 1))
camera("cam1", 1, 100, O1 + Vector((.9, -1.6, .85)), O1 + Vector((.35, -1.0, .55)), O1 + Vector((0, 0, .08)), O1 + Vector((0, 0, .06)), fstop=2.8)
# ====================== SHOT 2: washer  (origin 30,0,0)
O2 = Vector((30, 0, 0))
plane("floor2", O2, (14, 14), mat("floor2", (.85, .88, .86), .12))
grad = bpy.data.materials.new("wall2"); n, l = nodes_of(grad); b = principled(grad); tc = n.new("ShaderNodeTexCoord"); gr = n.new("ShaderNodeTexGradient"); l.new(tc.outputs["Object"], gr.inputs[0])
rp = n.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (.0, .12, .05, 1); rp.color_ramp.elements[1].color = (.02, .42, .15, 1); l.new(gr.outputs["Fac"], rp.inputs["Fac"]); l.new(rp.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .6
wall2 = plane("wall2", O2 + Vector((0, 1.2, 1.5)), (14, 5), grad, rot=(math.pi / 2, 0, 0))
white = mat("wash_body", (.93, .94, .95), .22, coat_w=0) if False else mat("wash_body", (.93, .94, .95), .22)
body = cube("washer", O2 + Vector((0, 0, .425)), (.3, .325, .425), white, bevel=.035)
cube("panel", O2 + Vector((0, -.326, .79)), (.28, .004, .05), mat("panel", (.04, .05, .06), .3), bevel=.004)
for i, x in enumerate((-.18, -.1)): cyl("knob%d" % i, O2 + Vector((x, -.335, .79)), .022, .02, mat("knob", (.7, .72, .75), .25, 1), rot=(math.pi / 2, 0, 0), v=24)
sphere("led", O2 + Vector((.2, -.33, .79)), .01, emit_mat("led", (.2, 1, .5), 12), 10)
chrome = mat("chrome", (.85, .86, .88), .12, 1)
ring = bpy.data.objects.new("ring", bpy.data.meshes.new("ring")); bpy.context.collection.objects.link(ring)
bpy.ops.mesh.primitive_torus_add(location=O2 + Vector((0, -.335, .44)), rotation=(math.pi / 2, 0, 0), major_radius=.2, minor_radius=.028, major_segments=64, minor_segments=20); put(bpy.context.active_object, chrome); bpy.ops.object.shade_smooth()
glass = bpy.data.materials.new("glass"); n, l = nodes_of(glass); n.clear(); g = n.new("ShaderNodeBsdfGlass"); g.inputs["Roughness"].default_value = .02; g.inputs["IOR"].default_value = 1.45; g.inputs["Color"].default_value = (.92, 1, .97, 1)
go = n.new("ShaderNodeOutputMaterial"); l.new(g.outputs[0], go.inputs[0])
cyl("glassdoor", O2 + Vector((0, -.345, .44)), .195, .012, glass, rot=(math.pi / 2, 0, 0), v=64)
cyl("drumback", O2 + Vector((0, -.22, .44)), .19, .02, mat("drumback", (.1, .11, .12), .4, .8), rot=(math.pi / 2, 0, 0), v=64)
cyl("drumwall", O2 + Vector((0, -.27, .44)), .2, .1, mat("drumw", (.55, .57, .6), .3, 1), rot=(math.pi / 2, 0, 0), v=64)
drum = empty("drum", O2 + Vector((0, -.26, .44)))
wcols = [(.9, .9, .92), (.1, .6, .35), (.95, .8, .3), (.3, .55, .9), (.95, .95, .95), (.9, .35, .35)]
for i in range(6):
    a = i * 1.047; o = sphere("dc%d" % i, O2 + Vector((math.cos(a) * .1, -.26, .44 + math.sin(a) * .1)), .07, fabric("wc%d" % i, wcols[i], rough=.8), 16); o.scale = (1.2, .7, 1); o.parent = drum; o.matrix_parent_inverse = drum.matrix_world.inverted()
drum.rotation_mode = 'XYZ'
key(drum, 101, rotation_euler=(0, 0, 0)); key(drum, 200, rotation_euler=(0, math.radians(-1500), 0))
for fc in []: pass
foam = mat("foam", (1, 1, 1), .08, 0, **{"Emission Strength": .15})
bub = []
for i in range(46):
    r = random.Random(300 + i); a = r.uniform(0, 6.28); rr = r.uniform(0, .15)
    o = sphere("b%d" % i, O2 + Vector((math.cos(a) * rr, -.2, .44 + math.sin(a) * rr)), r.uniform(.012, .03), foam, 12)
    st = 101 + r.randint(0, 50); key(o, st, location=o.location); o.scale = (0, 0, 0); key(o, st - 1, scale=(0, 0, 0)); key(o, st + 4, scale=(1, 1, 1))
    key(o, 200, location=o.location + Vector((r.uniform(-.25, .25), -r.uniform(.05, .5), r.uniform(.15, .75)))); key(o, 199, scale=(1, 1, 1)); 
t2 = empty("t2k", O2 + Vector((0, -.3, .44)))
area_light("key2", O2 + Vector((1.2, -2.0, 1.8)), t2, 420, 1.6); area_light("rim2", O2 + Vector((-1.5, -.5, 1.4)), t2, 150, 1.0, (.8, 1, .9))
camera("cam2", 101, 200, O2 + Vector((.5, -2.0, .72)), O2 + Vector((.15, -1.3, .54)), O2 + Vector((0, -.3, .45)), O2 + Vector((0, -.3, .44)), fstop=2.4)
# ====================== SHOT 3: fresh folded stack (origin 60,0,0)
O3 = Vector((60, 0, 0))
plane("floor3", O3, (14, 14), floor_mat((1.0, .8, .4), .4)); plane("wall3", O3 + Vector((0, 2.5, 1.5)), (14, 5), grad, rot=(math.pi / 2, 0, 0))
tcols = [(.97, .97, .98), (.8, .95, .86), (.97, .97, .98), (.9, .95, 1)]
tcols = [(.97, .97, .98), (.75, .93, .82), (.95, .97, 1), (.97, .97, .98)]
for i, c in enumerate(tcols):
    r = random.Random(40 + i); o = cube("fold%d" % i, O3 + Vector((r.uniform(-.008, .008), r.uniform(-.008, .008), .033 + i * .068)), (.2 - i * .006, .15 - i * .004, .033), fabric("fresh%d" % i, c, rough=.7), bevel=.014); o.rotation_euler = (0, 0, r.uniform(-.05, .05))
    sub = o.modifiers.new("s", 'SUBSURF'); sub.levels = 1; sub.render_levels = 2
cube("ribbon", O3 + Vector((.07, 0, .135)), (.012, .158, .142), mat("ribbon", green, .35), bevel=.004)
logo_img = bpy.data.images.load(os.path.join(ROOT, "brand", "logo-transparent.png"))
def logo_mat(strength):
    m = bpy.data.materials.new("logo"); n, l = nodes_of(m); n.clear(); im = n.new("ShaderNodeTexImage"); im.image = logo_img; tr = n.new("ShaderNodeBsdfTransparent"); em = n.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = strength
    mx = n.new("ShaderNodeMixShader"); o = n.new("ShaderNodeOutputMaterial"); l.new(im.outputs["Color"], em.inputs["Color"]); l.new(im.outputs["Alpha"], mx.inputs[0]); l.new(tr.outputs[0], mx.inputs[1]); l.new(em.outputs[0], mx.inputs[2]); l.new(mx.outputs[0], o.inputs[0]); return m
tag = plane("tag", O3 + Vector((.07, -.162, .15)), (.11, .098), logo_mat(1.0), rot=(math.pi / 2, 0, 0))
# small second stack (towels)
for i in range(3):
    cube("tow%d" % i, O3 + Vector((.42, -.08, .04 + i * .075)), (.15, .11, .035), fabric("tow%d" % i, [(.1, .6, .32), (.97, .97, .98), (.1, .6, .32)][i], rough=.9), bevel=.014)
spark = emit_mat("spark", (1, 1, .92), 30)
for i in range(16):
    r = random.Random(500 + i); p = O3 + Vector((r.uniform(-.35, .5), r.uniform(-.2, .1), r.uniform(.05, .35))); sz = r.uniform(.02, .04)
    for rot in (0, math.pi / 2):
        s = cube("sp%d_%d" % (i, int(rot)), p, (sz, .001, .0035), spark); s.rotation_euler = (math.pi / 2 - .0, 0, rot) if False else (0, 0, 0); s.rotation_euler = (0, 0, 0) if rot == 0 else (0, math.pi / 2, 0)
        st = 205 + r.randint(0, 60); s.scale = (0, 0, 0)
        key(s, st, scale=(0, 0, 0)); key(s, st + 6, scale=(1, 1, 1)); key(s, st + 14, scale=(0, 0, 0))
t3 = empty("t3k", O3 + Vector((.1, 0, .12)))
area_light("key3", O3 + Vector((1.0, -1.5, 1.4)), t3, 320, 1.4, (1, .95, .88)); area_light("rim3", O3 + Vector((-1.2, 1.0, .9)), t3, 160, 1.0, (.8, 1, .9))
camera("cam3", 201, 288, O3 + Vector((-.55, -1.1, .3)), O3 + Vector((.3, -1.0, .26)), O3 + Vector((.1, 0, .13)), O3 + Vector((.18, 0, .13)), fstop=2.8, lens=50)
# ====================== SHOT 4: logo (origin 90,0,0)
O4 = Vector((90, 0, 0))
bg4 = bpy.data.materials.new("bg4"); n, l = nodes_of(bg4); n.clear(); tc = n.new("ShaderNodeTexCoord"); gr = n.new("ShaderNodeTexGradient"); l.new(tc.outputs["Object"], gr.inputs[0])
rp = n.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (.55, .88, .66, 1); rp.color_ramp.elements[1].color = (1, 1, 1, 1); l.new(gr.outputs["Fac"], rp.inputs["Fac"])
em = n.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 1.0; l.new(rp.outputs["Color"], em.inputs["Color"]); oo = n.new("ShaderNodeOutputMaterial"); l.new(em.outputs[0], oo.inputs[0])
plane("bg4", O4 + Vector((0, 2.5, .3)), (9, 9), bg4, rot=(math.pi / 2, 0, 0))
bk = emit_mat("bokeh", (.25, .8, .45), 1.4)
for i in range(30):
    r = random.Random(700 + i); o = sphere("bk%d" % i, O4 + Vector((r.uniform(-1.4, 1.4), r.uniform(.8, 2.2), r.uniform(-.9, 1.1))), r.uniform(.03, .09), bk, 12)
    key(o, 289, location=o.location); key(o, 360, location=o.location + Vector((r.uniform(-.1, .1), 0, r.uniform(.1, .3))))
lg = plane("logo4", O4 + Vector((0, 0, .36)), (1.0, .89), logo_mat(1.1), rot=(math.pi / 2, 0, 0))
key(lg, 289, scale=(.78, .78, .78)); key(lg, 322, scale=(1, 1, 1)); key(lg, 360, scale=(1.04, 1.04, 1.04))
t4 = empty("t4k", O4 + Vector((0, 0, .05)))
camera("cam4", 289, 360, O4 + Vector((0, -3.0, .05)), O4 + Vector((0, -2.9, .05)), O4 + Vector((0, 0, .05)), O4 + Vector((0, 0, .05)), fstop=4.0)
# ---------- render settings
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True
try: sc.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
sc.cycles.max_bounces = 6; sc.cycles.glossy_bounces = 4; sc.cycles.transmission_bounces = 6; sc.cycles.use_adaptive_sampling = True
sc.render.use_motion_blur = True
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, SCALE
sc.render.image_settings.file_format = 'PNG'
for vt in ('AgX',):
    try: sc.view_settings.view_transform = vt; print('VIEW', vt); break
    except Exception: pass
sc.view_settings.look = 'None'
for o in bpy.data.objects:
    if o.name.startswith(('fold', 'ribbon', 'tag', 'tow')): print('OBJ', o.name, tuple(round(v, 3) for v in o.location), tuple(round(v, 3) for v in o.dimensions), [m.name for m in o.data.materials] if o.data else '')
import time
for f in FRAMES:
    sc.frame_set(f); sc.render.filepath = os.path.join(OUTDIR, "f%03d.png" % f); t = time.time(); bpy.ops.render.render(write_still=True); print("FRAME", f, "%.1f s" % (time.time() - t), flush=True)
