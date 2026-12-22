# Station — враг «Сборщик» (Collector): гибрид человека, кабана и машины.
# Запуск: blender -b --python build_collector.py [-- norender] [-- noexport]
# Тело — метаболы -> voxel-ремеш -> шум -> децимация -> автовеса (heat).
# Механическая правая рука, пластины, шланги, клыки — отдельные детали с жёсткими/переносимыми весами.
# Модель в T-позе, смотрит в -Y Blender (= +Z Unity). Анимации — collector_anims.py.
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "Enemies", "Collector")
RENDER_DIR = os.path.join(HERE, "renders")
os.makedirs(RENDER_DIR, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

bpy.ops.wm.read_factory_settings(use_empty=True)
exec(open(os.path.join(HERE, "col_lib.py"), encoding="utf-8").read())
MATS = build_mats()
sc = bpy.context.scene

# ================================================================ скелет (T-поза)
SH_L, SH_R = Vector((0.28, 0.0, 1.50)), Vector((-0.295, 0.0, 1.50))
EL_L, EL_R = Vector((0.605, 0.012, 1.49)), Vector((-0.635, 0.012, 1.49))
WR_L, WR_R = Vector((0.875, 0.0, 1.485)), Vector((-0.995, 0.0, 1.485))
HT_L, HT_R = Vector((1.045, 0.0, 1.48)), Vector((-1.225, 0.0, 1.48))
HIP_X, KNEE_Z, ANKLE_Z = 0.145, 0.50, 0.095

BONES = [  # имя, голова, хвост, родитель
    ("Hips", (0, 0.02, 0.93), (0, 0.02, 1.04), None),
    ("Spine", (0, 0.02, 1.04), (0, 0.01, 1.18), "Hips"),
    ("Chest", (0, 0.01, 1.18), (0, 0.0, 1.33), "Spine"),
    ("UpperChest", (0, 0.0, 1.33), (0, 0.02, 1.48), "Chest"),
    ("Neck", (0, 0.02, 1.48), (0, -0.06, 1.60), "UpperChest"),
    ("Head", (0, -0.06, 1.60), (0, -0.10, 1.78), "Neck"),
    ("LeftShoulder", (0.05, 0.0, 1.47), SH_L, "UpperChest"),
    ("LeftArm", SH_L, EL_L, "LeftShoulder"),
    ("LeftForeArm", EL_L, WR_L, "LeftArm"),
    ("LeftHand", WR_L, HT_L, "LeftForeArm"),
    ("RightShoulder", (-0.05, 0.0, 1.47), SH_R, "UpperChest"),
    ("RightArm", SH_R, EL_R, "RightShoulder"),
    ("RightForeArm", EL_R, WR_R, "RightArm"),
    ("RightHand", WR_R, HT_R, "RightForeArm"),
]
for S, sx in (("Left", 1), ("Right", -1)):
    BONES += [
        (S + "UpLeg", (sx * HIP_X, 0.02, 0.91), (sx * 0.155, -0.018, KNEE_Z), "Hips"),
        (S + "Leg", (sx * 0.155, -0.018, KNEE_Z), (sx * 0.16, 0.012, ANKLE_Z), S + "UpLeg"),
        (S + "Foot", (sx * 0.16, 0.012, ANKLE_Z), (sx * 0.162, -0.115, 0.035), S + "Leg"),
        (S + "ToeBase", (sx * 0.162, -0.115, 0.035), (sx * 0.162, -0.215, 0.03), S + "Foot"),
    ]

arm_data = bpy.data.armatures.new("Collector_Rig")
rig = bpy.data.objects.new("Armature", arm_data)
sc.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for name, h, t, par in BONES:
    b = arm_data.edit_bones.new(name)
    b.head, b.tail = Vector(h), Vector(t)
    b.roll = 0.0
    if par:
        b.parent = arm_data.edit_bones[par]
        b.use_connect = (Vector(h) - arm_data.edit_bones[par].tail).length < 1e-5
bpy.ops.object.mode_set(mode="OBJECT")
BH = {n: (Vector(h), Vector(t)) for n, h, t, p in BONES}

# ================================================================ плоть (метаболы)
K = 1 / 0.575     # видимый радиус = 0.575 * radius при threshold 0.6, stiffness 2
mb = bpy.data.metaballs.new("FleshMB")
mb.resolution = 0.011
mb.render_resolution = 0.011
mb.threshold = 0.6
mb_ob = bpy.data.objects.new("FleshMB", mb)
sc.collection.objects.link(mb_ob)


def m_ell(c, r, rot=None, stiff=2.0):
    e = mb.elements.new(type="ELLIPSOID")
    e.co = Vector(c)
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
    """Капсула p1-p2 видимого радиуса r. Сужение — цепочкой капсул."""
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    e = mb.elements.new(type="CAPSULE")
    e.co = (p1 + p2) / 2
    e.radius = r * K
    e.size_x = d.length / 2
    e.rotation = Vector((1, 0, 0)).rotation_difference(d.normalized())
    e.stiffness = stiff
    return e


def m_taper(pts, radii, n=3):
    for (a, ra), (b, rb) in zip(zip(pts[:-1], radii[:-1]), zip(pts[1:], radii[1:])):
        a, b = Vector(a), Vector(b)
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            m_cap(a.lerp(b, t0), a.lerp(b, t1), ra + (rb - ra) * (t0 + t1) / 2)


def rq(axis, deg):
    return Quaternion(Vector(axis), math.radians(deg))


# --- торс: широкая грудь, высокий горб трапеций, тяжёлый живот
m_ell((0, 0.02, 0.92), (0.18, 0.14, 0.12))                # таз
m_ell((0, -0.045, 1.07), (0.20, 0.165, 0.14))             # живот
m_ell((0, -0.005, 1.31), (0.275, 0.18, 0.20))             # грудная клетка
for sx in (1, -1):
    m_ell((sx * 0.125, -0.10, 1.375), (0.135, 0.085, 0.10), rq((0, 1, 0), sx * 14))  # грудные
    m_ell((sx * 0.18, 0.05, 1.27), (0.10, 0.12, 0.18))      # широчайшие
    m_ell((sx * 0.10, 0.085, 0.905), (0.11, 0.09, 0.10))    # ягодицы
    m_cap((sx * 0.05, 0.04, 1.63), (sx * 0.26, 0.02, 1.545), 0.095)  # трапеции до затылка
    for k, z in enumerate((1.20, 1.11)):
        m_ell((sx * 0.055, -0.19 + 0.012 * k, z), (0.055, 0.03, 0.04))  # пресс
m_ell((0, 0.09, 1.47), (0.23, 0.14, 0.13))                # горб спины
m_ball((0.31, 0.0, 1.49), 0.11)                            # дельты
m_ball((-0.325, 0.0, 1.495), 0.125)

# --- шея и кабанья голова: прямой профиль от холки к рылу, рыло вниз-вперёд
m_cap((0, 0.03, 1.46), (0, -0.08, 1.62), 0.125)
m_ell((0, -0.10, 1.665), (0.105, 0.13, 0.105), rq((1, 0, 0), -20))   # череп
m_taper([(0, 0.0, 1.78), (0, -0.14, 1.735), (0, -0.27, 1.65)], [0.05, 0.045, 0.035])  # лоб-гребень
m_taper([(0, -0.15, 1.655), (0, -0.27, 1.605), (0, -0.345, 1.578)], [0.085, 0.066, 0.055])  # рыло
m_taper([(0, -0.10, 1.555), (0, -0.22, 1.548), (0, -0.30, 1.55)], [0.06, 0.05, 0.04])  # нижняя челюсть
for sx in (1, -1):
    m_ball((sx * 0.078, -0.15, 1.595), 0.072)              # брыли
    m_ball((sx * 0.07, -0.20, 1.705), 0.03)                # надглазья

# --- ноги: короткие, толстые
for sx in (1, -1):
    m_taper([(sx * 0.145, 0.02, 0.91), (sx * 0.152, 0.0, 0.70), (sx * 0.155, -0.018, 0.52)], [0.118, 0.10, 0.075])
    m_ell((sx * 0.155, -0.05, 0.73), (0.09, 0.08, 0.15))      # квадрицепс
    m_taper([(sx * 0.155, -0.018, 0.50), (sx * 0.158, 0.0, 0.30), (sx * 0.16, 0.012, 0.11)], [0.072, 0.06, 0.047])
    m_ell((sx * 0.155, 0.04, 0.36), (0.065, 0.065, 0.11))     # икры
    m_ell((sx * 0.162, -0.045, 0.055), (0.062, 0.1, 0.05))    # стопа
    m_cap((sx * 0.162, 0.0, 0.095), (sx * 0.162, -0.12, 0.05), 0.046)

# --- левая (живая) рука, ладонью вниз
m_taper([SH_L, (0.45, 0.005, 1.495), EL_L + Vector((0.01, 0, 0))], [0.09, 0.085, 0.065])
m_ell((0.45, -0.035, 1.49), (0.10, 0.068, 0.072))          # бицепс
m_ell((0.45, 0.035, 1.495), (0.095, 0.058, 0.068))         # трицепс
m_taper([EL_L, (0.74, 0.0, 1.487), WR_L], [0.064, 0.058, 0.044])
m_ell((0.68, 0.0, 1.49), (0.08, 0.062, 0.058))             # предплечье
m_ell((0.935, 0.0, 1.478), (0.062, 0.05, 0.024))           # ладонь
for k, y in enumerate((-0.032, -0.011, 0.011, 0.032)):
    L = (0.075, 0.085, 0.08, 0.065)[k]
    m_taper([(0.985, y, 1.478), (0.985 + L * 0.6, y, 1.472), (0.985 + L, y, 1.455)], [0.017, 0.015, 0.012], 2)
m_taper([(0.92, -0.042, 1.475), (0.96, -0.072, 1.468), (0.995, -0.088, 1.458)], [0.019, 0.016, 0.012], 2)

# --- правая рука: мясо только до локтя (дальше металл)
m_taper([SH_R, (-0.47, 0.005, 1.495), (-0.61, 0.01, 1.49)], [0.105, 0.095, 0.075])
m_ell((-0.46, -0.04, 1.495), (0.11, 0.075, 0.08))
m_ell((-0.46, 0.04, 1.495), (0.10, 0.065, 0.075))

bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
flesh_me = bpy.data.meshes.new_from_object(mb_ob.evaluated_get(dg))
flesh_me.name = "Collector"
bpy.data.objects.remove(mb_ob)
flesh = bpy.data.objects.new("Collector", flesh_me)
sc.collection.objects.link(flesh)

# чистовая сетка: voxel remesh -> бугристый шум -> децимация
rm = flesh.modifiers.new("remesh", "REMESH")
rm.mode = "VOXEL"
rm.voxel_size = 0.008
apply_modifiers(flesh)
tex = bpy.data.textures.new("lumps", "CLOUDS")
tex.noise_scale = 0.045
tex.noise_depth = 2
dp = flesh.modifiers.new("lumps", "DISPLACE")
dp.texture = tex
dp.texture_coords = "GLOBAL"
dp.strength = 0.012
dp.mid_level = 0.5
apply_modifiers(flesh)
sm = flesh.modifiers.new("smooth", "SMOOTH")
sm.factor = 0.5
sm.iterations = 2
apply_modifiers(flesh)
FLESH_TRIS = int(ARGS[ARGS.index("flesh") + 1]) if "flesh" in ARGS else 11500
dec = flesh.modifiers.new("dec", "DECIMATE")
dec.ratio = FLESH_TRIS / max(1, tri_count(flesh))
dec.use_collapse_triangulate = True
apply_modifiers(flesh)
for p in flesh.data.polygons:
    p.use_smooth = True
for m in MATS:
    flesh.data.materials.append(m)


def is_hide(p):
    """Где растёт тёмная кабанья шкура: голова (кроме рыла), грива по хребту, голени."""
    j = 0.025 * noise.noise(p * 14.0) + 0.012 * noise.noise(p * 40.0)
    if (p - Vector((0, -0.06, 1.70))).length < 0.185 + j and p.y > -0.245 + j:
        return True
    if p.z > 1.15 + j and p.y > 0.0 and abs(p.x) < 0.07 + 0.5 * j + 0.12 * max(0.0, p.z - 1.3):
        return True
    if 0.12 + j < p.z < 0.36 + j:
        return True
    return False


for poly in flesh.data.polygons:
    if is_hide(poly.center):
        poly.material_index = MI["Hide"]
print("FLESH tris", tri_count(flesh))

# автовеса (heat)
DEFORM = [b[0] for b in BONES]
for o in sc.objects:
    o.select_set(False)
flesh.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
missing = [v.index for v in flesh.data.vertices if not v.groups]
print("HEAT unweighted verts:", len(missing))

# BVH плоти для посадки деталей и переноса весов
flesh_bvh = BVHTree.FromObject(flesh, bpy.context.evaluated_depsgraph_get())
fl_groups = {g.index: g.name for g in flesh.vertex_groups}


def flesh_weights(p, _i=None):
    """Веса ближайшей точки плоти (интерполяция по вершинам грани)."""
    loc, nrm, fi, dist = flesh_bvh.find_nearest(Vector(p))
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


def on_flesh(p, out=0.0):
    """Точка на поверхности плоти, ближайшая к p, вынесенная наружу на out; и нормаль."""
    loc, nrm, fi, dist = flesh_bvh.find_nearest(Vector(p))
    return loc + nrm * out, nrm


def surf_ray(origin, direction, out=0.0):
    hit = flesh_bvh.ray_cast(Vector(origin), Vector(direction).normalized())
    if hit[0] is None:
        return on_flesh(origin, out)
    return hit[0] + hit[1] * out, hit[1]


# ================================================================ механическая правая рука
# локальная система: z — вдоль руки от локтя (мировая -X), x — вперёд (мировая -Y), y — вверх (мировая +Z)
ARM_ROT = Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0))).to_4x4()
ARM_M = Matrix.Translation(EL_R) @ ARM_ROT
FA_LEN = (WR_R - EL_R).length


