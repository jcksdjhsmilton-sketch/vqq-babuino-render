"""VQQ Babuino: cena 3D low-poly (Blender 4.2 / Cycles).
Tudo e funcao do tempo t (segundos), entao qualquer chunk renderiza sozinho.

Uso:
  blender -b -P blender/scene.py -- --timeline out/timeline.json --out frames --start 0 --end 29 [--samples 128] [--res 100]
Saida: frames/f_00000.png ... (1080x1920)
"""
import argparse, json, math, os, random, sys
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--timeline", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--start", type=int, default=0)
ap.add_argument("--end", type=int, default=0)
ap.add_argument("--samples", type=int, default=128)
ap.add_argument("--res", type=int, default=100)
A = ap.parse_args(argv)

TL = json.load(open(A.timeline, encoding="utf-8"))
FPS = TL["fps"]
DUR = TL["duration"]
SENT = {s["id"]: s for s in TL["sentences"]}
SHOTS = TL["shots"]

PI = math.pi
sin, cos = math.sin, math.cos


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def lerp(a, b, k):
    return a + (b - a) * k


def lerp3(a, b, k):
    return tuple(lerp(x, y, k) for x, y in zip(a, b))


def look_rot(src, dst):
    d = Vector(dst) - Vector(src)
    return d.to_track_quat("-Z", "Y").to_euler()


# ------------------------------------------------------------------ cena base
bpy.ops.wm.read_factory_settings(use_empty=True)
SCN = bpy.context.scene
random.seed(7)

COLL = {}
CUR = None


def set_coll(name):
    global CUR
    if name not in COLL:
        c = bpy.data.collections.new(name)
        SCN.collection.children.link(c)
        COLL[name] = c
    CUR = COLL[name]


def reg(obj):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    CUR.objects.link(obj)
    return obj


MATS = {}


def mat(name, color, rough=0.8, emit=0.0, ecol=None, metallic=0.0):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    e = ecol or color
    b.inputs["Emission Color"].default_value = (e[0], e[1], e[2], 1.0)
    b.inputs["Emission Strength"].default_value = emit
    MATS[name] = m
    return m


def emit_of(m):
    return m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]


def prim(kind, loc=(0, 0, 0), sc=(1, 1, 1), rot=(0, 0, 0), m=None, parent=None):
    if kind == "sphere":
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=loc)
    elif kind == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=1, depth=1, location=loc)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=5, radius1=1, radius2=0, depth=1, location=loc)
    else:
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.scale = sc
    o.rotation_euler = rot
    if m:
        o.data.materials.append(m)
    reg(o)
    if parent:
        o.parent = parent
    return o


def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    reg(o)
    o.location = loc
    if parent:
        o.parent = parent
    return o


def make_text(body, size, m, loc, rot=(PI / 2, 0, 0), name="txt", extrude=0.05):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.bevel_depth = 0.008
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.materials.append(m)
    o = bpy.data.objects.new(name, cu)
    reg(o)
    o.location = loc
    o.rotation_euler = rot
    return o


