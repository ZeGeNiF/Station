# Station — враг «Резак» (Cutter): тяжёлый редкий гуманоид-крокодил ~2.7 м, костяные клинки из предплечий.
# Запуск: blender -b --python build_cutter.py [-- norender] [-- noexport]
# Плоть — метаболы -> voxel-ремеш -> шум -> децимация -> автовеса (heat). Нижняя челюсть — отдельная плоть на кости Jaw.
# Остеодермы (треугольные костяные пластины), клинки, зубы, когти, глаза — отдельные детали с жёсткими/переносимыми весами.
# Модель стоит в естественной стойке (это и есть рест-поза Generic-рига), смотрит в -Y Blender (= +Z Unity),
# левая сторона существа = +X Blender. Скелет: Root (в нуле, не анимируется) -> Body -> ...
# Анимации — cutter_anims.py. Примитивы — col_lib.py (общие со Сборщиком и Клещом).
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "Enemies", "Cutter")
RENDER_DIR = os.path.join(HERE, "renders_cutter")
os.makedirs(RENDER_DIR, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
TARGET_H = 2.70       # итоговая высота (макушка с пластинами); модель строится примерно в метрах и в конце масштабируется

bpy.ops.wm.read_factory_settings(use_empty=True)
exec(open(os.path.join(HERE, "col_lib.py"), encoding="utf-8").read())
from mathutils import noise

MAT_NAMES = ["CUT_Skin", "CUT_Plate", "CUT_Blade", "CUT_Dark", "CUT_Raw", "CUT_Belly"]
MI = {"Skin": 0, "Plate": 1, "Blade": 2, "Dark": 3, "Raw": 4, "Belly": 5}
MATS = [
    make_mat("CUT_Skin", (0.062, 0.066, 0.052), 0.0, 0.62),    # тёмная оливково-серая шкура
    make_mat("CUT_Plate", (0.052, 0.045, 0.035), 0.0, 0.45),   # почти чёрно-бурые остеодермы
    make_mat("CUT_Blade", (0.21, 0.19, 0.145), 0.0, 0.38),      # грязная пожелтевшая кость (клинки, зубы)
    make_mat("CUT_Dark", (0.011, 0.010, 0.009), 0.0, 0.18),    # когти, глаза, ноздри
    make_mat("CUT_Raw", (0.10, 0.026, 0.022), 0.0, 0.35),      # пасть, дёсны
    make_mat("CUT_Belly", (0.105, 0.10, 0.08), 0.0, 0.6),       # бледное брюхо, горло, низ хвоста
]
sc = bpy.context.scene
V = Vector


def rq(axis, deg):
    return Quaternion(V(axis), math.radians(deg))


# ================================================================ скелет (стойка)
SH = {}
for S, sx in (("L", 1), ("R", -1)):
    SH[S] = dict(Sh=V((sx * 0.36, -0.02, 2.12)), E=V((sx * 0.52, 0.03, 1.68)), W=V((sx * 0.56, -0.19, 1.32)),
                 Hp=V((sx * 0.17, 0.04, 1.30)), K=V((sx * 0.21, -0.10, 0.74)), A=V((sx * 0.22, 0.06, 0.14)),
                 B=V((sx * 0.23, -0.15, 0.045)), T=V((sx * 0.24, -0.33, 0.025)))
    g = SH[S]
    d = (g["W"] - g["E"]).normalized()
    pv = g["E"] - (g["Sh"] + g["W"]) / 2
    pv = (pv - d * pv.dot(d)).normalized()          # куда смотрит локоть (плоскость сгиба)
    out = d.cross(pv).normalized()
    if out.x * sx < 0:
        out = -out
    g["d"], g["pv"], g["out"] = d, pv, out
    g["Br"] = g["E"].lerp(g["W"], 0.22) + out * 0.07          # корень клинка (выходит из предплечья)
    g["Bt"] = g["W"] + d * 0.80 + out * 0.09                  # остриё клинка

TAIL = [V((0, 0.12, 1.20)), V((0, 0.40, 1.02)), V((0, 0.70, 0.78)), V((0, 1.00, 0.54)), V((0, 1.30, 0.33)),
        V((0, 1.60, 0.16)), V((0, 1.92, 0.045))]

BONES = [  # имя, голова, хвост, родитель, деформирует
    ("Root", (0, 0, 0), (0, 0, 0.15), None, False),
    ("Body", (0, 0.02, 1.32), (0, 0.02, 1.45), "Root", True),
    ("Pelvis", (0, 0.02, 1.32), (0, 0.10, 1.16), "Body", True),
    ("Spine", (0, 0.02, 1.32), (0, 0.0, 1.66), "Body", True),
    ("Chest", (0, 0.0, 1.66), (0, -0.05, 2.06), "Spine", True),
    ("Neck", (0, -0.06, 2.08), (0, -0.17, 2.34), "Chest", True),
    ("Head", (0, -0.17, 2.34), (0, -0.85, 2.30), "Neck", True),
    ("Jaw", (0, -0.20, 2.26), (0, -0.86, 2.22), "Head", True),
]
for k in range(6):
    BONES.append(("Tail%d" % (k + 1), tuple(TAIL[k]), tuple(TAIL[k + 1]), "Pelvis" if k == 0 else "Tail%d" % k, True))
for S, sx in (("L", 1), ("R", -1)):
    g = SH[S]
    BONES += [
        ("Clav" + S, (sx * 0.08, -0.05, 2.06), tuple(g["Sh"]), "Chest", True),
        ("UpperArm" + S, tuple(g["Sh"]), tuple(g["E"]), "Clav" + S, True),
        ("ForeArm" + S, tuple(g["E"]), tuple(g["W"]), "UpperArm" + S, True),
        ("Hand" + S, tuple(g["W"]), tuple(g["W"] + g["d"] * 0.14), "ForeArm" + S, True),
        ("Blade" + S, tuple(g["Br"]), tuple(g["Bt"]), "ForeArm" + S, True),
        ("Thigh" + S, tuple(g["Hp"]), tuple(g["K"]), "Pelvis", True),
        ("Shin" + S, tuple(g["K"]), tuple(g["A"]), "Thigh" + S, True),
        ("Foot" + S, tuple(g["A"]), tuple(g["B"]), "Shin" + S, True),
        ("Toe" + S, tuple(g["B"]), tuple(g["T"]), "Foot" + S, True),
    ]

arm_data = bpy.data.armatures.new("Cutter_Rig")
rig = bpy.data.objects.new("Armature", arm_data)
sc.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for name, h, t, par, dfm in BONES:
    b = arm_data.edit_bones.new(name)
    b.head, b.tail = V(h), V(t)
    b.roll = 0.0
    b.use_deform = dfm
    if par:
        b.parent = arm_data.edit_bones[par]
        b.use_connect = (V(h) - arm_data.edit_bones[par].tail).length < 1e-5
bpy.ops.object.mode_set(mode="OBJECT")
BH = {n: (V(h), V(t)) for n, h, t, p, d in BONES}

# ================================================================ плоть (метаболы)
K = 1 / 0.575


def new_mb(name):
    mb = bpy.data.metaballs.new(name)
    mb.resolution = 0.018
    mb.render_resolution = 0.018
    mb.threshold = 0.6
    ob = bpy.data.objects.new(name, mb)
    sc.collection.objects.link(ob)
    return mb, ob


mb, mb_ob = new_mb("FleshMB")


def m_ell(c, r, rot=None, stiff=2.0, mbd=None):
    e = (mbd or mb).elements.new(type="ELLIPSOID")
    e.co = V(c)
    m = max(r)
    e.radius = m * K
    e.size_x, e.size_y, e.size_z = r[0] / m, r[1] / m, r[2] / m
    e.stiffness = stiff
    if rot is not None:
        e.rotation = rot
    return e


def m_ball(c, r, stiff=2.0):
    return m_ell(c, (r, r, r), None, stiff)


def m_along(c, side, long, d, stiff=2.0):
    """Мышца-эллипсоид, вытянутая вдоль направления d."""
    return m_ell(c, (side, side, long), V((0, 0, 1)).rotation_difference(V(d).normalized()), stiff)


def m_cap(p1, p2, r, stiff=2.0):
    p1, p2 = V(p1), V(p2)
    d = p2 - p1
    e = mb.elements.new(type="CAPSULE")
    e.co = (p1 + p2) / 2
    e.radius = r * K
    e.size_x = d.length / 2
    e.rotation = V((1, 0, 0)).rotation_difference(d.normalized())
    e.stiffness = stiff
    return e


def m_taper(pts, radii, n=3):
    for (a, ra), (b, rb) in zip(zip(pts[:-1], radii[:-1]), zip(pts[1:], radii[1:])):
        a, b = V(a), V(b)
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            m_cap(a.lerp(b, t0), a.lerp(b, t1), ra + (rb - ra) * (t0 + t1) / 2)


# --- торс: широкая грудная клетка, трапеции, широчайшие, пресс, таз
m_ell((0, 0.0, 1.86), (0.27, 0.19, 0.27), rq((1, 0, 0), -8))          # грудная клетка
m_ell((0, -0.03, 2.03), (0.26, 0.16, 0.11))                            # плечевой пояс
for sx in (1, -1):
    m_ell((sx * 0.13, -0.14, 1.95), (0.135, 0.075, 0.115), rq((0, 1, 0), sx * 15))   # грудные
    m_ell((sx * 0.19, 0.06, 1.80), (0.10, 0.11, 0.25), rq((0, 1, 0), -sx * 10))      # широчайшие
    m_ell((sx * 0.12, 0.13, 1.25), (0.125, 0.10, 0.13))                               # ягодицы
    m_ell((sx * 0.17, -0.07, 1.62), (0.06, 0.08, 0.14), rq((0, 1, 0), sx * 12))      # косые
    for z in (1.46, 1.565, 1.67):
        m_ball((sx * 0.062, -0.185, z), 0.052)                                        # кубики пресса
m_ell((0, 0.07, 2.10), (0.23, 0.13, 0.11))                             # горб трапеций
m_ell((0, -0.08, 1.58), (0.19, 0.14, 0.20))                            # живот
m_ell((0, 0.02, 1.46), (0.20, 0.15, 0.15))                             # талия
m_ell((0, 0.04, 1.30), (0.24, 0.17, 0.15))                             # таз
m_ell((0, 0.12, 1.68), (0.17, 0.10, 0.24))                             # поясница
# --- шея и голова (верхняя часть: череп, глаза, длинная плоская морда)
m_taper([(0, 0.0, 2.02), (0, -0.10, 2.20), (0, -0.18, 2.34)], [0.16, 0.145, 0.125])
m_ell((0, -0.15, 2.19), (0.125, 0.11, 0.10))                           # горло
m_ell((0, -0.27, 2.39), (0.15, 0.16, 0.10))                            # череп
for sx in (1, -1):
    m_ell((sx * 0.11, -0.25, 2.33), (0.065, 0.10, 0.07))                # жевательные мышцы
    m_ball((sx * 0.075, -0.36, 2.46), 0.043)                            # глазные бугры
m_ell((0, -0.45, 2.37), (0.12, 0.12, 0.065))                           # морда
m_ell((0, -0.60, 2.355), (0.10, 0.12, 0.055))
m_ell((0, -0.74, 2.345), (0.085, 0.10, 0.05))
m_ell((0, -0.85, 2.34), (0.08, 0.055, 0.05))
m_ball((0, -0.85, 2.375), 0.036)                                       # ноздревой бугор
# --- руки: дельты, бицепс/трицепс, предплечье, кулак
for S, sx in (("L", 1), ("R", -1)):
    g = SH[S]
    Sh, E, W, d = g["Sh"], g["E"], g["W"], g["d"]
    m_ell(V((sx * 0.40, -0.01, 2.08)), (0.13, 0.14, 0.13))               # дельта
    m_taper([Sh, E], [0.11, 0.085])
    m_along(Sh.lerp(E, 0.45) + V((0, -0.06, 0)), 0.078, 0.15, E - Sh)   # бицепс
    m_along(Sh.lerp(E, 0.40) + V((sx * 0.01, 0.065, 0)), 0.082, 0.16, E - Sh)   # трицепс
    m_taper([E, W], [0.09, 0.065])
    m_along(E.lerp(W, 0.30) + V((sx * 0.02, 0, 0.01)), 0.088, 0.14, W - E)      # предплечье
    m_ell(W + d * 0.07, (0.075, 0.085, 0.072), V((0, 0, 1)).rotation_difference(d))   # кулак
# --- ноги: мощные бёдра, колени, икры, широкие крокодильи стопы с четырьмя пальцами
for S, sx in (("L", 1), ("R", -1)):
    g = SH[S]
    Hp, Kn, A = g["Hp"], g["K"], g["A"]
    m_taper([Hp, Kn], [0.15, 0.10])
    m_along(Hp.lerp(Kn, 0.5) + V((sx * 0.02, -0.06, 0)), 0.11, 0.26, Kn - Hp)  # квадрицепс
    m_along(Hp.lerp(Kn, 0.45) + V((0, 0.07, 0)), 0.095, 0.22, Kn - Hp)        # бицепс бедра
    m_ball(Kn, 0.095)
    m_taper([Kn, A], [0.10, 0.065])
    m_along(Kn.lerp(A, 0.3) + V((0, 0.06, 0)), 0.088, 0.18, A - Kn)           # икра
    m_ell(V((sx * 0.225, -0.04, 0.075)), (0.088, 0.16, 0.06))               # стопа
    for dx in (-0.065, -0.022, 0.022, 0.065):
        m_cap(V((sx * (0.225 + dx), -0.15, 0.05)), V((sx * (0.225 + dx * 1.5), -0.29, 0.032)), 0.03)
# --- хвост: толстый у основания, до пола
m_taper(TAIL, [0.17, 0.15, 0.12, 0.095, 0.07, 0.045, 0.018])
for k, (y, z, r) in enumerate(((0.30, 1.06, 0.13), (0.62, 0.84, 0.11), (0.95, 0.58, 0.085))):
    m_ell((0, y, z + r * 0.25), (r * 0.8, r * 1.4, r * 1.15), rq((1, 0, 0), -38))   # хвост выше, чем шире

# --- нижняя челюсть: отдельная плоть
jmb, jmb_ob = new_mb("JawMB")
for (y, z, rx, ry, rz) in ((-0.30, 2.245, 0.13, 0.12, 0.05), (-0.48, 2.25, 0.11, 0.14, 0.042),
                           (-0.65, 2.255, 0.09, 0.12, 0.038), (-0.80, 2.262, 0.075, 0.08, 0.036)):
    m_ell((0, y, z), (rx, ry, rz), mbd=jmb)
for sx in (1, -1):
    m_ell((sx * 0.10, -0.24, 2.235), (0.05, 0.09, 0.05), mbd=jmb)


def mb_to_mesh(ob, name, voxel, disp, tris):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    me.name = name
    bpy.data.objects.remove(ob)
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    rm = o.modifiers.new("remesh", "REMESH")
    rm.mode = "VOXEL"
    rm.voxel_size = voxel
    apply_modifiers(o)
    tex = bpy.data.textures.get("lumps") or bpy.data.textures.new("lumps", "CLOUDS")
    tex.noise_scale = 0.05
    tex.noise_depth = 2
    dp = o.modifiers.new("lumps", "DISPLACE")
    dp.texture = tex
    dp.texture_coords = "GLOBAL"
    dp.strength = disp
    dp.mid_level = 0.5
    apply_modifiers(o)
    smm = o.modifiers.new("smooth", "SMOOTH")
    smm.factor = 0.5
    smm.iterations = 2
    apply_modifiers(o)
    dec = o.modifiers.new("dec", "DECIMATE")
    dec.ratio = min(1.0, tris / max(1, tri_count(o)))
    dec.use_collapse_triangulate = True
    apply_modifiers(o)
    for p in o.data.polygons:
        p.use_smooth = True
    for m in MATS:
        o.data.materials.append(m)
    return o


FLESH_TRIS = int(ARGS[ARGS.index("flesh") + 1]) if "flesh" in ARGS else 12500
flesh = mb_to_mesh(mb_ob, "Cutter", 0.012, 0.014, FLESH_TRIS)
jaw = mb_to_mesh(jmb_ob, "LowerJaw", 0.008, 0.006, 1300)


def snout_hw(y):
    """Полуширина верхней морды на высоте линии рта (для зубов и раскраски пасти)."""
    pts = ((-0.33, 0.13), (-0.45, 0.115), (-0.60, 0.095), (-0.74, 0.08), (-0.88, 0.05))
    if y >= pts[0][0]:
        return pts[0][1]
    for (y0, w0), (y1, w1) in zip(pts[:-1], pts[1:]):
        if y >= y1:
            return w0 + (w1 - w0) * (y - y0) / (y1 - y0)
    return pts[-1][1]


for poly in flesh.data.polygons:
    p, n = poly.center, poly.normal
    mi = MI["Skin"]
    if p.y < -0.32 and n.z < -0.55 and p.z < 2.34:
        mi = MI["Raw"]                                            # нёбо (видно при открытой пасти)
    elif 1.22 < p.z < 2.06 and n.y < -0.5 and abs(p.x) < 0.2 + 0.006 * noise.noise(p * 30):
        mi = MI["Belly"]                                          # брюхо и грудь
    elif -0.32 < p.y < 0.05 and 1.95 < p.z < 2.3 and n.z < -0.35 and abs(p.x) < 0.11:
        mi = MI["Belly"]                                          # горло
    elif p.y > 0.25 and p.z < 1.15 and n.z < -0.55:
        mi = MI["Belly"]                                          # низ хвоста
    poly.material_index = mi
for poly in jaw.data.polygons:
    poly.material_index = MI["Raw"] if poly.normal.z > 0.6 and abs(poly.center.x) < 0.09 else \
        (MI["Belly"] if poly.normal.z < -0.3 else MI["Skin"])
print("FLESH tris", tri_count(flesh), "JAW tris", tri_count(jaw))

# автовеса (heat): только кости, которые реально покрыты плотью
NO_HEAT = {"Jaw", "BladeL", "BladeR"}
for b in arm_data.bones:
    if b.name in NO_HEAT:
        b.use_deform = False
for o in sc.objects:
    o.select_set(False)
flesh.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
for b in arm_data.bones:
    b.use_deform = b.name != "Root"
DEFORM = [n for n, h, t, p, d in BONES if d and n not in NO_HEAT]


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (a + ab * t - p).length


miss = 0
for v in flesh.data.vertices:
    if not v.groups or sum(g.weight for g in v.groups) < 1e-3:
        bn = min(DEFORM, key=lambda n: seg_dist(v.co, *BH[n]))
        g = flesh.vertex_groups.get(bn) or flesh.vertex_groups.new(name=bn)
        g.add([v.index], 1.0, "REPLACE")
        miss += 1
print("HEAT unweighted verts fixed:", miss)
# морда целиком на голове (heat иногда тянет кончик морды к шее/челюсти)
hg = flesh.vertex_groups.get("Head") or flesh.vertex_groups.new(name="Head")
for v in flesh.data.vertices:
    if v.co.y < -0.36 and v.co.z > 2.2:
        for g in list(v.groups):
            flesh.vertex_groups[g.group].remove([v.index])
        hg.add([v.index], 1.0, "REPLACE")
jg = jaw.vertex_groups.new(name="Jaw")
jg.add([v.index for v in jaw.data.vertices], 1.0, "REPLACE")

flesh_bvh = BVHTree.FromObject(flesh, bpy.context.evaluated_depsgraph_get())
jaw_bvh = BVHTree.FromObject(jaw, bpy.context.evaluated_depsgraph_get())
fl_groups = {g.index: g.name for g in flesh.vertex_groups}


def flesh_weights(p, _i=None):
    loc, nrm, fi, dist = flesh_bvh.find_nearest(V(p))
    poly = flesh.data.polygons[fi]
    acc, tot = {}, 0.0
    for vi in poly.vertices:
        v = flesh.data.vertices[vi]
        w = 1.0 / max((v.co - loc).length, 1e-4)
        tot += w
        for g in v.groups:
            nm = fl_groups[g.group]
            acc[nm] = acc.get(nm, 0) + g.weight * w
    return {k: x / tot for k, x in acc.items()}


def surf(p, d, out=0.0, bvh=None):
    """Луч к плоти из точки p - d*0.4 в направлении d. -> (точка + нормаль*out, нормаль) или (None, None)."""
    d = V(d).normalized()
    loc, nrm, fi, dist = (bvh or flesh_bvh).ray_cast(V(p) - d * 0.4, d, 1.5)
    if loc is None:
        return None, None
    return loc + nrm * out, nrm


def fixed(w):
    return lambda p, i: w


# ================================================================ остеодермы: треугольные костяные пластины
plates = Part("Plates")


def scute(p, n, fwd, L, W, Hh, sink=0.02):
    """Треугольная пирамидка-пластина: основание-треугольник на коже (острый угол к голове), вершина поднята и
    сдвинута назад (к хвосту) — пилообразный гребень."""
    n = V(n).normalized()
    f = V(fwd) - n * V(fwd).dot(n)
    f.normalize()
    s = n.cross(f).normalized()
    base = V(p) - n * sink
    a = base + f * L * 0.55
    b = base - f * L * 0.45 + s * W / 2
    c = base - f * L * 0.45 - s * W / 2
    m = base - f * L * 0.42                      # задняя кромка чуть выгнута наружу
    t = V(p) + n * Hh - f * L * 0.3
    bm = bmesh.new()
    va, vb, vm, vc, vt = [bm.verts.new(x) for x in (a, b, m - f * L * 0.08, c, t)]
    bm.faces.new((va, vc, vm, vb))
    bm.faces.new((va, vb, vt))
    bm.faces.new((vb, vm, vt))
    bm.faces.new((vm, vc, vt))
    bm.faces.new((vc, va, vt))
    bmesh.ops.triangulate(bm, faces=[f_ for f_ in bm.faces if len(f_.verts) > 3])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def put_scute(p, n, fwd, L, W, Hh):
    if p is None:
        return
    plates.add(scute(p, n, fwd, L, W, Hh), "Plate", fixed(flesh_weights(p)), 0.0)


# спина: два парных ряда крупных пластин от шеи до таза + внешние ряды поменьше
NBACK = 14
for k in range(NBACK):
    z = 2.10 - k * (2.10 - 1.30) / (NBACK - 1)
    big = 0.75 + 0.25 * math.sin(math.pi * k / (NBACK - 1))
    for sx in (1, -1):
        p, n = surf(V((sx * 0.075, 0.9, z)), (0, -1, 0))
        put_scute(p, n, (0, 0, 1), 0.12 * big, 0.095 * big, 0.11 * big)
        if 1 <= k <= 10:
            p, n = surf(V((sx * 0.17, 0.9, z - 0.03)), (-sx * 0.35, -1, 0))
            put_scute(p, n, (0, 0, 1), 0.09, 0.07, 0.055)
        if 2 <= k <= 8 and k % 2 == 0:
            p, n = surf(V((sx * 0.6, 0.4, z)), (-sx, -0.6, 0))
            put_scute(p, n, (0, 0, 1), 0.07, 0.055, 0.035)
# шея сзади
for k, t in enumerate((0.15, 0.45, 0.75)):
    c = V((0, 0.0, 2.02)).lerp(V((0, -0.18, 2.34)), t)
    for sx in (1, -1):
        p, n = surf(c + V((sx * 0.06, 0.5, 0.35)), (0, -0.8, -0.6))
        put_scute(p, n, (0, -0.5, 1), 0.10, 0.08, 0.085 - 0.01 * k)
# голова: ряды за глазами и по переносице
for y, h in ((-0.13, 0.07), (-0.20, 0.07), (-0.27, 0.06), (-0.42, 0.03), (-0.52, 0.025), (-0.62, 0.02), (-0.71, 0.016)):
    for sx in (1, -1):
        x = 0.06 if y > -0.3 else 0.045
        p, n = surf(V((sx * x, y, 2.9)), (0, 0, -1))
        put_scute(p, n, (0, -1, 0), 0.07, 0.05, h)
# хвост: двойной гребень, сливающийся в одинарный к середине
NT = 26
for k in range(NT):
    t = (k + 0.5) / NT
    u = t * (len(TAIL) - 1)
    i = min(int(u), len(TAIL) - 2)
    c = TAIL[i].lerp(TAIL[i + 1], u - i)
    fwd = (TAIL[i] - TAIL[i + 1]).normalized()
    sz = 1.0 - 0.72 * t
    xs = (0.055 * (1 - t / 0.5),) if t < 0.5 else (0.0,)
    for x in xs:
        for sx in ((1, -1) if x > 0.005 else (1,)):
            p, n = surf(c + V((sx * x, 0, 0.6)), (0, 0, -1))
            put_scute(p, n, fwd, 0.12 * sz, 0.09 * sz, 0.12 * sz)
    if t < 0.75:                                  # боковые мелкие ряды
        for sx in (1, -1):
            p, n = surf(c + V((sx * 0.6, 0, 0.1)), (-sx, 0, -0.15))
            put_scute(p, n, fwd, 0.075 * sz, 0.06 * sz, 0.035 * sz)
# плечи: по три пластины на дельтах
for S, sx in (("L", 1), ("R", -1)):
    for (y, z) in ((0.03, 2.2), (-0.06, 2.17), (0.0, 2.08)):
        p, n = surf(V((sx * 0.75, y, z + 0.3)), (-sx, 0, -0.5))
        put_scute(p, n, (0, 0, 1), 0.10, 0.08, 0.06)

# ================================================================ клинки
blades = Part("Blades")


def blade_mesh(g, sx):
    """Плоский изогнутый костяной клинок в плоскости сгиба руки (d, pv), сбоку от предплечья (out).
    Обух — к локтю (pv), лезвие — внутрь сгиба (-pv): при горизонтальном взмахе режет передней кромкой."""
    Br, Bt, d, pv, out = g["Br"], g["Bt"], g["d"], g["pv"], g["out"]
    L = (Bt - Br).length
    D = (Bt - Br).normalized()
    secs = [  # s, лезвие b, обух a, толщина t
        (0.0, 0.035, 0.03, 0.032), (0.1, 0.05, 0.034, 0.032), (0.25, 0.07, 0.036, 0.03), (0.42, 0.095, 0.034, 0.026),
        (0.58, 0.10, 0.03, 0.022), (0.72, 0.09, 0.025, 0.018), (0.84, 0.065, 0.018, 0.013), (0.93, 0.035, 0.01, 0.008),
        (1.0, 0.004, 0.003, 0.003)]
    bm = bmesh.new()
    rings = []
    for s, b, a, t in secs:
        c = Br + D * (s * L) + pv * (0.05 * math.sin(math.pi * s * 0.9)) - pv * 0.03 * s * s
        pts = [(a, 0), (a * 0.4, t), (-b * 0.45, t * 0.45), (-b, 0), (-b * 0.45, -t * 0.45), (a * 0.4, -t)]
        rings.append([bm.verts.new(c + pv * u + out * v) for u, v in pts])
    n = 6
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for k in range(n):
            bm.faces.new((r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


for S, sx in (("L", 1), ("R", -1)):
    g = SH[S]
    blades.add(blade_mesh(g, sx), "Blade", "Blade" + S, 0.0, sharp=True)
    D = (g["Bt"] - g["Br"]).normalized()
    # костяной нарост, из которого растёт клинок
    blades.add(sphere(g["Br"] + D * 0.05, 0.045, 8, 6, (1, 1, 1)), "Blade", "Blade" + S, 0.0, sharp=False)
    bm = sphere(V((0, 0, 0)), 1.0, 8, 6)
    M = Matrix.Translation(g["Br"] + D * 0.12 - g["out"] * 0.015) @ \
        V((0, 0, 1)).rotation_difference(D).to_matrix().to_4x4() @ Matrix.Diagonal((0.05, 0.05, 0.13, 1))
    blades.add(xf(bm, M), "Blade", "Blade" + S, 0.0, sharp=False)
    # шипы по обуху у основания
    for k, s in enumerate((0.08, 0.2, 0.32)):
        p = g["Br"] + D * (s * (g["Bt"] - g["Br"]).length) + g["pv"] * 0.03
        blades.add(cyl_between(p, p + g["pv"] * (0.06 - 0.012 * k) + D * 0.04, 0.014, 5, 0.002),
                   "Blade", "Blade" + S, 0.0)
    # костяной шип на локте
    E = g["E"]
    blades.add(cyl_between(E + g["pv"] * 0.05, E + g["pv"] * 0.14 + V((0, 0.03, -0.02)), 0.028, 6, 0.003),
               "Blade", "ForeArm" + S, 0.0)

# ================================================================ детали: зубы, глаза, ноздри, когти
det = Part("Details")
# зубы верхней челюсти — вниз, нижней — вверх, вперемешку, видны снаружи (крокодилий «оскал»)
for k in range(13):
    y = -0.34 - k * 0.042
    ln = 0.05 + (0.025 if k in (1, 6) else 0.0) - 0.0015 * k
    for sx in (1, -1):
        p, n = surf(V((sx * 0.5, y, 2.305)), (-sx, 0, 0))
        if p is None:
            continue
        p = p + V((sx * 0.004, 0, 0.006))
        det.add(cyl_between(p, p + V((sx * 0.006, 0, -ln)), 0.011 - 0.0003 * k, 5, 0.0015), "Blade", "Head", 0.0)
        y2 = y - 0.021
        p, n = surf(V((sx * 0.5, y2, 2.275)), (-sx, 0, 0), bvh=jaw_bvh)
        if p is None or y2 < -0.85:
            continue
        p = p + V((sx * 0.003, 0, -0.004))
        det.add(cyl_between(p, p + V((sx * 0.005, 0, ln * 0.9)), 0.0105 - 0.0003 * k, 5, 0.0015), "Blade", "Jaw", 0.0)
# глаза на буграх, ноздри на кончике морды
for sx in (1, -1):
    p, n = surf(V((sx * 0.075, -0.36, 2.46)) + V((sx * 0.4, -0.25, 0.15)), (-sx * 0.4, 0.25, -0.15), -0.012)
    if p is not None:
        det.add(sphere(p, 0.024, 8, 6, (1, 1.2, 0.8)), "Dark", "Head", 0.0, sharp=False)
    p, n = surf(V((sx * 0.025, -0.86, 2.6)), (0, 0, -1), -0.006)
    if p is not None:
        det.add(sphere(p, 0.013, 6, 4, (1, 1.4, 0.6)), "Dark", "Head", 0.0, sharp=False)
# когти на пальцах ног и на кулаках
for S, sx in (("L", 1), ("R", -1)):
    for dx in (-0.065, -0.022, 0.022, 0.065):
        tip = V((sx * (0.225 + dx * 1.5), -0.29, 0.032))
        pts = [tip + V((0, 0.03, 0.005)), tip + V((sx * dx * 0.2, -0.05, -0.002)), tip + V((sx * dx * 0.3, -0.09, -0.025))]
        det.add(tube(pts, 0.017, 5, 5, 0.002)[0], "Dark", "Toe" + S, 0.0, sharp=False)
    # шпора на пятке
    A = SH[S]["A"]
    det.add(cyl_between(A + V((0, 0.06, -0.06)), A + V((0, 0.15, -0.1)), 0.02, 5, 0.002), "Dark", "Foot" + S, 0.0)
    g = SH[S]
    W, d, pv, out = g["W"], g["d"], g["pv"], g["out"]
    for k in (-1, 0, 1):
        b0 = W + d * 0.12 + out * (k * 0.035) - pv * 0.03
        pts = [b0, b0 + d * 0.04 - pv * 0.03, b0 + d * 0.035 - pv * 0.07]
        det.add(tube(pts, 0.012, 5, 5, 0.002)[0], "Dark", "Hand" + S, 0.0, sharp=False)

# ================================================================ сборка
parts = [p.build(MATS) for p in (plates, blades, det)]
print("PART TRIS", [(o.name, tri_count(o)) for o in parts + [jaw]])
for o in sc.objects:
    o.select_set(False)
for o in parts + [jaw]:
    o.select_set(True)
flesh.select_set(True)
bpy.context.view_layer.objects.active = flesh
bpy.ops.object.join()
body = flesh
body.name = "Cutter"
bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
bpy.ops.object.mode_set(mode="OBJECT")
for g in list(body.vertex_groups):              # Root не деформирует
    if g.name == "Root":
        body.vertex_groups.remove(g)
box_uv(body, 2.0)
body.parent = rig
if not any(m.type == "ARMATURE" for m in body.modifiers):
    mm = body.modifiers.new("Armature", "ARMATURE")
    mm.object = rig

# итоговый масштаб: макушка (с пластинами) = TARGET_H
SCALE = TARGET_H / max(v.co.z for v in body.data.vertices)
rig.scale = (SCALE, SCALE, SCALE)
for o in sc.objects:
    o.select_set(o in (rig, body))
bpy.context.view_layer.objects.active = rig
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
body.matrix_parent_inverse = Matrix.Identity(4)

zs = [v.co.z for v in body.data.vertices]
xs = [v.co.x for v in body.data.vertices]
ys = [v.co.y for v in body.data.vertices]
TRIS = tri_count(body)
print("SCALE", round(SCALE, 4))
print("TRIS", TRIS, "Z", round(min(zs), 3), round(max(zs), 3), "X", round(min(xs), 3), round(max(xs), 3),
      "Y", round(min(ys), 3), round(max(ys), 3))
print("MATS", [m.name for m in body.data.materials])
print("BONES", len(arm_data.bones))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Cutter.blend"))

if "noexport" not in ARGS:
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, "Cutter.fbx")
    for o in sc.objects:
        o.select_set(o in (rig, body))
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(
        filepath=out, use_selection=True, object_types={"ARMATURE", "MESH"},
        apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z", axis_up="Y", use_space_transform=True, bake_space_transform=False,
        mesh_smooth_type="OFF", use_mesh_modifiers=False, add_leaf_bones=False,
        primary_bone_axis="Y", secondary_bone_axis="X", use_armature_deform_only=False,
        armature_nodetype="NULL", bake_anim=False, path_mode="AUTO")
    print("EXPORTED", out)

if "norender" not in ARGS:
    exec(open(os.path.join(HERE, "render_cutter.py"), encoding="utf-8").read())