def A(bm):  # перенести деталь из локальной системы руки в мир
    return xf(bm, ARM_M)


mech = Part("Mech")
FA, HB, UA = "RightForeArm", "RightHand", "RightArm"
# локоть: тёмный шарнир (ось сгиба — мировая Z = локальная y), щёки-кронштейны
mech.add(A(cyl_between((0, -0.085, 0), (0, 0.085, 0), 0.068, 14)), "Dark", FA, 0.004)
for s in (1, -1):
    mech.add(A(box((0, s * 0.083, 0.025), (0.13, 0.022, 0.15), 0.01)), "Metal", FA, 0.004)
    mech.add(A(bolt((0, s * 0.096, 0), (0, s, 0), 0.022, 0.012, 8)), "Dark", FA)
# манжета на плече над локтем (вкручена в плоть)
mech.add(A(loft([R(-0.12, 0.165, 0.165, 0.05), R(-0.03, 0.175, 0.175, 0.055)], True, True)), "Metal", UA, 0.006)
for k in range(6):
    a = 2 * math.pi * k / 6 + 0.3
    n = Vector((math.cos(a), math.sin(a), 0))
    mech.add(A(bolt(n * 0.088 + Vector((0, 0, -0.075)), n, 0.012, 0.012)), "Dark", UA)