def add_light(kind, name, energy, color, loc, target=None, size=None, angle=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = color
    if size is not None:
        ld.size = size
    if angle is not None and kind == "SUN":
        ld.angle = angle
    o = bpy.data.objects.new(name, ld)
    reg(o)
    o.location = loc
    if target:
        o.rotation_euler = look_rot(loc, target)
    return o


# ------------------------------------------------------------------ mundo (ceu de por do sol)
set_coll("ENV")
W = bpy.data.worlds.new("W")
SCN.world = W
W.use_nodes = True
nt = W.node_tree
nt.nodes.clear()
tc = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
mr = nt.nodes.new("ShaderNodeMapRange")
ramp = nt.nodes.new("ShaderNodeValToRGB")
bg = nt.nodes.new("ShaderNodeBackground")
wo = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
mr.inputs["From Min"].default_value = -0.05
mr.inputs["From Max"].default_value = 0.75
mr.clamp = True
nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
el = ramp.color_ramp.elements
el[0].position = 0.0
el[0].color = (1.0, 0.55, 0.18, 1.0)
el[1].position = 1.0
el[1].color = (0.08, 0.13, 0.36, 1.0)
mid = el.new(0.3)
mid.color = (0.95, 0.30, 0.22, 1.0)
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 1.1
nt.links.new(bg.outputs["Background"], wo.inputs["Surface"])

# luzes
add_light("SUN", "key", 3.4, (1.0, 0.74, 0.48), (-6, -6, 8), target=(0, 0, 0.5), angle=0.03)
add_light("SUN", "rim", 1.6, (0.55, 0.72, 1.0), (4, 10, 4), target=(0, 0, 0.5), angle=0.05)
add_light("AREA", "fill", 150, (1.0, 0.85, 0.7), (4, -5, 3), target=(0, 0, 0.6), size=4)

# chao
mground = mat("ground", (0.40, 0.28, 0.14), 1.0)
bpy.ops.mesh.primitive_plane_add(size=1500, location=(0, 0, 0))
gr = bpy.context.active_object
gr.data.materials.append(mground)
reg(gr)

# morros distantes
mhill = mat("hill", (0.22, 0.15, 0.18), 1.0)
for loc, sc in (((-30, 120, -2), (60, 18, 9)), ((70, 110, -2), (50, 14, 7)),
                ((0, -130, -2), (70, 16, 8)), ((-80, -90, -2), (45, 14, 8)), ((90, -70, -2), (40, 12, 6))):
    prim("sphere", loc, sc, m=mhill)

# tufos de capim (mesma malha, varias copias)
mt1 = mat("tuft1", (0.62, 0.45, 0.18), 1.0)
mt2 = mat("tuft2", (0.45, 0.32, 0.12), 1.0)
bpy.ops.mesh.primitive_cone_add(vertices=5, radius1=1, radius2=0, depth=1, location=(0, 0, -50))
base = bpy.context.active_object
tuft_mesh = base.data
reg(base)
base.hide_render = True
n = 0
while n < 320:
    r = random.uniform(2.0, 32.0)
    a = random.uniform(0, 2 * PI)
    x, y = r * cos(a), r * sin(a)
    if abs(x) < 2.4 and abs(y) < 1.8:
        continue
    h = random.uniform(0.18, 0.42)
    o = bpy.data.objects.new("tuft", tuft_mesh)
    o.location = (x, y, h / 2)
    o.scale = (0.05, 0.05, h)
    o.rotation_euler = (random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), random.uniform(0, 3))
    o.data = tuft_mesh
    o.active_material = mt1 if n % 2 else mt2
    reg(o)
    n += 1

# pedras
mrock = mat("rock", (0.33, 0.28, 0.25), 0.9)
for i in range(16):
    r = random.uniform(4.5, 16)
    a = random.uniform(0, 2 * PI)
    s = random.uniform(0.25, 0.9)
    prim("sphere", (r * cos(a), r * sin(a), s * 0.25), (s, s * random.uniform(0.7, 1.2), s * 0.5),
         (0, 0, random.uniform(0, 3)), mrock)

# acacias
mtrunk = mat("trunk", (0.18, 0.12, 0.08), 0.9)
mleaf = mat("leaf", (0.30, 0.34, 0.10), 0.9)
for i in range(14):
    r = random.uniform(12, 30)
    a = random.uniform(0, 2 * PI)
    x, y = r * cos(a), r * sin(a)
    hh = random.uniform(3.0, 4.6)
    prim("cyl", (x, y, hh / 2), (0.16, 0.16, hh), m=mtrunk)
    prim("sphere", (x, y, hh + 0.2), (random.uniform(2.0, 3.2), random.uniform(2.0, 3.2), 0.55), m=mleaf)

# camera
cam_data = bpy.data.cameras.new("cam")
cam_data.lens = 35
cam_data.sensor_fit = "AUTO"
cam_data.shift_y = 0.03
cam_data.dof.use_dof = True
cam_data.dof.aperture_fstop = 4.0
cam = bpy.data.objects.new("cam", cam_data)
reg(cam)
SCN.camera = cam

