# Station — враг «Клещ» (Tick): мелкий быстрый четвероногий гибрид мангуста, насекомого и обнажённой нервной ткани.
# Запуск: blender -b --python build_tick.py [-- norender] [-- noexport]
# Плоть — метаболы -> voxel-ремеш -> шум -> децимация -> автовеса (heat).
# Хитин ног, пластины спины, жвалы, когти, нервы, глаза — отдельные детали с жёсткими/переносимыми весами.
# Модель стоит в естественной стойке (это и есть рест-поза Generic-рига), смотрит в -Y Blender (= +Z Unity),
# левая сторона существа = +X Blender. Скелет: Root (в нуле, не анимируется) -> Body -> ...
# Анимации — tick_anims.py. Примитивы — col_lib.py (общие со Сборщиком).
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "Enemies", "Tick")
RENDER_DIR = os.path.join(HERE, "renders_tick")
os.makedirs(RENDER_DIR, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SCALE = 1.15          # модель строится в «рабочих» единицах и в конце масштабируется (высота головы ≈ 0.83 м)

bpy.ops.wm.read_factory_settings(use_empty=True)
exec(open(os.path.join(HERE, "col_lib.py"), encoding="utf-8").read())
from mathutils import noise

MAT_NAMES = ["TICK_Skin", "TICK_Plate", "TICK_Nerve", "TICK_Dark", "TICK_Raw"]
MI = {"Skin": 0, "Plate": 1, "Nerve": 2, "Dark": 3, "Raw": 4}
MATS = [
    make_mat("TICK_Skin", (0.13, 0.102, 0.098), 0.0, 0.5),    # мёртвая серо-лиловая кожа
    make_mat("TICK_Plate", (0.05, 0.045, 0.036), 0.0, 0.42),   # тёмный оливково-бурый хитин, с бликом
    make_mat("TICK_Nerve", (0.40, 0.345, 0.27), 0.0, 0.3),    # грязно-белая нервная ткань / зубы
    make_mat("TICK_Dark", (0.012, 0.011, 0.011), 0.0, 0.18),  # глаза, когти, пасть
    make_mat("TICK_Raw", (0.10, 0.025, 0.022), 0.0, 0.3),     # сырое мясо между пластинами, дёсны
]
sc = bpy.context.scene
V = Vector

# ================================================================ скелет (стойка)
BONES = [  # имя, голова, хвост, родитель, деформирует
    ("Root", (0, 0, 0), (0, 0, 0.1), None, False),
    ("Body", (0, 0.04, 0.50), (0, -0.06, 0.505), "Root", True),
    ("Pelvis", (0, 0.04, 0.50), (0, 0.24, 0.53), "Body", True),
    ("Tail1", (0, 0.25, 0.53), (0, 0.37, 0.51), "Pelvis", True),
    ("Tail2", (0, 0.37, 0.51), (0, 0.48, 0.45), "Tail1", True),
    ("Tail3", (0, 0.48, 0.45), (0, 0.58, 0.36), "Tail2", True),
    ("Spine", (0, -0.06, 0.505), (0, -0.16, 0.53), "Body", True),
    ("Chest", (0, -0.16, 0.53), (0, -0.30, 0.565), "Spine", True),
    ("Neck", (0, -0.30, 0.575), (0, -0.40, 0.64), "Chest", True),
    ("Head", (0, -0.40, 0.64), (0, -0.53, 0.625), "Neck", True),
    ("Jaw", (0, -0.44, 0.595), (0, -0.565, 0.575), "Head", True),
    ("MandL", (0.038, -0.495, 0.605), (0.03, -0.64, 0.592), "Head", True),
    ("MandR", (-0.038, -0.495, 0.605), (-0.03, -0.64, 0.592), "Head", True),
]
for S, sx in (("L", 1), ("R", -1)):
    BONES += [
        ("Scap" + S, (sx * 0.03, -0.24, 0.555), (sx * 0.11, -0.27, 0.50), "Chest", True),
        ("FUpper" + S, (sx * 0.11, -0.27, 0.50), (sx * 0.24, -0.36, 0.62), "Scap" + S, True),
        ("FLower" + S, (sx * 0.24, -0.36, 0.62), (sx * 0.22, -0.56, 0.07), "FUpper" + S, True),
        ("FHand" + S, (sx * 0.22, -0.56, 0.07), (sx * 0.22, -0.65, 0.0), "FLower" + S, True),
        ("Thigh" + S, (sx * 0.10, 0.18, 0.48), (sx * 0.15, 0.0, 0.30), "Pelvis", True),
        ("Shin" + S, (sx * 0.15, 0.0, 0.30), (sx * 0.14, 0.28, 0.16), "Thigh" + S, True),
        ("Meta" + S, (sx * 0.14, 0.28, 0.16), (sx * 0.14, 0.23, 0.03), "Shin" + S, True),
        ("Toe" + S, (sx * 0.14, 0.23, 0.03), (sx * 0.14, 0.13, 0.0), "Meta" + S, True),
    ]

arm_data = bpy.data.armatures.new("Tick_Rig")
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
mb = bpy.data.metaballs.new("FleshMB")
mb.resolution = 0.008
mb.render_resolution = 0.008
mb.threshold = 0.6
mb_ob = bpy.data.objects.new("FleshMB", mb)
sc.collection.objects.link(mb_ob)


def m_ell(c, r, rot=None, stiff=2.0):
    e = mb.elements.new(type="ELLIPSOID")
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


def rq(axis, deg):
    return Quaternion(V(axis), math.radians(deg))


# --- корпус: узкая грудная клетка, осиная талия, мощный таз
m_ell((0, -0.215, 0.535), (0.095, 0.125, 0.085), rq((1, 0, 0), -8))   # грудь
m_ell((0, -0.26, 0.50), (0.07, 0.08, 0.07))                            # грудина вниз
m_ell((0, -0.04, 0.505), (0.07, 0.12, 0.062))                          # талия
m_ell((0, 0.15, 0.51), (0.092, 0.115, 0.085), rq((1, 0, 0), 6))       # таз
for k in range(5):                                                      # рёбра под кожей
    y = -0.30 + k * 0.045
    for sx in (1, -1):
        m_cap((sx * 0.06, y, 0.57), (sx * 0.088, y + 0.012, 0.47), 0.013)
# --- шея и голова (вытянутая мангустовая, без носа: спереди — пасть с жвалами)
m_taper([(0, -0.27, 0.56), (0, -0.34, 0.60), (0, -0.40, 0.635)], [0.058, 0.05, 0.048])
m_ell((0, -0.44, 0.645), (0.056, 0.075, 0.05), rq((1, 0, 0), -6))    # череп
m_ell((0, -0.50, 0.62), (0.042, 0.05, 0.036))                          # морда
for sx in (1, -1):
    m_ell((sx * 0.035, -0.43, 0.615), (0.03, 0.05, 0.03))               # скулы (мышцы жвал)
    m_ell((sx * 0.048, -0.395, 0.685), (0.022, 0.012, 0.02), rq((0, 1, 0), sx * 25))  # круглые уши
# --- хвост
m_taper([(0, 0.22, 0.53), (0, 0.37, 0.51), (0, 0.48, 0.45), (0, 0.585, 0.355)], [0.045, 0.032, 0.022, 0.01])
# --- передние конечности: мясо только у плеча (дальше хитин)
for sx in (1, -1):
    m_taper([(sx * 0.04, -0.245, 0.545), (sx * 0.11, -0.27, 0.50), (sx * 0.23, -0.355, 0.605)], [0.05, 0.042, 0.03])
    m_ell((sx * 0.16, -0.305, 0.55), (0.04, 0.06, 0.04), rq((0, 0, 1), sx * 40) @ rq((0, 1, 0), -sx * 35))   # бицепс
# --- задние: мощные прыгательные бёдра и голени
for sx in (1, -1):
    m_taper([(sx * 0.09, 0.18, 0.49), (sx * 0.125, 0.09, 0.39), (sx * 0.15, 0.0, 0.30)], [0.06, 0.055, 0.04])
    m_ell((sx * 0.12, 0.10, 0.42), (0.055, 0.105, 0.085), rq((1, 0, 0), 45))       # бедро
    m_taper([(sx * 0.15, 0.0, 0.30), (sx * 0.145, 0.14, 0.23), (sx * 0.14, 0.27, 0.165)], [0.038, 0.033, 0.022])
    m_ell((sx * 0.15, 0.10, 0.27), (0.035, 0.08, 0.04), rq((1, 0, 0), -28))        # икра

bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
flesh_me = bpy.data.meshes.new_from_object(mb_ob.evaluated_get(dg))
flesh_me.name = "Tick"
bpy.data.objects.remove(mb_ob)
flesh = bpy.data.objects.new("Tick", flesh_me)
sc.collection.objects.link(flesh)

rm = flesh.modifiers.new("remesh", "REMESH")
rm.mode = "VOXEL"
rm.voxel_size = 0.006
apply_modifiers(flesh)
tex = bpy.data.textures.new("lumps", "CLOUDS")
tex.noise_scale = 0.03
tex.noise_depth = 2
dp = flesh.modifiers.new("lumps", "DISPLACE")
dp.texture = tex
dp.texture_coords = "GLOBAL"
dp.strength = 0.008
dp.mid_level = 0.5
apply_modifiers(flesh)
sm = flesh.modifiers.new("smooth", "SMOOTH")
sm.factor = 0.5
sm.iterations = 2
apply_modifiers(flesh)
FLESH_TRIS = int(ARGS[ARGS.index("flesh") + 1]) if "flesh" in ARGS else 5500
dec = flesh.modifiers.new("dec", "DECIMATE")
dec.ratio = FLESH_TRIS / max(1, tri_count(flesh))
dec.use_collapse_triangulate = True
apply_modifiers(flesh)
for p in flesh.data.polygons:
    p.use_smooth = True
for m in MATS:
    flesh.data.materials.append(m)


def is_raw(p):
    """Сырое мясо: полоса вдоль хребта (видна между пластинами) и вокруг пасти."""
    j = 0.006 * noise.noise(p * 50.0)
    if -0.36 < p.y < 0.24 and abs(p.x) < 0.03 + j and p.z > 0.55:
        return True
    if p.y < -9:
        return True
    return False


for poly in flesh.data.polygons:
    if is_raw(poly.center):
        poly.material_index = MI["Raw"]
print("FLESH tris", tri_count(flesh))

# автовеса (heat): только кости, которые реально покрыты плотью
NO_HEAT = {"Jaw", "MandL", "MandR", "FLowerL", "FLowerR", "FHandL", "FHandR", "MetaL", "MetaR", "ToeL", "ToeR"}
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
# невзвешенные вершины -> ближайшая кость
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

flesh_bvh = BVHTree.FromObject(flesh, bpy.context.evaluated_depsgraph_get())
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


def surf(p, d, out=0.0):
    """Луч к плоти из точки p - d*0.4 в направлении d. -> (точка + нормаль*out, нормаль) или (None, None)."""
    d = V(d).normalized()
    loc, nrm, fi, dist = flesh_bvh.ray_cast(V(p) - d * 0.4, d, 1.0)
    if loc is None:
        return None, None
    return loc + nrm * out, nrm


def blend_w(stops):
    """Вес по параметру s трубки: [(s, кость), ...] — линейно между соседними."""
    def f(s):
        for (s0, b0), (s1, b1) in zip(stops[:-1], stops[1:]):
            if s <= s1:
                t = 0 if s1 == s0 else min(max((s - s0) / (s1 - s0), 0), 1)
                return {b0: 1 - t, b1: t} if b0 != b1 else {b0: 1.0}
        return {stops[-1][1]: 1.0}
    return f


def fixed(w):
    return lambda p, i: w


# ================================================================ хитиновые пластины
plates = Part("Plates")


def shell(center_fn, y0, y1, a0, a1, off0, off1, th, nx=5, ny=3, axis="y", lift=0.0):
    """Изогнутая пластина-полоса на плоти. Точки берутся лучами к оси center_fn(t) под углом a (рад, от +Z к +X).
    axis='y': полоса вдоль Y от y0 до y1. Задний край приподнят (off1) — чешуйчатое перекрытие.
    Возвращает bmesh или None."""
    top, bot = [], []
    for j in range(ny):
        t = j / (ny - 1)
        y = y0 + (y1 - y0) * t
        rt, rb = [], []
        for i in range(nx):
            a = a0 + (a1 - a0) * i / (nx - 1)
            c = center_fn(y)
            d = V((math.sin(a), 0, math.cos(a)))
            p, n = surf(c + d * 0.4, -d)
            if p is None:
                return None
            o = off0 + (off1 - off0) * t + lift * (1 - abs(2 * i / (nx - 1) - 1))
            rb.append(p + n * o)
            rt.append(p + n * (o + th))
        top.append(rt)
        bot.append(rb)
    bm = bmesh.new()
    T = [[bm.verts.new(p) for p in r] for r in top]
    B = [[bm.verts.new(p) for p in r] for r in bot]
    for j in range(ny - 1):
        for i in range(nx - 1):
            bm.faces.new((T[j][i], T[j][i + 1], T[j + 1][i + 1], T[j + 1][i]))
            bm.faces.new((B[j][i], B[j + 1][i], B[j + 1][i + 1], B[j][i + 1]))
    ring = [(0, i) for i in range(nx)] + [(j, nx - 1) for j in range(1, ny)] + \
           [(ny - 1, i) for i in range(nx - 2, -1, -1)] + [(j, 0) for j in range(ny - 2, 0, -1)]
    for (j0, i0), (j1, i1) in zip(ring, ring[1:] + ring[:1]):
        bm.faces.new((T[j0][i0], B[j0][i0], B[j1][i1], T[j1][i1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def spine_axis(y):
    return V((0, y, 0.505 + 0.035 * max(0.0, min(1.0, (-y - 0.04) / 0.26)) - 0.01 * max(0.0, y - 0.1) / 0.14))


# спинные полосы (две половины с щелью по хребту, где видна нервная «верёвка»)
BANDS = [(-0.36, -0.27), (-0.295, -0.205), (-0.23, -0.14), (-0.165, -0.075), (-0.10, -0.01),
         (-0.035, 0.055), (0.03, 0.12), (0.095, 0.185), (0.16, 0.245)]
for k, (y0, y1) in enumerate(BANDS):
    wide = 1.25 if -0.3 < y0 < -0.1 or y0 > 0.05 else 1.05
    for sx in (1, -1):
        bm = shell(spine_axis, y0, y1, sx * 0.17, sx * wide, 0.004, 0.016, 0.011, 5, 3, lift=0.006)
        if bm:
            ctr = spine_axis((y0 + y1) / 2) + V((sx * 0.05, 0, 0.07))
            plates.add(bm, "Plate", fixed(flesh_weights(ctr)), 0.0)
# головной щиток и наплечники
head_axis = lambda y: V((0, y, 0.635 - 0.2 * (y + 0.44)))
bm = shell(head_axis, -0.49, -0.395, -0.8, 0.8, 0.003, 0.012, 0.01, 5, 4, lift=0.008)
plates.add(bm, "Plate", "Head", 0.0)
bm = shell(lambda y: V((0, y, 0.59 - 0.45 * (y + 0.38))), -0.385, -0.31, -1.1, 1.1, 0.002, 0.012, 0.009, 7, 3, lift=0.005)
plates.add(bm, "Plate", fixed({"Neck": 0.7, "Head": 0.3}), 0.0)
for sx in (1, -1):
    sh_axis = lambda y, sx=sx: V((sx * 0.09, y, 0.50))
    bm = shell(sh_axis, -0.32, -0.23, sx * 0.3, sx * 1.6, 0.004, 0.012, 0.01, 5, 3, lift=0.006)
    if bm:
        plates.add(bm, "Plate", fixed(flesh_weights(V((sx * 0.13, -0.275, 0.55)))), 0.0)
    # щиток на бедре (прыгательная мышца)
    hb_axis = lambda y, sx=sx: V((sx * 0.10, y, 0.40 + 0.6 * (y - 0.06)))
    bm = shell(hb_axis, 0.0, 0.17, sx * 0.5, sx * 1.55, 0.004, 0.014, 0.011, 5, 3, lift=0.006)
    if bm:
        plates.add(bm, "Plate", fixed(flesh_weights(V((sx * 0.17, 0.10, 0.45)))), 0.0)
# кольца на хвосте
for k, (s0, s1) in enumerate(((0.27, 0.33), (0.37, 0.43), (0.46, 0.51))):
    tax = lambda y: V((0, y, 0.53 - max(0.0, y - 0.3) * 0.55 - max(0.0, y - 0.45) * 0.6))
    bm = shell(tax, s0, s1, -1.3, 1.3, 0.002, 0.008, 0.007, 6, 2, lift=0.004)
    if bm:
        plates.add(bm, "Plate", fixed(flesh_weights(tax((s0 + s1) / 2) + V((0, 0, 0.03)))), 0.002)

# ================================================================ хитин конечностей, когти
legs = Part("Legs")


def seg_loft(p1, p2, secs, up=(0, 0, 1)):
    """Лофт вдоль p1->p2. secs: [(t 0..1, ширина, глубина, фаска)] в рамке (X поперёк, Y = up-проекция)."""
    p1, p2 = V(p1), V(p2)
    d = p2 - p1
    L = d.length
    z = d.normalized()
    yv = V(up) - z * V(up).dot(z)
    if yv.length < 1e-4:
        yv = z.orthogonal()
    yv.normalize()
    xv = yv.cross(z)
    M = Matrix((xv, yv, z)).transposed().to_4x4()
    M.translation = p1
    bm = loft([R(t * L, w, dd, c) for t, w, dd, c in secs])
    return xf(bm, M)


for S, sx in (("L", 1), ("R", -1)):
    Sh, E = BH["FUpper" + S]
    W, Tp = BH["FHand" + S]
    # плечевой хитиновый «рукав» поверх мяса
    legs.add(seg_loft(Sh + (E - Sh) * 0.25, E + (E - Sh) * 0.04,
                      [(0, 0.05, 0.06, 0.016), (0.6, 0.052, 0.058, 0.016), (1, 0.04, 0.045, 0.012)],
                      up=(0, 1, 0.6)), "Plate", "FUpper" + S, 0.003)
    # длинное хитиновое предплечье (богомол): шарнир-шишка у локтя, сужение к запястью
    legs.add(sphere(E, 0.03, 10, 6, (1, 1, 1)), "Plate", "FLower" + S, 0.0, sharp=False)
    legs.add(seg_loft(E, W, [(0, 0.04, 0.05, 0.012), (0.07, 0.05, 0.062, 0.014), (0.3, 0.036, 0.046, 0.011),
                             (0.4, 0.031, 0.038, 0.009), (0.43, 0.04, 0.046, 0.011), (0.47, 0.03, 0.035, 0.009),
                             (0.75, 0.026, 0.03, 0.008), (1.0, 0.02, 0.022, 0.006)], up=(0, 1, 0.3)),
             "Plate", "FLower" + S, 0.0)
    d = (W - E).normalized()
    back = V((0, 1, 0.3))
    back = (back - d * back.dot(d)).normalized()
    for k, t in enumerate((0.2, 0.42, 0.62, 0.8)):          # шипы по задней кромке
        p = E.lerp(W, t)
        r = (0.045 - 0.008 * k) / 2 + 0.002
        legs.add(cyl_between(p + back * r * 0.6, p + back * (r + 0.05 - 0.007 * k) + d * 0.025, 0.009, 5, 0.0015),
                 "Dark", "FLower" + S, 0.0)
    for k, t in enumerate((0.3, 0.55)):                       # внутренние зубцы (хватать голень)
        p = E.lerp(W, t)
        inn = V((-sx, 0, 0))
        inn = (inn - d * inn.dot(d)).normalized()
        legs.add(cyl_between(p + inn * 0.014, p + inn * 0.04 - d * 0.012, 0.007, 5, 0.001), "Dark", "FLower" + S, 0.0)
    # кисть: шишка и три крючковатых когтя к земле
    legs.add(sphere(W, 0.02, 8, 5), "Plate", "FHand" + S, 0.0, sharp=False)
    for k in (-1, 0, 1):
        pts = [W + V((0, 0, 0.005)), W + V((k * 0.022 * sx, -0.045, -0.012)), W + V((k * 0.035 * sx, -0.085, -0.045)),
               W + V((k * 0.04 * sx, -0.095, -0.069))]
        bm, sv = tube(pts, 0.011, 5, 6, 0.0015)
        legs.add(bm, "Dark", "FHand" + S, 0.0, sharp=False)
    legs.add(tube([W, W + V((sx * 0.02, 0.02, -0.02)), W + V((sx * 0.03, 0.035, -0.06))], 0.008, 5, 6, 0.0015)[0],
             "Dark", "FHand" + S, 0.0, sharp=False)    # задний коготь-шпора
    # задняя нога: хитиновая пластина на передней стороне голени, плюсна, три пальца-когтя, шпора на пятке
    K_, Hk = BH["Shin" + S]
    Hk, Bl = BH["Meta" + S]
    Bl, Tt = BH["Toe" + S]
    legs.add(seg_loft(K_ + (Hk - K_) * 0.25, Hk + (Hk - K_) * 0.02,
                      [(0, 0.034, 0.02, 0.006), (0.5, 0.036, 0.02, 0.006), (1, 0.026, 0.016, 0.005)],
                      up=(0, -0.4, -1)), "Plate",
             lambda p, i, K_=K_, Hk=Hk, S=S: {"Shin" + S: 1.0}, 0.002)
    legs.add(sphere(Hk, 0.026, 8, 6), "Plate", "Meta" + S, 0.0, sharp=False)
    legs.add(seg_loft(Hk, Bl, [(0, 0.04, 0.04, 0.01), (0.5, 0.034, 0.032, 0.009), (1, 0.028, 0.03, 0.008)],
                      up=(0, 1, 0)), "Plate", "Meta" + S, 0.003)
    legs.add(cyl_between(Hk + V((0, 0.012, 0.01)), Hk + V((0, 0.07, 0.04)), 0.011, 5, 0.0015), "Dark", "Meta" + S)
    for k in (-1, 0, 1):
        pts = [Bl, Bl + V((k * 0.025, -0.045, -0.01)), Bl + V((k * 0.035, -0.09, -0.022)), Bl + V((k * 0.037, -0.11, -0.03))]
        legs.add(tube(pts, 0.012, 5, 6, 0.002)[0], "Dark", "Toe" + S, 0.0, sharp=False)

# ================================================================ голова: жвалы, челюсть, глаза, пасть
head = Part("HeadParts")
# пасть: тёмная глотка и сырые дёсны (видны, когда жвалы разведены)
head.add(sphere(V((0, -0.528, 0.598)), 0.03, 10, 6, (1.1, 0.75, 0.85)), "Dark", "Head", 0.0, sharp=False)
for sx in (1, -1):
    head.add(sphere(V((sx * 0.026, -0.522, 0.6)), 0.018, 8, 5, (0.8, 1.0, 1.3)), "Raw", "Head", 0.0, sharp=False)
for S, sx in (("L", 1), ("R", -1)):
    b0, b1 = BH["Mand" + S]
    # главная жвала: толстое основание, дуга наружу, крюк внутрь; раскрывается вбок вокруг кости Mand
    pts = [b0 + V((sx * 0.004, 0.012, 0)), V((sx * 0.07, -0.545, 0.607)), V((sx * 0.078, -0.61, 0.601)),
           V((sx * 0.05, -0.67, 0.594)), V((sx * 0.012, -0.695, 0.588)), V((-sx * 0.012, -0.692, 0.584))]
    bm, sv = tube(pts, 0.023, 7, 16, 0.002)
    bmesh.ops.scale(bm, vec=(1, 1, 0.65), verts=bm.verts, space=Matrix.Translation(-V((0, 0, 0.6))))
    head.add(bm, "Plate", "Mand" + S, 0.0, sharp=False)
    for k, t in enumerate((0.3, 0.45, 0.6, 0.74, 0.86)):     # зубцы по внутренней кромке
        u = t * (len(pts) - 1)
        i = min(int(u), len(pts) - 2)
        p = V(pts[i]).lerp(V(pts[i + 1]), u - i)
        inn = (V((0, -0.64, 0.6)) - p)
        inn.z = 0
        inn.normalize()
        head.add(cyl_between(p + inn * 0.008, p + inn * (0.03 - 0.003 * k), 0.006, 4, 0.0008), "Nerve", "Mand" + S)
    # вторая, нижняя пара (максиллы) — короче, тоже на кости жвалы
    pts2 = [b0 + V((-sx * 0.01, -0.01, -0.03)), V((sx * 0.048, -0.56, 0.57)), V((sx * 0.032, -0.615, 0.565)),
            V((-sx * 0.004, -0.632, 0.57))]
    head.add(tube(pts2, 0.012, 6, 10, 0.0015)[0], "Plate", "Mand" + S, 0.0, sharp=False)
    # глаза: гроздь мелких чёрных бусин высоко на голове
    for (x, y, z, r) in ((0.03, -0.495, 0.652, 0.0075), (0.044, -0.478, 0.66, 0.0065), (0.022, -0.475, 0.675, 0.006),
                         (0.038, -0.458, 0.677, 0.0055)):
        dd = V((sx * 0.45, -0.35, 0.4)).normalized()
        p, n = surf(V((sx * x, y, z)) + dd * 0.4, -dd, -0.0015)
        if p is not None:
            head.add(sphere(p, r, 6, 4), "Dark", "Head", 0.0, sharp=False)
# внутренняя нижняя челюсть: сырая, с рядом игловидных зубов, открывается вниз
J0, J1 = BH["Jaw"]
head.add(seg_loft(J0 + V((0, -0.03, 0.002)), J1 + V((0, 0.02, 0.01)),
                  [(0, 0.05, 0.026, 0.009), (0.6, 0.042, 0.022, 0.008), (1, 0.024, 0.016, 0.005)],
                  up=(0, 0, 1)), "Raw", "Jaw", 0.002)
for k in range(4):
    t = 0.4 + 0.15 * k
    p = J0.lerp(J1 + V((0, 0.02, 0.01)), t)
    for sx in (1, -1):
        x = sx * (0.019 - 0.003 * k)
        head.add(cyl_between(p + V((x, 0, 0.008)), p + V((x * 1.1, -0.006, 0.03)), 0.0045, 4, 0.0007), "Nerve", "Jaw")
# пальпы: две короткие «щупальцы» под пастью
for sx in (1, -1):
    pts = [V((sx * 0.03, -0.50, 0.585)), V((sx * 0.042, -0.53, 0.56)), V((sx * 0.036, -0.558, 0.542))]
    head.add(tube(pts, 0.007, 5, 6, 0.003)[0], "Skin", "Jaw", 0.0, sharp=False)

# ================================================================ нервы: обнажённый «спинной мозг» и корешки
nerves = Part("Nerves")
cord = []
for y in [-0.42 + 0.04 * k for k in range(17)]:
    p, n = surf(V((0, y, 1.0)), (0, 0, -1), -0.002)
    if p is not None:
        cord.append(p)
bm, sv = tube(cord, 0.013, 6, 28)
nerves.add(bm, "Nerve", flesh_weights, 0.0, sharp=False)
for k, y in enumerate([-0.25, -0.18, -0.115, -0.05, 0.015, 0.08, 0.145]):   # корешки из щелей между пластинами
    for sx in (1, -1):
        p0, _ = surf(V((0, y, 1.0)), (0, 0, -1), -0.002)
        pts = [p0]
        for a in (0.45, 0.95, 1.4):
            c = spine_axis(y + 0.008 * a * sx)
            dd = V((sx * math.sin(a), 0, math.cos(a)))
            p, n = surf(c + dd * 0.4, -dd, 0.012 if a < 1.3 else -0.004)
            if p is not None:
                pts.append(p + V((0, 0.012 * a, 0)))
        if len(pts) > 2:
            nerves.add(tube(pts, 0.0065, 4, 6, 0.004)[0], "Nerve", flesh_weights, 0.0, sharp=False)
# ганглии
for c, r in ((V((0, -0.30, 0.625)), 0.022), (V((0, 0.21, 0.595)), 0.02)):
    p, n = surf(c + V((0, 0, 0.3)), (0, 0, -1), -0.006)
    nerves.add(sphere(p, r, 9, 6, (1.1, 1.3, 0.8)), "Nerve", flesh_weights(p), 0.0, sharp=False)
# нерв, спиралью обвивающий переднюю конечность, и пучок по бедру к голени
for S, sx in (("L", 1), ("R", -1)):
    Sh, E = BH["FUpper" + S]
    W = BH["FHand" + S][0]
    pts, stops = [], []
    p0, _ = surf(V((sx * 0.03, -0.28, 0.6)), (sx * 0.4, 0, -1), 0.0)
    pts.append(p0)
    pts.append(Sh.lerp(E, 0.5) + V((0, 0.012, 0.04)))
    pts.append(E + V((sx * 0.025, 0.02, 0.025)))
    d = (W - E).normalized()
    side = V((sx, 0, 0))
    fwd = d.cross(side).normalized()
    for k, t in enumerate((0.15, 0.3, 0.45, 0.6, 0.72)):
        a = k * 1.9
        r = (0.032 - 0.012 * t)
        pts.append(E.lerp(W, t) + (side * math.cos(a) + fwd * math.sin(a)) * r)
    bm, sv = tube(pts, 0.0075, 5, 22, 0.005)
    wf = blend_w([(0, "Chest"), (0.12, "Scap" + S), (0.3, "FUpper" + S), (0.4, "FLower" + S), (1, "FLower" + S)])
    nerves.add(bm, "Nerve", lambda p, i, sv=sv, wf=wf: wf(sv[i]), 0.0, sharp=False)
    Hp, Kn = BH["Thigh" + S]
    Hk = BH["Shin" + S][1]
    pts = []
    for q in (V((sx * 0.05, 0.16, 0.56)), V((sx * 0.16, 0.12, 0.47)), V((sx * 0.185, 0.03, 0.34)),
              V((sx * 0.18, 0.08, 0.25)), V((sx * 0.165, 0.2, 0.2))):
        p, n = surf(q + V((sx * 0.35, 0, 0.1)), (-sx, 0, -0.28), 0.0)
        pts.append(p if p is not None else q)
    bm, sv = tube(pts, 0.009, 5, 14, 0.005)
    nerves.add(bm, "Nerve", flesh_weights, 0.0, sharp=False)

# ================================================================ сборка
parts = [p.build(MATS) for p in (plates, legs, head, nerves)]
print("PART TRIS", [(o.name, tri_count(o)) for o in parts])
for o in sc.objects:
    o.select_set(False)
for o in parts:
    o.select_set(True)
flesh.select_set(True)
bpy.context.view_layer.objects.active = flesh
bpy.ops.object.join()
body = flesh
body.name = "Tick"
bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
bpy.ops.object.mode_set(mode="OBJECT")
for g in list(body.vertex_groups):              # Root не деформирует
    if g.name == "Root":
        body.vertex_groups.remove(g)
box_uv(body, 4.0)
body.parent = rig
if not any(m.type == "ARMATURE" for m in body.modifiers):
    mm = body.modifiers.new("Armature", "ARMATURE")
    mm.object = rig

# итоговый масштаб: применяем к скелету и мешу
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
print("TRIS", TRIS, "Z", round(min(zs), 3), round(max(zs), 3), "X", round(min(xs), 3), round(max(xs), 3),
      "Y", round(min(ys), 3), round(max(ys), 3))
print("MATS", [m.name for m in body.data.materials])
print("BONES", len(arm_data.bones))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Tick.blend"))

if "noexport" not in ARGS:
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, "Tick.fbx")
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
    exec(open(os.path.join(HERE, "render_tick.py"), encoding="utf-8").read())