# корпус предплечья: тяжёлый, расширяется к запястью
mech.add(A(loft([R(0.05, 0.15, 0.15, 0.04), R(0.12, 0.19, 0.185, 0.05), R(0.26, 0.215, 0.205, 0.055),
                 R(0.33, 0.20, 0.19, 0.05), R(0.355, 0.17, 0.16, 0.04)])), "Metal", FA, 0.008)
# верхняя накладная плита и боковые рёбра
mech.add(A(loft([R(0.08, 0.13, 0.03, 0.01, 0, 0.105), R(0.32, 0.17, 0.03, 0.012, 0, 0.112)])), "Metal", FA, 0.005)
for z in (0.11, 0.2, 0.29):
    for s in (1, -1):
        mech.add(A(bolt((s * 0.06, 0.128, z), (0, 1, 0), 0.011, 0.01)), "Dark", FA)
for s in (1, -1):
    mech.add(A(box((s * 0.112, 0, 0.21), (0.02, 0.13, 0.2), 0.006)), "Metal", FA, 0.004)
# поршни снизу: цилиндр + шток
for s in (1, -1):
    mech.add(A(cyl_between((s * 0.055, -0.112, 0.07), (s * 0.055, -0.112, 0.22), 0.024, 10)), "Dark", FA, 0.003)
    mech.add(A(cyl_between((s * 0.055, -0.112, 0.22), (s * 0.055, -0.108, 0.33), 0.012, 8)), "Metal", FA)