# ------------------------------------------------------------------ babuino
RUMP_MAT = mat("rump_red", (0.9, 0.02, 0.03), 0.45, emit=2.6, ecol=(1.0, 0.05, 0.03))
BAB = {}


def make_baboon(tag, female, fur, mane, ph):
    set_coll("ACT_" + tag)
    root = empty("root_" + tag)
    mf = mat("fur_" + tag, fur, 0.95)
    mm = mat("mane_" + tag, mane, 0.95)
    md = mat("dark", (0.045, 0.035, 0.03), 0.55)
    me = mat("eye", (0.32, 0.17, 0.04), 0.15)

    def P(kind, loc, sc, m, par=None, rot=(0, 0, 0)):
        return prim(kind, loc, sc, rot, m, par or root)

    P("sphere", (0, 0, 0.55), (0.27, 0.5, 0.25), mf)
    P("sphere", (0, 0.28, 0.64), (0.29, 0.3, 0.28), mm)
    for sx in (-1, 1):
        P("cyl", (sx * 0.17, 0.32, 0.28), (0.065, 0.065, 0.5), mf)
        P("sphere", (sx * 0.17, 0.35, 0.03), (0.07, 0.10, 0.04), md)
        P("sphere", (sx * 0.2, -0.28, 0.40), (0.11, 0.16, 0.20), mf)
        P("cyl", (sx * 0.19, -0.26, 0.17), (0.06, 0.06, 0.34), mf)
        P("sphere", (sx * 0.19, -0.22, 0.03), (0.07, 0.12, 0.04), md)
    head = empty("head_" + tag, (0, 0.55, 0.70), root)
    P("sphere", (0, 0.23, 0.02), (0.15, 0.17, 0.15), mf, head)
    P("sphere", (0, 0.43, -0.04), (0.10, 0.17, 0.09), md, head)
    P("sphere", (0, 0.58, -0.03), (0.045, 0.045, 0.045), md, head)
    P("sphere", (0, 0.33, 0.10), (0.13, 0.07, 0.04), md, head)
    for sx in (-1, 1):
        P("sphere", (sx * 0.07, 0.36, 0.07), (0.028, 0.028, 0.028), me, head)
        P("sphere", (sx * 0.15, 0.17, 0.04), (0.04, 0.05, 0.06), md, head)
        P("sphere", (sx * 0.10, 0.26, -0.02), (0.07, 0.09, 0.08), mm, head)
    rump = empty("rump_" + tag, (0, -0.48, 0.52), root)
    light = None
    if female:
        P("sphere", (0, -0.06, 0), (0.21, 0.15, 0.20), RUMP_MAT, rump)
        ld = bpy.data.lights.new("rumpL", "POINT")
        ld.color = (1.0, 0.08, 0.05)
        ld.energy = 40
        ld.shadow_soft_size = 0.12
        light = bpy.data.objects.new("rumpL", ld)
        reg(light)
        light.location = (0, -0.28, 0.02)
        light.parent = rump
    else:
        P("sphere", (0, -0.04, 0), (0.12, 0.08, 0.10), mat("callus", (0.40, 0.28, 0.28), 0.5), rump)
    # rabo
    P("cyl", (0, -0.65, 0.63), (0.035, 0.035, 0.26), mf, rot=(0.9, 0, 0))
    P("cyl", (0, -0.78, 0.84), (0.032, 0.032, 0.26), mf, rot=(0.2, 0, 0))
    P("cyl", (0, -0.736, 1.047), (0.03, 0.03, 0.20), md, rot=(-0.7, 0, 0))
    BAB[tag] = {"root": root, "head": head, "rump": rump, "light": light, "ph": ph}


make_baboon("F", True, (0.33, 0.26, 0.15), (0.50, 0.43, 0.28), 0.0)
make_baboon("M1", False, (0.26, 0.20, 0.12), (0.46, 0.40, 0.30), 1.7)
make_baboon("M2", False, (0.24, 0.19, 0.13), (0.42, 0.37, 0.27), 3.1)

# ------------------------------------------------------------------ mandril (primo da cara azul)
set_coll("P_MAND")
MAND = empty("mand", (0, 0.6, 0.85))
mmf = mat("mand_fur", (0.28, 0.24, 0.14), 0.95)
mdk = mat("mand_dark", (0.05, 0.04, 0.04), 0.5)
mred = mat("mand_red", (0.85, 0.05, 0.06), 0.4, emit=0.6)
mblue = mat("mand_blue", (0.05, 0.28, 0.95), 0.4, emit=0.8, ecol=(0.1, 0.4, 1.0))
mor = mat("mand_beard", (0.95, 0.55, 0.12), 0.9)
meye = mat("eye", (0.32, 0.17, 0.04), 0.15)
prim("sphere", (0, 0, 0), (0.22, 0.24, 0.22), m=mmf, parent=MAND)
prim("sphere", (0, 0.28, -0.08), (0.12, 0.20, 0.10), m=mdk, parent=MAND)
prim("sphere", (0, 0.30, 0.03), (0.035, 0.22, 0.035), m=mred, parent=MAND)
prim("sphere", (0, 0.49, -0.06), (0.065, 0.065, 0.065), m=mred, parent=MAND)
prim("sphere", (0, 0.12, -0.25), (0.11, 0.09, 0.13), m=mor, parent=MAND)
prim("sphere", (0, -0.25, -0.3), (0.42, 0.32, 0.36), m=mmf, parent=MAND)
prim("sphere", (0, 0.17, 0.12), (0.14, 0.06, 0.04), m=mdk, parent=MAND)
for sx in (-1, 1):
    prim("sphere", (sx * 0.15, 0.27, -0.06), (0.045, 0.18, 0.07), (0, 0, sx * 0.15), mblue, MAND)
    prim("sphere", (sx * 0.09, 0.19, 0.08), (0.035, 0.035, 0.035), m=meye, parent=MAND)
    prim("sphere", (sx * 0.2, 0.0, 0.0), (0.04, 0.05, 0.07), m=mdk, parent=MAND)

# ------------------------------------------------------------------ botao (ninguem aperta)
set_coll("P_BTN")
BTN = empty("btn", (0, 0.5, 0))
BTN_MAT = mat("btn_red", (0.9, 0.03, 0.04), 0.35, emit=3.0, ecol=(1.0, 0.08, 0.05))
prim("cyl", (0, 0, 0.20), (0.55, 0.55, 0.40), m=mat("metal", (0.35, 0.37, 0.42), 0.35, metallic=0.9), parent=BTN)
prim("cyl", (0, 0, 0.43), (0.45, 0.45, 0.06), m=mat("yellow", (0.95, 0.75, 0.05), 0.5), parent=BTN)
prim("cyl", (0, 0, 0.53), (0.34, 0.34, 0.16), m=BTN_MAT, parent=BTN)
bl = bpy.data.lights.new("btnL", "POINT")
bl.color = (1.0, 0.1, 0.06)
bl.energy = 60
bl.shadow_soft_size = 0.2
BTN_L = bpy.data.objects.new("btnL", bl)
reg(BTN_L)
BTN_L.location = (0, 0, 0.9)
BTN_L.parent = BTN

# ------------------------------------------------------------------ frasco (botao quimico)
set_coll("P_FLASK")
FLASK = empty("flask", (0, 0.5, 0))
LIQ = mat("liquid", (0.1, 0.9, 0.8), 0.2, emit=1.8, ecol=(0.1, 1.0, 0.85))
glass = mat("glass", (0.75, 0.9, 1.0), 0.1)
prim("cyl", (0, 0, 0.12), (0.5, 0.5, 0.24), m=mat("pedestal", (0.3, 0.3, 0.34), 0.5), parent=FLASK)
prim("sphere", (0, 0, 0.58), (0.40, 0.40, 0.40), m=glass, parent=FLASK)
prim("sphere", (0, 0, 0.52), (0.33, 0.33, 0.30), m=LIQ, parent=FLASK)
prim("cyl", (0, 0, 1.0), (0.13, 0.13, 0.4), m=glass, parent=FLASK)
BUB = []
for i in range(9):
    BUB.append(prim("sphere", (0, 0, 0.6), (0.04, 0.04, 0.04), m=LIQ, parent=FLASK))