# запястье: резиновая гофра
for k in range(3):
    z = 0.36 + k * 0.016
    mech.add(A(cyl_between((0, 0, z), (0, 0, z + 0.012), 0.072 - 0.004 * (k % 2), 12)), "Dark", HB)
# кулак: ладонь, пальцы полусогнуты к ладони (-y), большой палец спереди (+x)
WZ = FA_LEN
mech.add(A(loft([R(WZ + 0.02, 0.19, 0.12, 0.03, 0, -0.005), R(WZ + 0.13, 0.205, 0.115, 0.03, 0, -0.01)])), "Metal", HB, 0.008)
mech.add(A(loft([R(WZ + 0.03, 0.17, 0.03, 0.01, 0, 0.058), R(WZ + 0.13, 0.19, 0.03, 0.01, 0, 0.054)])), "Metal", HB, 0.004)
# пальцы: (ширина 0.046) сжаты в кулак, ось сгиба — локальная x; кончики уходят под ладонь (-y)
for k, x in enumerate((0.07, 0.0235, -0.0235, -0.07)):
    p = Vector((x, 0.012, WZ + 0.135))
    d = Vector((0, 0, 1))
    for j, (L, bend) in enumerate(zip((0.07, 0.052, 0.04), (20, 80, 75))):
        d = (Matrix.Rotation(math.radians(-bend), 3, "X") @ d).normalized()
        q = p + d * L
        mech.add(A(box_between(p, q, 0.044, 0.05, 0.01)), "Metal", HB, 0.004)
        mech.add(A(cyl_between(p + Vector((0.024, 0, 0)), p + Vector((-0.024, 0, 0)), 0.022, 8)), "Dark", HB)
        p = q
# большой палец спереди, прижат поверх сжатых пальцев
mech.add(A(box_between((0.10, -0.02, WZ + 0.04), (0.125, -0.06, WZ + 0.11), 0.048, 0.05, 0.01)), "Metal", HB, 0.004)
mech.add(A(box_between((0.125, -0.06, WZ + 0.11), (0.06, -0.085, WZ + 0.15), 0.044, 0.045, 0.01)), "Metal", HB, 0.004)
mech.add(A(box((0, 0.045, WZ + 0.175), (0.21, 0.05, 0.04), 0.01)), "Metal", HB, 0.006)  # кастет на костяшках
for x in (-0.07, 0, 0.07):
    mech.add(A(bolt((x, 0.072, WZ + 0.175), (0, 1, 0), 0.011, 0.01)), "Dark", HB)

# наплечник, вкрученный в дельту: купол, каждая вершина вынесена над поверхностью плоти
PC = Vector((-0.33, 0.0, 1.50))
PAX = Vector((-0.45, 0.0, 1.0)).normalized()          # ось купола: вверх и наружу
pq = Vector((0, 0, 1)).rotation_difference(PAX).to_matrix()
shell = bmesh.new()
NU, NV = 14, 5
grid = []
for i in range(NV + 1):
    th = math.radians(68) * i / NV
    row = []
    for k in range(NU if i else 1):
        ph = 2 * math.pi * k / NU
        d = (pq @ Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph) * 1.1, math.cos(th)))).normalized()
        hit = flesh_bvh.ray_cast(PC, d, 0.3)
        r = (hit[0] - PC).length if hit[0] is not None else 0.13
        s = PC + d * min(max(r, 0.09), 0.15)
        row.append(shell.verts.new(s + d * 0.022))
    grid.append(row)
for i in range(NV):
    for k in range(NU):
        if i == 0:
            shell.faces.new((grid[0][0], grid[1][k], grid[1][(k + 1) % NU]))
        else:
            shell.faces.new((grid[i][k], grid[i + 1][k], grid[i + 1][(k + 1) % NU], grid[i][(k + 1) % NU]))
bmesh.ops.recalc_face_normals(shell, faces=shell.faces)
rim = [v.co.copy() for v in grid[NV]]
bmesh.ops.solidify(shell, geom=shell.faces[:], thickness=0.018)
PW = {"RightArm": 0.6, "RightShoulder": 0.4}
mech.add(shell, "Metal", PW, 0.0)
for k in range(0, NU, 2):
    v = rim[k]
    loc, n = on_flesh(v, 0.0)
    mech.add(bolt(v + (v - PC).normalized() * 0.004, (v - PC), 0.011, 0.016), "Dark", PW)
    mech.add(cyl_between(loc - n * 0.004, loc + n * 0.004, 0.017, 8), "Wound", PW)

# ================================================================ пластины, болты в плоть, раны (веса — с плоти)
att = Part("Attach")