# ------------------------------------------------------------------ interrogacao e relogio (A pergunta certa)
set_coll("P_Q")
MQ = mat("qmark", (0.3, 0.7, 1.0), 0.3, emit=2.5, ecol=(0.3, 0.7, 1.0))
QOBJ = None
try:
    QOBJ = make_text("?", 1.8, MQ, (0, 0.8, 1.1), name="qmark")
except Exception:
    QOBJ = prim("sphere", (0, 0.8, 1.1), (0.4, 0.2, 0.6), m=MQ)

set_coll("P_CLOCK")
CLK = empty("clock", (0, 0.8, 1.1))
CLK.rotation_euler = (PI / 2, 0, 0)
prim("cyl", (0, 0, 0), (0.8, 0.8, 0.10), m=mat("clockface", (0.95, 0.93, 0.85), 0.5), parent=CLK)
prim("cyl", (0, 0, -0.03), (0.9, 0.9, 0.08), m=mat("clockrim", (0.95, 0.75, 0.1), 0.4, metallic=0.6), parent=CLK)
mtick = mat("tick", (0.05, 0.05, 0.08), 0.6)
for k in range(12):
    a = 2 * PI * k / 12
    prim("cube", (0.68 * sin(a), 0.68 * cos(a), 0.06), (0.04, 0.10, 0.03), (0, 0, -a), mtick, CLK)
HMIN = empty("hmin", (0, 0, 0.07), CLK)
HHR = empty("hhr", (0, 0, 0.08), CLK)
prim("cube", (0, 0.30, 0), (0.05, 0.6, 0.03), m=mat("handmin", (0.9, 0.1, 0.1), 0.5), parent=HMIN)
prim("cube", (0, 0.20, 0), (0.07, 0.4, 0.03), m=mtick, parent=HHR)

# ------------------------------------------------------------------ moleculas, placa, faiscas
set_coll("P_MOL")
MMOL = mat("mol", (0.9, 0.3, 1.0), 0.3, emit=3.0, ecol=(0.9, 0.3, 1.0))
MOLS = [prim("sphere", (0, 0, 0), (0.06, 0.06, 0.06), m=MMOL) for _ in range(14)]

set_coll("P_SIGN")
MSIGN = mat("sign", (1.0, 0.2, 0.35), 0.3, emit=4.0, ecol=(1.0, 0.2, 0.35))
try:
    make_text(u"T\u00d4 F\u00c9RTIL", 0.42, MSIGN, (0, -0.7, 1.55), name="sign")
except Exception:
    prim("cube", (0, -0.7, 1.55), (1.2, 0.05, 0.3), m=MSIGN)

set_coll("P_SPARK")
MSP = mat("spark", (1.0, 0.8, 0.2), 0.3, emit=6.0, ecol=(1.0, 0.8, 0.2))
SPARKS = []
for i in range(28):
    a = random.uniform(0, 2 * PI)
    r = random.uniform(0.5, 2.4)
    s = prim("sphere", (r * cos(a), r * sin(a) - 0.3, 0), (0.03, 0.03, 0.03), m=MSP)
    SPARKS.append((s, r * cos(a), r * sin(a) - 0.3, random.random()))

TOGGLE = ["ACT_F", "ACT_M1", "ACT_M2", "P_MAND", "P_BTN", "P_FLASK", "P_Q", "P_CLOCK", "P_MOL", "P_SIGN", "P_SPARK"]

# ------------------------------------------------------------------ cameras por shot
CFG = {
    "hook":     dict(vis=["ACT_F"], a=((0, -4.4, 0.95), (0, -0.4, 0.62)), b=((0, -3.0, 0.85), (0, -0.45, 0.55)), ease="lin"),
    "blink":    dict(vis=["ACT_F"], a=((1.7, -2.3, 0.75), (0, -0.5, 0.55)), b=((1.0, -1.7, 0.7), (0, -0.55, 0.55))),
    "promise":  dict(vis=["ACT_F"], a=((-2.4, -2.6, 1.2), (0, -0.4, 0.6)), b=((-1.3, -3.3, 1.0), (0, -0.45, 0.58))),
    "rumps":    dict(vis=["ACT_F", "ACT_M1"], a=((0.0, -3.2, 0.8), (0.0, -0.5, 0.55)), b=((1.2, -3.0, 0.8), (1.2, -0.5, 0.5))),
    "surta":    dict(vis=["ACT_F", "ACT_M1"], a=((1.5, -3.0, 1.0), (1.2, 0.1, 0.62)), b=((1.3, -2.1, 0.9), (1.2, 0.0, 0.6)), shake=0.03),
    "fight":    dict(vis=["ACT_F", "ACT_M1", "ACT_M2"], a=((0, -3.9, 1.1), (0, 0.0, 0.6)), b=((0, -3.1, 0.95), (0, 0.0, 0.6)), shake=0.025),
    "button":   dict(vis=["P_BTN"], a=((1.6, -2.2, 1.1), (0, 0.5, 0.5)), b=((0.7, -1.3, 0.85), (0, 0.5, 0.52))),
    "dica1":    dict(vis=["ACT_M1"], a=((1.6, 2.7, 0.95), (1.2, 0.85, 0.7)), b=((1.35, 2.0, 0.85), (1.2, 0.85, 0.7))),
    "dica2":    dict(vis=["ACT_F"], a=((-0.7, 2.7, 0.95), (0, 0.85, 0.7)), b=((-0.3, 2.0, 0.85), (0, 0.85, 0.7))),
    "dica3":    dict(vis=["P_FLASK"], a=((-1.9, -1.8, 0.9), (0, 0.5, 0.6)), b=((-0.9, -2.2, 0.8), (0, 0.5, 0.65))),
    "cycle":    dict(vis=["ACT_F"], a=((-2.8, -2.3, 0.9), (0, -0.5, 0.55)), b=((-2.2, -3.0, 0.8), (0, -0.55, 0.55))),
    "mandrill": dict(vis=["P_MAND"], a=((0.9, 2.4, 1.0), (0, 0.6, 0.85)), b=((0.3, 1.7, 0.95), (0, 0.6, 0.85))),
    "twist":    dict(vis=["P_Q", "P_CLOCK"], a=((0, -3.4, 1.1), (0, 0.8, 1.1)), b=((0, -2.4, 1.1), (0, 0.8, 1.1))),
    "reveal":   dict(vis=["ACT_F", "P_MOL", "P_SIGN"], a=((1.4, -2.3, 0.9), (0, -0.5, 0.6)), b=((0, -4.3, 1.4), (0, -0.5, 0.95))),
    "title":    dict(vis=["ACT_F", "P_SPARK"], a=((2.8, -2.6, 0.5), (0, -0.2, 0.7)), b=((-2.4, -3.0, 0.55), (0, -0.2, 0.7))),
    "loop":     dict(vis=["ACT_F"], a=((-3.5, -5.5, 1.9), (0, -0.2, 0.6)), b=((0, -4.4, 0.95), (0, -0.4, 0.62)), ease="out"),
}


def shot_at(t):
    cur = SHOTS[0]
    for s in SHOTS:
        if s["start"] <= t + 1e-6:
            cur = s
    return cur


def tr(o, loc, rot, s):
    o.location = loc
    o.rotation_euler = rot
    o.scale = (s, s, s) if isinstance(s, (int, float)) else s