def flesh_plate(center_dir_origin, ray_dir, w, h, up_hint=(0, 0, 1), thick=0.012, n_bolts=4):
    loc, n = surf_ray(center_dir_origin, ray_dir, 0.004)
    up = Vector(up_hint)
    up = (up - n * up.dot(n)).normalized()
    side = up.cross(n)
    # пластина гнётся по поверхности: сетка 4x4 проецируется на плоть
    bm = bmesh.new()
    N = 4
    grid = []
    for i in range(N + 1):
        row = []
        for j in range(N + 1):
            p = loc + side * w * (i / N - 0.5) + up * h * (j / N - 0.5)
            q, qn = on_flesh(p, 0.006)
            row.append(bm.verts.new(q))
        grid.append(row)
    for i in range(N):
        for j in range(N):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bm.faces[0].normal.dot(n) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=-thick)
    att.add(bm, "Metal", flesh_weights, 0.0)
    corners = [(-0.38, -0.38), (0.38, -0.38), (0.38, 0.38), (-0.38, 0.38), (0, 0.42), (0, -0.42)][:n_bolts]
    for a, b in corners:
        q, qn = on_flesh(loc + side * w * a + up * h * b, 0.012)
        att.add(bolt(q, qn, 0.009, 0.012), "Dark", flesh_weights)
        r, rn = on_flesh(loc + side * w * a * 1.12 + up * h * b * 1.12, 0.001)
        wound = cyl_between(r - rn * 0.004, r + rn * 0.003, 0.017, 8)
        att.add(wound, "Wound", flesh_weights)


flesh_plate((-0.14, -0.4, 1.40), (0, 1, 0), 0.15, 0.13)              # правая грудная
flesh_plate((-0.25, 0.4, 1.43), (0, -1, 0), 0.15, 0.16)               # правая лопатка
flesh_plate((-0.20, -0.1, 1.15), (1, 0.4, 0), 0.11, 0.15, n_bolts=4)  # правый бок (рёбра)
flesh_plate((-0.35, -0.10, 1.74), (1, 0, -0.25), 0.09, 0.10, (0, 0, 1), n_bolts=3)  # пластина на черепе справа

# скобы-швы на животе и левом боку
def stitches(p0, p1, n):
    p0, p1 = Vector(p0), Vector(p1)
    for k in range(n):
        q, qn = on_flesh(p0.lerp(p1, (k + 0.5) / n), 0.003)
        d = (p1 - p0).normalized()
        across = qn.cross(d).normalized()
        att.add(box_between(q - across * 0.022, q + across * 0.022, 0.006, 0.006, 0.001), "Dark", flesh_weights)
    a, an = on_flesh(p0, -0.001)
    b, bn = on_flesh(p1, -0.001)
    mid = [on_flesh(p0.lerp(p1, t), 0.0005)[0] for t in (0.25, 0.5, 0.75)]
    scar, _ = tube([a] + mid + [b], 0.006, 6, 12)
    att.add(scar, "Wound", flesh_weights)


stitches((0.06, -0.3, 1.24), (-0.05, -0.3, 1.00), 6)
stitches((0.26, -0.05, 1.28), (0.21, -0.10, 1.08), 5)

# пояс из ремня с пряжкой
belt = bmesh.new()
rings = []
for zz in (0.895, 0.96):
    ring = []
    for k in range(28):
        a = 2 * math.pi * k / 28
        q, _ = surf_ray(Vector((0, 0.01, zz)) + Vector((math.cos(a), math.sin(a), 0)) * 0.6,
                        Vector((-math.cos(a), -math.sin(a), 0)), 0.009)
        ring.append(belt.verts.new(q))
    rings.append(ring)
for k in range(28):
    belt.faces.new((rings[0][k], rings[0][(k + 1) % 28], rings[1][(k + 1) % 28], rings[1][k]))
bmesh.ops.recalc_face_normals(belt, faces=belt.faces)
bmesh.ops.solidify(belt, geom=belt.faces[:], thickness=0.012)
att.add(belt, "Dark", flesh_weights, 0.0, sharp=False)
bq, bn = surf_ray((0, -0.6, 0.93), (0, 1, 0), 0.02)
att.add(box(bq, (0.08, 0.02, 0.07), 0.008), "Metal", flesh_weights, 0.003)

# рана вокруг манжеты на плече (плоть входит в металл)
for k in range(10):
    a = 2 * math.pi * k / 10
    q, qn = surf_ray(ARM_M @ Vector((math.cos(a) * 0.2, math.sin(a) * 0.2, -0.13)),
                     ARM_M.to_3x3() @ Vector((-math.cos(a), -math.sin(a), 0)), -0.004)
    att.add(sphere(q, 0.016, 8, 5, (1, 1, 0.5)), "Wound", flesh_weights, 0.0, sharp=False)

# ================================================================ голова: пятак, клыки, глаза, уши
head = Part("HeadParts")
SN_DIR = Vector((0, -1, -0.32)).normalized()        # ось рыла: вперёд и вниз
snout_tip, sn = surf_ray(Vector((0, -0.345, 1.578)) - SN_DIR * 0.4, SN_DIR, 0.0)
head.add(cyl_between(snout_tip - SN_DIR * 0.004, snout_tip + SN_DIR * 0.012, 0.047, 14, 0.044), "Dark", "Head", 0.004)
for sx in (1, -1):
    head.add(cyl_between(snout_tip + Vector((sx * 0.02, 0, 0)) + SN_DIR * 0.008,
                         snout_tip + Vector((sx * 0.02, 0, 0)) + SN_DIR * 0.016, 0.01, 8), "Wound", "Head")
    # нижние клыки: из нижней губы у рыла вверх-наружу, загнуты назад
    base = Vector((sx * 0.045, -0.29, 1.555))
    tusk, sv = tube([base, base + Vector((sx * 0.02, -0.025, 0.04)), base + Vector((sx * 0.05, -0.02, 0.085)),
                     base + Vector((sx * 0.065, 0.01, 0.115))], 0.016, 8, 10, 0.003)
    head.add(tusk, "Bone", "Head", 0.0, sharp=False)
    # мелкие зубы по нижней челюсти
    for k in range(3):
        p = Vector((sx * (0.03 + 0.008 * k), -0.27 + 0.035 * k, 1.565))
        head.add(cyl_between(p, p + Vector((0, 0, 0.02)), 0.006, 5, 0.001), "Bone", "Head")
    # глаза — маленькие, глубоко посаженные под надбровьем
    ep, en = surf_ray((sx * 0.06, -0.5, 1.69), (-sx * 0.22, 1, 0), -0.007)
    head.add(sphere(ep, 0.015, 8, 6), "Dark", "Head", 0.0, sharp=False)
    # уши: стоячие заострённые, развёрнуты назад-наружу
    ear = loft([R(0, 0.075, 0.018, 0.005), R(0.05, 0.06, 0.014, 0.004), R(0.11, 0.012, 0.008, 0.003)])
    xf(ear, Matrix.Translation(Vector((sx * 0.07, -0.05, 1.75))) @ Matrix.Rotation(math.radians(sx * 35), 4, "Y")
       @ Matrix.Rotation(math.radians(-30), 4, "X") @ Matrix.Rotation(math.radians(sx * 25), 4, "Z"))
    head.add(ear, "Hide", "Head", 0.0, sharp=False)
# грива: щетина-шипы по гребню головы и хребту
mane_path = [(0, -0.16, 1.85), (0, -0.04, 1.86), (0, 0.06, 1.75), (0, 0.13, 1.60), (0, 0.17, 1.47), (0, 0.16, 1.36)]
P = [Vector(p) for p in mane_path]
for k in range(22):
    t = k / 21 * (len(P) - 1)
    i = min(int(t), len(P) - 2)
    p = P[i].lerp(P[i + 1], t - i)
    for sxx in ((0.0,) if k % 2 == 0 else (0.022, -0.022)):
        dr = Vector((0, 0.3, -1)).normalized() if p.z > 1.7 else Vector((0, -1, -0.15)).normalized()
        q, n = surf_ray(p + Vector((sxx, 0, 0)) - dr * 0.35, dr, -0.006)
        tip = q + (n * 0.055 + Vector((0, 0.035, -0.01))) * (0.8 + 0.4 * ((k * 7) % 5) / 5)
        bone = "Head" if p.z > 1.66 and p.y < 0.07 else "Neck" if p.z > 1.52 else "UpperChest"
        head.add(cyl_between(q, tip, 0.012, 5, 0.001), "Dark", bone, 0.0)
# когти левой руки
for k, y in enumerate((-0.032, -0.011, 0.011, 0.032)):
    L = (0.075, 0.085, 0.08, 0.065)[k]
    tip = Vector((0.985 + L, y, 1.455))
    head.add(cyl_between(tip + Vector((-0.012, 0, 0.002)), tip + Vector((0.018, 0, -0.012)), 0.008, 6, 0.002), "Bone",
             "LeftHand")