def apply(f):
    t = f / FPS
    ph = 2 * PI * t / DUR
    sh = shot_at(t)
    sid = sh["id"] if sh["id"] in CFG else "hook"
    cfg = CFG[sid]
    lt = t - sh["start"]
    p = clamp(lt / max(1e-6, sh["end"] - sh["start"] - 1.0 / FPS))

    for n in TOGGLE:
        COLL[n].hide_render = n not in cfg["vis"]

    F, M1, M2 = BAB["F"], BAB["M1"], BAB["M2"]
    tr(F["root"], (0, 0, 0), (0, 0, 0), 1.0)
    tr(M1["root"], (1.2, 0, 0), (0, 0, 0), 1.15)
    tr(M2["root"], (-1.2, 0, 0), (0, 0, 0), 1.15)
    for b in (F, M1, M2):
        b["head"].rotation_euler = (0.03 * sin(9 * ph + b["ph"]), 0, 0.10 * sin(7 * ph + b["ph"]))
        b["rump"].scale = (1, 1, 1)

    idle = 2.6 + 0.4 * sin(20 * ph)
    glow, infl = idle, 1.0

    if sid == "blink":
        glow = 0.1 + 6.0 * clamp(0.5 - 0.9 * cos(2 * PI * 1.5 * lt))
    elif sid == "promise":
        glow = 1.5 + 2.5 * (0.5 - 0.5 * cos(2 * PI * 0.8 * lt))
    elif sid == "rumps":
        glow = 3.2
    elif sid == "surta":
        glow = 3.0
        j = abs(sin(2 * PI * 2.2 * lt)) * 0.28
        tr(M1["root"], (1.2, 0, j), (0, 0, 0.25 * sin(2 * PI * 5 * lt)), 1.15)
        M1["head"].rotation_euler = (0.2 * sin(2 * PI * 6 * lt), 0, 0.55 * sin(2 * PI * 8 * lt))
    elif sid == "fight":
        infl = 1.0 + 1.0 * smooth(p)
        glow = 2.6 + 2.0 * smooth(p)
        d = 0.35 * abs(sin(2 * PI * 1.6 * lt))
        hop = 0.05 * abs(sin(2 * PI * 3.2 * lt))
        tr(M1["root"], (-1.3 + d, 0.2, hop), (0, 0, -PI / 2 + 0.2 * sin(2 * PI * 6 * lt)), 1.15)
        tr(M2["root"], (1.3 - d, 0.2, hop), (0, 0, PI / 2 + 0.2 * sin(2 * PI * 6.5 * lt)), 1.15)
        M1["head"].rotation_euler = (0.25 * sin(2 * PI * 5 * lt), 0, 0.5 * sin(2 * PI * 7 * lt))
        M2["head"].rotation_euler = (0.25 * sin(2 * PI * 5.5 * lt), 0, 0.5 * sin(2 * PI * 7.5 * lt))
    elif sid == "dica1":
        M1["head"].rotation_euler = (0.05, 0, 0.6 * sin(2 * PI * 1.4 * lt))
    elif sid == "dica2":
        glow = 2.0
        F["head"].rotation_euler = (0.1, 0, 0.35 * sin(2 * PI * 0.5 * lt))
    elif sid == "cycle":
        t1, t2 = SENT["s13"]["start"], SENT["s14"]["end"]
        t3, t4 = SENT["s15"]["start"], SENT["s15"]["end"]
        if t < t3:
            infl = 1.0 + 1.1 * smooth((t - t1) / max(0.1, t2 - t1))
        else:
            infl = 2.1 - 1.4 * smooth((t - t3) / max(0.3, t4 - t3))
        glow = 1.8 + 1.4 * infl
    elif sid == "reveal":
        infl = 1.6
        glow = 2.0 + 4.0 * smooth(p * 1.5)
    elif sid == "title":
        infl = 1.5
        glow = 4.5 + 0.5 * sin(2 * PI * 1.2 * lt)
    elif sid == "loop":
        g = idle * smooth((p - 0.15) / 0.7)
        if p < 0.5:
            g *= 0.6 + 0.4 * sin(2 * PI * 9 * lt)
        glow = g

    F["rump"].scale = (infl, infl, infl)
    emit_of(RUMP_MAT).default_value = glow
    F["light"].data.energy = glow * 12

    # adereços
    if sid == "button":
        emit_of(BTN_MAT).default_value = 2.5 + 2.0 * sin(2 * PI * 1.2 * lt)
        BTN.location = (0, 0.5, 0.03 * sin(2 * PI * 0.8 * lt))
    elif sid == "dica3":
        FLASK.rotation_euler = (0, 0, 0.5 * lt)
        emit_of(LIQ).default_value = 1.8 + 0.6 * sin(2 * PI * 1.1 * lt)
        for i, b in enumerate(BUB):
            k = (lt * 0.4 + i / len(BUB)) % 1.0
            b.location = (0.12 * cos(i * 2.1 + 3 * k), 0.12 * sin(i * 2.1 + 3 * k), 0.55 + k * 0.6)
    elif sid == "mandrill":
        MAND.rotation_euler = (0, 0, 0.25 * sin(2 * PI * 0.6 * lt))
    elif sid == "twist":
        s18 = SENT["s18"]["start"]
        COLL["P_Q"].hide_render = t >= s18
        COLL["P_CLOCK"].hide_render = t < s18
        QOBJ.rotation_euler = (PI / 2, 0, 0.3 * sin(2 * PI * 0.7 * lt))
        l2 = max(0.0, t - s18)
        HMIN.rotation_euler = (0, 0, -2 * PI * l2 * 1.0)
        HHR.rotation_euler = (0, 0, -2 * PI * l2 / 12.0)
    elif sid == "reveal":
        COLL["P_SIGN"].hide_render = t < SENT["s21"]["start"]
        for i, o in enumerate(MOLS):
            a = 2 * PI * (0.35 * lt + i / len(MOLS))
            r = 0.45 + 0.25 * (i % 3)
            o.location = (r * cos(a), -0.55 + r * sin(a) * 0.6, 0.55 + 0.25 * sin(1.7 * a))
    elif sid == "title":
        for s, x, y, ph0 in SPARKS:
            k = (lt * 0.5 + ph0) % 1.0
            s.location = (x, y, k * 2.6)
            sc = 0.03 * (0.6 + 0.4 * sin(2 * PI * (lt * 2 + ph0)))
            s.scale = (sc, sc, sc)

    # camera
    e = p
    ease = cfg.get("ease", "smooth")
    if ease == "smooth":
        e = smooth(p)
    elif ease == "out":
        e = 1 - (1 - p) ** 2
    pos = lerp3(cfg["a"][0], cfg["b"][0], e)
    tgt = lerp3(cfg["a"][1], cfg["b"][1], e)
    amp = cfg.get("shake", 0.008) * sin(PI * p)
    pos = (pos[0] + amp * sin(2 * PI * 1.3 * t + 1.0), pos[1] + amp * sin(2 * PI * 1.7 * t + 2.0), pos[2] + amp * sin(2 * PI * 2.1 * t))
    cam.location = pos
    cam.rotation_euler = look_rot(pos, tgt)
    cam.data.dof.focus_distance = max(0.3, (Vector(pos) - Vector(tgt)).length)


# ------------------------------------------------------------------ render
r = SCN.render
r.engine = "CYCLES"
r.resolution_x = 1080
r.resolution_y = 1920
r.resolution_percentage = A.res
r.fps = FPS
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
r.image_settings.color_depth = "8"
r.use_file_extension = True
r.film_transparent = False
cy = SCN.cycles
cy.device = "CPU"
cy.samples = A.samples
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.01
cy.use_denoising = True
try:
    cy.denoiser = "OPENIMAGEDENOISE"
except Exception:
    pass
cy.max_bounces = 6
cy.diffuse_bounces = 3
cy.glossy_bounces = 3
cy.transmission_bounces = 4
cy.sample_clamp_indirect = 10
for vt in ("AgX", "Filmic", "Standard"):
    try:
        SCN.view_settings.view_transform = vt
        break
    except Exception:
        continue
for lk in ("AgX - Punchy", "Punchy", "Medium High Contrast"):
    try:
        SCN.view_settings.look = lk
        break
    except Exception:
        continue

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    apply(f)
    SCN.render.filepath = os.path.abspath(os.path.join(A.out, "f_%05d" % f))
    bpy.ops.render.render(write_still=True)
    print("quadro", f, flush=True)