# ================================================================ спина: насос, шланги, позвонки
back = Part("Back")
pump_c = on_flesh((-0.12, 0.35, 1.42), 0.0)[0] + Vector((0, 0.055, 0))
back.add(cyl_between(pump_c + Vector((0.09, 0, 0)), pump_c - Vector((0.09, 0, 0)), 0.06, 12), "Metal", "UpperChest", 0.006)
back.add(cyl_between(pump_c + Vector((0.095, 0, 0)), pump_c - Vector((0.095, 0, 0)), 0.045, 10), "Dark", "UpperChest")
back.add(box(pump_c + Vector((0, -0.04, 0)), (0.20, 0.03, 0.13), 0.01), "Metal", "UpperChest", 0.004)
for z in (1.02, 1.12, 1.22):
    p, n = surf_ray((0, 0.4, z), (0, -1, 0), 0.0)
    bone = "Spine" if z < 1.15 else "Chest" if z < 1.32 else "UpperChest"
    if z > 1.5:
        continue
    back.add(box(p + n * 0.012, (0.045, 0.03, 0.05), 0.008), "Metal", bone, 0.003)
    back.add(sphere(p, 0.03, 8, 5, (1, 0.6, 1)), "Wound", bone, 0.0, sharp=False)


def add_hose(points, r, stops):
    bm, sv = tube(points, r, 8)

    def w(p, i):
        s = sv[i]
        for (s0, b0), (s1, b1) in zip(stops[:-1], stops[1:]):
            if s <= s1:
                t = 0 if s1 == s0 else min(max((s - s0) / (s1 - s0), 0), 1)
                return {b0: 1 - t, b1: t} if b0 != b1 else {b0: 1.0}
        return {stops[-1][1]: 1.0}

    back.add(bm, "Dark", w, 0.0, sharp=False)


fa_top = ARM_M @ Vector((0.0, 0.125, 0.07))
fa_top2 = ARM_M @ Vector((-0.05, 0.12, 0.10))
for off, top, r in ((Vector((-0.04, 0, 0.03)), fa_top, 0.017), (Vector((-0.07, 0, -0.03)), fa_top2, 0.014)):
    p0 = pump_c + off + Vector((0, 0.0, 0))
    pts = [p0, p0 + Vector((-0.06, -0.02, 0.10)), Vector((-0.30, 0.08, 1.66)), Vector((-0.45, 0.09, 1.60)),
           Vector((-0.58, 0.085, 1.585)), top]
    add_hose(pts, r, [(0, "UpperChest"), (0.25, "UpperChest"), (0.45, "RightArm"), (0.72, "RightArm"),
                      (0.9, "RightForeArm"), (1.0, "RightForeArm")])
# хомуты на шлангах у насоса
back.add(cyl_between(pump_c + Vector((-0.02, 0.0, 0.07)), pump_c + Vector((-0.10, 0.0, 0.07)), 0.03, 8), "Metal",
         "UpperChest", 0.003)

# копыта (раздвоенные), вместо пальцев
for sx in (1, -1):
    for k in (1, -1):
        c = Vector((sx * 0.157 + k * 0.03, -0.15, 0.03))
        hv = loft([R(0.0, 0.05, 0.07, 0.015, c.x, c.y), R(0.055, 0.044, 0.058, 0.014, c.x, c.y + 0.008)])
        back.add(hv, "Dark", ("LeftToeBase" if sx > 0 else "RightToeBase"), 0.004)

# ================================================================ сборка
parts = [p.build(MATS) for p in (mech, att, head, back)]
for o in sc.objects:
    o.select_set(False)
for o in parts:
    o.select_set(True)
flesh.select_set(True)
bpy.context.view_layer.objects.active = flesh
bpy.ops.object.join()
body = flesh
body.name = "Collector"
# нормализация и не больше 4 влияний
bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
bpy.ops.object.mode_set(mode="OBJECT")
box_uv(body, 2.0)
body.parent = rig
if not any(m.type == "ARMATURE" for m in body.modifiers):
    mm = body.modifiers.new("Armature", "ARMATURE")
    mm.object = rig

# статистика
zs = [v.co.z for v in body.data.vertices]
xs = [v.co.x for v in body.data.vertices]
TRIS = tri_count(body)
print("TRIS", TRIS, "HEIGHT", min(zs), max(zs), "WIDTH", min(xs), max(xs))
print("MATS", [m.name for m in body.data.materials])
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Collector.blend"))

# ================================================================ экспорт меша+скелета
if "noexport" not in ARGS:
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, "Collector.fbx")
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
    exec(open(os.path.join(HERE, "render_collector.py"), encoding="utf-8").read())
