# Station — босс пролога «Регулятор»: первый подопытный-человек, мутировавший от неизвестного биовещества. ~2.5 м в стойке.
# Запуск: blender -b --python build_regulator.py [-- norender] [-- noexport]
# Асимметрия: ЛЕВАЯ рука огромная, в костяных наростах и пластинах; ПРАВАЯ — длинная тонкая, с длинными когтистыми пальцами.
# Плоть — метаболы -> voxel-ремеш -> шум -> децимация -> автовеса (heat). Голова (лицо) и нижняя челюсть — отдельная
# плоть с более мелким вокселем. Пальцы и ладонь тонкой руки, шипы, наросты, зубы, браслет — жёсткие детали.
# Пластины брони (Plate_*) — ОТДЕЛЬНЫЕ объекты, прикреплённые к костям (игра может их прятать/ломать).
# Модель стоит в естественной сутулой стойке (рест-поза Generic-рига), смотрит в -Y Blender (= +Z Unity),
# левая сторона существа = +X Blender. Строится сразу в метрах. Скелет: Root (в нуле, не анимируется) -> Body -> ...
# Анимации — regulator_anims.py. Примитивы — col_lib.py.
import bpy, bmesh, math, os, sys, random
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "Enemies", "Regulator")
RENDER_DIR = os.path.join(HERE, "renders_regulator")
os.makedirs(RENDER_DIR, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

bpy.ops.wm.read_factory_settings(use_empty=True)
exec(open(os.path.join(HERE, "col_lib.py"), encoding="utf-8").read())
from mathutils import noise

random.seed(7)
MAT_NAMES = ["REG_Skin", "REG_SoftSkin", "REG_Tissue", "REG_Bone", "REG_Plate", "REG_Cloth", "REG_Dark", "REG_Eye",
             "REG_Band"]
MI = {"Skin": 0, "Soft": 1, "Tissue": 2, "Bone": 3, "Plate": 4, "Cloth": 5, "Dark": 6, "Eye": 7, "Band": 8}
MATS = [
    make_mat("REG_Skin", (0.20, 0.155, 0.135), 0.0, 0.55),      # бледная серо-розовая, нездоровая человеческая кожа
    make_mat("REG_SoftSkin", (0.25, 0.12, 0.115), 0.0, 0.38),  # тонкая рука: истончённая, влажная, розово-красная
    make_mat("REG_Tissue", (0.30, 0.035, 0.025), 0.0, 0.28),      # вскрытая изменённая ткань на груди (слабое место)
    make_mat("REG_Bone", (0.20, 0.165, 0.11), 0.0, 0.5),       # костные наросты, шипы, зубы, когти
    make_mat("REG_Plate", (0.50, 0.46, 0.37), 0.0, 0.32),     # костяные пластины-броня (отдельные объекты)
    make_mat("REG_Cloth", (0.17, 0.21, 0.215), 0.0, 0.85),     # остатки лабораторной робы / штанов подопытного
    make_mat("REG_Dark", (0.015, 0.012, 0.012), 0.0, 0.3),     # зрачки, ногти, пасть, буквы на бирке
    make_mat("REG_Eye", (0.42, 0.40, 0.33), 0.0, 0.15),        # мутные глаза
    make_mat("REG_Band", (0.55, 0.20, 0.03), 0.1, 0.45),       # оранжевый пластиковый браслет и бирка подопытного
]
# слабое место должно светиться: эмиссия (в Unity — _EmissionColor, игра может усиливать/пульсировать)
_b = MATS[MI["Tissue"]].node_tree.nodes["Principled BSDF"]
_b.inputs["Emission Color"].default_value = (1.0, 0.25, 0.08, 1)
_b.inputs["Emission Strength"].default_value = 0.6
sc = bpy.context.scene
V = Vector


def rq(axis, deg):
    return Quaternion(V(axis), math.radians(deg))


# ================================================================ скелет (стойка)
HC = V((0, -0.40, 2.215))            # центр головы
SHL, ELL, WRL, HDL = V((0.44, -0.06, 1.96)), V((0.65, -0.02, 1.46)), V((0.72, -0.22, 0.98)), V((0.73, -0.28, 0.74))
FIST = V((0.73, -0.27, 0.84))       # центр кулака большой руки
SHR, ELR, WRR, KNR = V((-0.35, -0.08, 1.93)), V((-0.55, -0.04, 1.29)), V((-0.62, -0.20, 0.67)), V((-0.64, -0.25, 0.55))
LEG = {}
for S, sx in (("L", 1), ("R", -1)):
    LEG[S] = dict(Hp=V((sx * 0.19, 0.07, 1.02)), K=V((sx * 0.23, -0.17, 0.64)), A=V((sx * 0.24, 0.12, 0.30)),
                  B=V((sx * 0.24, -0.04, 0.05)), T=V((sx * 0.245, -0.19, 0.02)))
# кисть тонкой руки: hd — вдоль кисти, pn — куда смотрит ладонь (к бедру, +X), pw — ширина ладони
hd = (KNR - WRR).normalized()
pn = V((1, 0, 0.0))
pn = (pn - hd * pn.dot(hd)).normalized()
pw = hd.cross(pn).normalized()
FINGERS = {}      # имя -> [точки суставов] (база, сустав1, сустав2, кончик кости)
for k, (o, ln, curl) in enumerate(((-0.030, (0.13, 0.11, 0.09), 8), (0.0, (0.145, 0.12, 0.10), 6),
                                   (0.030, (0.13, 0.11, 0.09), 8))):
    p = KNR + pw * o
    pts = [p]
    d = (hd + pw * o * 1.2).normalized()
    for i, L in enumerate(ln):
        d = (Matrix.Rotation(math.radians(curl), 3, pw) @ d).normalized()   # лёгкий изгиб к ладони
        p = p + d * L
        pts.append(p)
    FINGERS["ArmThin_Finger%d" % (k + 1)] = pts
_p = WRR + hd * 0.05 + pn * 0.018 - pw * 0.035
_d = (hd * 0.6 + pn * 0.55 - pw * 0.35).normalized()
_pts = [_p]
for L in (0.09, 0.085, 0.075):
    _d = (Matrix.Rotation(math.radians(10), 3, pw) @ _d).normalized()
    _p = _p + _d * L
    _pts.append(_p)
FINGERS["ArmThin_Thumb"] = _pts
GRIP = KNR + hd * 0.10 + pn * 0.15                       # точка хвата (между сомкнутыми когтями)

BONES = [  # имя, голова, хвост, родитель, деформирует
    ("Root", (0, 0, 0), (0, 0, 0.15), None, False),
    ("Body", (0, 0.06, 1.10), (0, 0.06, 1.22), "Root", True),
    ("Pelvis", (0, 0.06, 1.10), (0, 0.10, 0.95), "Body", True),
    ("Spine", (0, 0.06, 1.10), (0, 0.0, 1.45), "Body", True),
    ("Chest", (0, 0.0, 1.45), (0, -0.10, 1.90), "Spine", True),
    ("Neck", (0, -0.14, 1.92), (0, -0.33, 2.10), "Chest", True),
    ("Head", (0, -0.33, 2.10), (0, -0.36, 2.36), "Neck", True),
    ("Jaw", tuple(HC + V((0, 0.035, -0.05))), tuple(HC + V((0, -0.085, -0.125))), "Head", True),
    ("WeakSpot", (0, -0.31, 1.72), (0, -0.41, 1.72), "Chest", False),
    ("ArmBig_Shoulder", (0.08, -0.06, 1.90), tuple(SHL), "Chest", True),
    ("ArmBig_Upper", tuple(SHL), tuple(ELL), "ArmBig_Shoulder", True),
    ("ArmBig_Lower", tuple(ELL), tuple(WRL), "ArmBig_Upper", True),
    ("ArmBig_Hand", tuple(WRL), tuple(HDL), "ArmBig_Lower", True),
    ("ArmBig_Fist", tuple(FIST), tuple(FIST + V((0, 0, -0.12))), "ArmBig_Hand", False),
    ("ArmThin_Shoulder", (-0.08, -0.06, 1.90), tuple(SHR), "Chest", True),
    ("ArmThin_Upper", tuple(SHR), tuple(ELR), "ArmThin_Shoulder", True),
    ("ArmThin_Lower", tuple(ELR), tuple(WRR), "ArmThin_Upper", True),
    ("ArmThin_Hand", tuple(WRR), tuple(KNR), "ArmThin_Lower", True),
    ("ArmThin_Grip", tuple(GRIP), tuple(GRIP + hd * 0.1), "ArmThin_Hand", False),
]
for fn, pts in FINGERS.items():
    for i in range(3):
        BONES.append(("%s_%d" % (fn, i + 1), tuple(pts[i]), tuple(pts[i + 1]),
                      "ArmThin_Hand" if i == 0 else "%s_%d" % (fn, i), True))
for S in ("L", "R"):
    g = LEG[S]
    BONES += [("Thigh_" + S, tuple(g["Hp"]), tuple(g["K"]), "Pelvis", True),
              ("Shin_" + S, tuple(g["K"]), tuple(g["A"]), "Thigh_" + S, True),
              ("Foot_" + S, tuple(g["A"]), tuple(g["B"]), "Shin_" + S, True),
              ("Toe_" + S, tuple(g["B"]), tuple(g["T"]), "Foot_" + S, True)]
NO_CONNECT = {"ArmThin_Lower", "ArmThin_Hand"}       # тонкая рука может «растягиваться» (смещение суставов)

arm_data = bpy.data.armatures.new("Regulator_Rig")
rig = bpy.data.objects.new("Armature", arm_data)
sc.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for name, h, t, par, dfm in BONES:
    b = arm_data.edit_bones.new(name)
    b.head, b.tail = V(h), V(t)
    b.roll = 0.0
    if name.startswith("ArmThin_Finger") or name.startswith("ArmThin_Thumb"):
        b.align_roll(pn)                             # локальная Z — к ладони: поворот вокруг X сгибает палец
    b.use_deform = dfm
    if par:
        b.parent = arm_data.edit_bones[par]
        b.use_connect = (V(h) - arm_data.edit_bones[par].tail).length < 1e-5 and name not in NO_CONNECT
bpy.ops.object.mode_set(mode="OBJECT")
BH = {n: (V(h), V(t)) for n, h, t, p, d in BONES}

# ================================================================ плоть (метаболы)
K = 1 / 0.575


def new_mb(name, res=0.016):
    mb = bpy.data.metaballs.new(name)
    mb.resolution = res
    mb.render_resolution = res
    mb.threshold = 0.6
    ob = bpy.data.objects.new(name, mb)
    sc.collection.objects.link(ob)
    return mb, ob


mb, mb_ob = new_mb("FleshMB")
CUR = [mb]


def m_ell(c, r, rot=None, stiff=2.0, neg=False):
    e = CUR[0].elements.new(type="ELLIPSOID")
    e.co = V(c)
    m = max(r)
    e.radius = m * K
    e.size_x, e.size_y, e.size_z = r[0] / m, r[1] / m, r[2] / m
    e.stiffness = stiff
    e.use_negative = neg
    if rot is not None:
        e.rotation = rot
    return e


def m_ball(c, r, stiff=2.0, neg=False):
    return m_ell(c, (r, r, r), None, stiff, neg)


def m_along(c, side, long, d, stiff=2.0, side2=None):
    return m_ell(c, (side, side2 or side, long), V((0, 0, 1)).rotation_difference(V(d).normalized()), stiff)


def m_cap(p1, p2, r, stiff=2.0):
    p1, p2 = V(p1), V(p2)
    d = p2 - p1
    e = CUR[0].elements.new(type="CAPSULE")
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


# --- торс: раздутая грудная клетка (левая половина больше), горб трапеций, узкая талия, таз
m_ell((0.03, -0.06, 1.69), (0.33, 0.26, 0.30), rq((1, 0, 0), -15))        # грудная клетка
m_ell((0.05, -0.04, 1.87), (0.40, 0.21, 0.14))                            # плечевой пояс
m_ell((0.17, -0.20, 1.79), (0.18, 0.09, 0.15), rq((0, 1, 0), 12))         # левая грудная (огромная)
m_ell((-0.13, -0.19, 1.79), (0.12, 0.07, 0.11), rq((0, 1, 0), -12))       # правая грудная
m_ell((0.06, 0.07, 1.99), (0.29, 0.17, 0.15))                             # горб трапеций
m_ell((0.22, 0.04, 2.05), (0.17, 0.15, 0.13))                             # левый горб (наросты под ним)
m_ell((0.25, 0.05, 1.62), (0.13, 0.14, 0.26), rq((0, 1, 0), -10))         # левая широчайшая
m_ell((-0.21, 0.04, 1.63), (0.10, 0.12, 0.22), rq((0, 1, 0), 10))         # правая широчайшая
m_ell((0, -0.08, 1.38), (0.21, 0.17, 0.17))                               # живот
m_ell((0, 0.02, 1.25), (0.20, 0.155, 0.14))                               # талия
m_ell((0, 0.05, 1.08), (0.215, 0.16, 0.14))                               # таз
m_ell((0, 0.15, 1.45), (0.16, 0.10, 0.22))                                # поясница
m_ell((0, 0.14, 1.78), (0.22, 0.12, 0.20))                                # спина
for sx in (1, -1):
    m_ell((sx * 0.11, 0.14, 1.02), (0.11, 0.10, 0.12))                      # ягодицы
    m_ell((sx * 0.15, -0.10, 1.40), (0.06, 0.07, 0.13), rq((0, 1, 0), sx * 12))   # косые
    for z in (1.31, 1.40):
        m_ball((sx * 0.055, -0.205, z), 0.045)                                # пресс (остатки)
# --- шея: толстая, уходит вперёд от сутулых плеч
m_taper([(0, -0.07, 1.86), (0, -0.22, 2.03), (0, -0.33, 2.12)], [0.15, 0.105, 0.08])
m_ell((0.06, -0.20, 2.02), (0.07, 0.08, 0.09))                            # левая сторона шеи бугрится
# --- большая левая рука
m_ell((0.46, -0.06, 1.96), (0.20, 0.20, 0.18))                            # дельта
m_taper([SHL, ELL], [0.145, 0.115])
m_along(SHL.lerp(ELL, 0.45) + V((0, -0.08, 0)), 0.115, 0.2, ELL - SHL)    # бицепс
m_along(SHL.lerp(ELL, 0.40) + V((0.04, 0.07, 0)), 0.125, 0.22, ELL - SHL)  # трицепс
m_ball(ELL, 0.115)
m_taper([ELL, WRL], [0.13, 0.12])
m_along(ELL.lerp(WRL, 0.42) + V((0.03, 0.0, 0)), 0.21, 0.26, WRL - ELL, side2=0.185)   # раздутое предплечье
m_ell(FIST, (0.165, 0.18, 0.17), V((0, 0, 1)).rotation_difference(HDL - WRL))           # кулак-булава
for k, (dx, dy) in enumerate(((0.07, -0.10), (0.0, -0.13), (-0.07, -0.10))):
    m_ball(FIST + V((dx, dy, -0.06)), 0.06)                                 # сросшиеся костяшки
for _ in range(16):                                                         # бугристые наросты на предплечье
    t = random.uniform(0.1, 0.9)
    c = ELL.lerp(WRL, t)
    a = random.uniform(-0.6, 2.2)                                           # снаружи и сзади
    m_ball(c + V((math.cos(a) * 0.17, math.sin(a) * 0.17, 0)), random.uniform(0.04, 0.07))
# --- тонкая правая рука (истощённая, длинная)
m_ell((-0.35, -0.08, 1.94), (0.085, 0.085, 0.085))
m_taper([SHR, ELR], [0.052, 0.043])
m_along(SHR.lerp(ELR, 0.4) + V((0, -0.012, 0)), 0.04, 0.12, ELR - SHR)
m_ball(ELR, 0.047)
m_taper([ELR, WRR], [0.044, 0.032])
m_along(ELR.lerp(WRR, 0.25), 0.045, 0.12, WRR - ELR)
m_ball(WRR, 0.034)
# --- ноги: человеческие бёдра, коленом вперёд, высоко поднятая «пятка» (скакательный сустав), длинная стопа
for S, sx in (("L", 1), ("R", -1)):
    g = LEG[S]
    Hp, Kn, A, B = g["Hp"], g["K"], g["A"], g["B"]
    m_taper([Hp, Kn], [0.15, 0.10])
    m_along(Hp.lerp(Kn, 0.5) + V((sx * 0.02, -0.06, 0)), 0.11, 0.24, Kn - Hp)
    m_along(Hp.lerp(Kn, 0.45) + V((0, 0.06, 0)), 0.095, 0.21, Kn - Hp)
    m_ball(Kn, 0.092)
    m_taper([Kn, A], [0.085, 0.058])
    m_along(Kn.lerp(A, 0.3) + V((0, 0.05, 0.03)), 0.085, 0.16, A - Kn)      # икра
    m_ball(A, 0.06)
    m_taper([A, B], [0.058, 0.05])
    m_ell(B + V((0, -0.02, -0.005)), (0.075, 0.07, 0.045))
    for dx in (-0.05, -0.017, 0.017, 0.05):
        m_cap(B + V((sx * dx, -0.03, -0.01)), V((sx * (0.245 + dx * 1.3), -0.17, 0.025)), 0.024)

# --- голова: отдельная плоть, мелкий воксель (лицо должно читаться человеческим)
hmb, hmb_ob = new_mb("HeadMB", 0.006)
CUR[0] = hmb


def H_(x, y, z):
    return HC + V((x, y, z))


m_ell(H_(0, 0.02, 0.045), (0.088, 0.105, 0.098))                  # свод черепа
m_ell(H_(0, -0.055, -0.02), (0.066, 0.06, 0.075))                 # лицевая часть
m_ell(H_(0, -0.087, 0.038), (0.074, 0.022, 0.018))                # надбровье
for sx in (1, -1):
    m_ball(H_(sx * 0.055, -0.072, -0.012), 0.027)                  # скулы
    m_ell(H_(sx * 0.052, -0.05, -0.055), (0.03, 0.04, 0.03))       # щёки
    m_ell(H_(sx * 0.088, 0.005, -0.005), (0.012, 0.024, 0.034))    # уши
    m_ball(H_(sx * 0.036, -0.100, 0.008), 0.021, neg=True)        # глазницы
m_cap(H_(0, -0.098, 0.022), H_(0, -0.122, -0.032), 0.012)         # спинка носа
m_ball(H_(0, -0.122, -0.036), 0.016)                              # кончик носа
for sx in (1, -1):
    m_ball(H_(sx * 0.016, -0.112, -0.043), 0.011)                 # крылья носа
m_ell(H_(0, -0.106, -0.068), (0.036, 0.014, 0.011))               # верхняя губа
m_ell(H_(0, -0.07, -0.062), (0.05, 0.04, 0.02))                   # нёбо/дёсны сверху
m_taper([H_(0, 0.03, -0.06), H_(0, 0.06, -0.14)], [0.06, 0.07])  # затылок -> шея (уходит в шею тела)
# искажение: костный нарост с левой стороны (виска к щеке), левый глаз заплыл
m_ell(H_(0.072, -0.03, 0.05), (0.04, 0.06, 0.05))
m_ell(H_(0.07, -0.065, -0.01), (0.035, 0.035, 0.04))
m_ell(H_(0.04, -0.093, 0.026), (0.026, 0.016, 0.013))             # опухшее веко над левым глазом
m_ell(H_(0.05, 0.03, 0.11), (0.05, 0.06, 0.03))                   # бугор на темени слева

# --- нижняя челюсть: отдельная плоть на кости Jaw
jmb, jmb_ob = new_mb("JawMB", 0.006)
CUR[0] = jmb
m_ell(H_(0, -0.092, -0.118), (0.036, 0.03, 0.03))                 # подбородок
for sx in (1, -1):
    m_cap(H_(sx * 0.068, -0.005, -0.075), H_(sx * 0.03, -0.085, -0.118), 0.022)   # ветви челюсти
m_ell(H_(0, -0.102, -0.084), (0.033, 0.014, 0.012))               # нижняя губа
m_ell(H_(0, -0.06, -0.098), (0.045, 0.045, 0.018))                # дно рта
CUR[0] = mb


def mb_to_mesh(ob, name, voxel, disp, tris, dscale=0.05):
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
    if disp > 0:
        tex = bpy.data.textures.get("lumps_%s" % name) or bpy.data.textures.new("lumps_%s" % name, "CLOUDS")
        tex.noise_scale = dscale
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


FLESH_TRIS = int(ARGS[ARGS.index("flesh") + 1]) if "flesh" in ARGS else 9500
flesh = mb_to_mesh(mb_ob, "Regulator", 0.011, 0.012, FLESH_TRIS)
head = mb_to_mesh(hmb_ob, "HeadFlesh", 0.0045, 0.0, 2400)
jaw = mb_to_mesh(jmb_ob, "LowerJaw", 0.0045, 0.0, 700)
print("FLESH tris", tri_count(flesh), "HEAD", tri_count(head), "JAW", tri_count(jaw))

# ---------------------------------------------------------------- автовеса (heat) только для плоти тела
NO_HEAT = {"Jaw", "WeakSpot", "ArmBig_Fist", "ArmThin_Grip"} | {n for n, *_ in BONES if "Finger" in n or "Thumb" in n}
for b in arm_data.bones:
    b.use_deform = b.name not in NO_HEAT and b.name != "Root"
for o in sc.objects:
    o.select_set(False)
flesh.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
for b in arm_data.bones:
    b.use_deform = {n: d for n, h, t, p, d in BONES}[b.name]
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


def set_only(ob, vi, bone):
    for g in list(ob.data.vertices[vi].groups):
        ob.vertex_groups[g.group].remove([vi])
    (ob.vertex_groups.get(bone) or ob.vertex_groups.new(name=bone)).add([vi], 1.0, "REPLACE")


# защита от «перетекания» heat: вершины руки не должны тянуться торсом/ногами и наоборот
def chain_of(name):
    if name.startswith("ArmBig"):
        return "big"
    if name.startswith("ArmThin"):
        return "thin"
    if name.endswith("_L") and name[:-2] in ("Thigh", "Shin", "Foot", "Toe"):
        return "legL"
    if name.endswith("_R") and name[:-2] in ("Thigh", "Shin", "Foot", "Toe"):
        return "legR"
    return "core"


fixed_bleed = 0
gname = {g.index: g.name for g in flesh.vertex_groups}
for v in flesh.data.vertices:
    near = min(DEFORM, key=lambda n: seg_dist(v.co, *BH[n]))
    ch = chain_of(near)
    if ch == "core" or near in ("ArmBig_Shoulder", "ArmThin_Shoulder"):
        continue
    # для дальних от торса частей конечности — убрать веса чужих цепочек
    if near in ("ArmBig_Upper", "ArmThin_Upper", "Thigh_L", "Thigh_R"):
        # у корня конечности торс оставляем, убираем только чужие конечности (рука <-> бедро)
        bad = [g for g in v.groups if chain_of(gname[g.group]) not in (ch, "core")]
    else:
        bad = [g for g in v.groups if chain_of(gname[g.group]) not in (ch,)]
    if bad:
        for g in bad:
            flesh.vertex_groups[g.group].remove([v.index])
        if not v.groups:
            set_only(flesh, v.index, near)
        fixed_bleed += 1
print("HEAT cross-chain weights removed on verts:", fixed_bleed)
# бока торса ниже подмышек не должны тянуться руками (иначе при подъёме руки бок растягивается «занавеской»)
side_fix = 0
for v in flesh.data.vertices:
    near = min(DEFORM, key=lambda n: seg_dist(v.co, *BH[n]))
    if chain_of(near) != "core" or near in ("ArmBig_Shoulder", "ArmThin_Shoulder"):
        continue
    lim = 1.80 if v.co.x < 0 else 1.70
    if v.co.z > lim:
        continue
    bad = [g for g in v.groups if chain_of(gname[g.group]) in ("big", "thin")]
    if bad:
        for g in bad:
            flesh.vertex_groups[g.group].remove([v.index])
        if not v.groups:
            set_only(flesh, v.index, near)
        side_fix += 1
print("HEAT arm weights removed from torso sides:", side_fix)
hgrp = head.vertex_groups.new(name="Head")
hgrp.add([v.index for v in head.data.vertices], 1.0, "REPLACE")
jgrp = jaw.vertex_groups.new(name="Jaw")
jgrp.add([v.index for v in jaw.data.vertices], 1.0, "REPLACE")
# шея головы плавно переходит в Neck
ng = head.vertex_groups.new(name="Neck")
for v in head.data.vertices:
    t = max(0.0, min(1.0, (HC.z - 0.07 - v.co.z) / 0.08))
    if t > 0:
        hgrp.add([v.index], 1 - t * 0.7, "REPLACE")
        ng.add([v.index], t * 0.7, "REPLACE")

dg = bpy.context.evaluated_depsgraph_get()
flesh_bvh = BVHTree.FromObject(flesh, dg)
head_bvh = BVHTree.FromObject(head, dg)
jaw_bvh = BVHTree.FromObject(jaw, dg)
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
    d = V(d).normalized()
    loc, nrm, fi, dist = (bvh or flesh_bvh).ray_cast(V(p) - d * 0.5, d, 2.0)
    if loc is None:
        return None, None
    return loc + nrm * out, nrm


def fixed(w):
    return lambda p, i: w


def dom_group(ob, groups_map, vi):
    v = ob.data.vertices[vi]
    if not v.groups:
        return ""
    g = max(v.groups, key=lambda g: g.weight)
    return groups_map[g.group]


# ================================================================ материалы плоти
TISSUE = [V((-0.07, -0.33, 1.77)), V((0.11, -0.33, 1.66)), V((-0.13, -0.27, 1.57))]
TIS_R = [0.095, 0.075, 0.055]
TISSUE_S = []
for c, r in zip(TISSUE, TIS_R):
    p, n = surf(c + V((0, -0.4, 0)), (0, 1, 0))
    TISSUE_S.append((p if p is not None else c, n if n is not None else V((0, -1, 0)), r))


def in_tissue(p, pad=0.0):
    for c, n, r in TISSUE_S:
        rr = r * 0.95 + pad
        if (p - c).length < rr:
            return True
    return False


for poly in flesh.data.polygons:
    p, n = poly.center, poly.normal
    dg_ = dom_group(flesh, fl_groups, poly.vertices[0])
    mi = MI["Skin"]
    if in_tissue(p):
        mi = MI["Tissue"]
    elif dg_ in ("ArmThin_Upper", "ArmThin_Lower", "ArmThin_Hand") and p.z < 1.82:
        mi = MI["Soft"]
    elif dg_.startswith("ArmBig") and dg_ != "ArmBig_Shoulder" and \
            n.dot(V((0.85, 0.45, 0.25)).normalized()) + 0.5 * noise.noise(p * 3.5) > -0.05:
        mi = MI["Bone"]                                         # костная корка на большой руке (снаружи и сзади)
    elif p.x > 0.10 and p.z > 1.88 and p.y > -0.12 and noise.noise(p * 4) + (p.x - 0.25) * 2 > -0.05:
        mi = MI["Bone"]                                         # корка на левом горбе
    elif 0.05 < p.x < 0.2 and -0.3 < p.y < -0.1 and 1.95 < p.z < 2.12 and noise.noise(p * 6) > 0.15:
        mi = MI["Bone"]                                         # наросты ползут по шее слева
    poly.material_index = mi
for poly in head.data.polygons:
    p, n = poly.center, poly.normal
    lp = p - HC
    mi = MI["Skin"]
    if lp.y < -0.04 and -0.085 < lp.z < -0.05 and n.z < -0.4 and abs(lp.x) < 0.05:
        mi = MI["Dark"]                                         # нёбо (видно при открытой пасти)
    elif lp.x > 0.05 + 0.015 * noise.noise(p * 18) and lp.z > -0.045 and lp.y > -0.09:
        mi = MI["Bone"]                                         # костный нарост на левой половине лица
    poly.material_index = mi
for poly in jaw.data.polygons:
    lp = poly.center - HC
    poly.material_index = MI["Dark"] if poly.normal.z > 0.5 and abs(lp.x) < 0.04 and lp.y > -0.1 else MI["Skin"]

# ================================================================ жёсткие детали
det = Part("Details")
# --- шипы вдоль позвоночника и на плечах
SPIKES = []
for k in range(9):
    z = 2.04 - k * 0.095
    big = 1.0 - 0.06 * k
    p, n = surf(V((0.0, 0.8, z)), (0, -1, 0))
    if p is None:
        continue
    d = (n + V((0, 0.2, 0.9 - 0.08 * k))).normalized()
    L = (0.20 - 0.012 * k) * big
    SPIKES.append((p, d, L, 0.035 * big))
for (x, y, z, L, r, tilt) in ((0.26, 0.02, 2.2, 0.30, 0.045, 0.6), (0.38, 0.0, 2.17, 0.26, 0.042, 0.8),
                              (0.16, 0.08, 2.17, 0.24, 0.04, 0.4), (0.33, 0.09, 2.1, 0.2, 0.035, 0.6),
                              (0.48, -0.04, 2.12, 0.16, 0.03, 1.0), (0.10, 0.12, 2.06, 0.16, 0.03, 0.3),
                              (-0.22, 0.04, 2.1, 0.11, 0.022, -0.6), (-0.30, -0.02, 2.06, 0.08, 0.018, -0.8)):
    p, n = surf(V((x, y, z + 0.6)), (0, 0, -1))
    if p is None:
        continue
    d = (n + V((tilt * 0.5, 0.25, 0.6))).normalized()
    SPIKES.append((p, d, L, r))
for p, d, L, r in SPIKES:
    w = flesh_weights(p)
    tip = p + d * L
    det.add(tube([p - d * 0.03, p + d * L * 0.5 + V((0, 0.02, 0)) * L, tip], r, 6, 5, 0.003)[0], "Bone", fixed(w), 0.0)
# локоть и плечо большой руки, пятки (скакательный сустав)
for base, d, L, r, bone in ((ELL + V((0.06, 0.12, 0.0)), V((0.4, 1, -0.3)), 0.2, 0.04, "ArmBig_Lower"),
                            (ELL + V((0.13, 0.05, 0.05)), V((1, 0.4, -0.1)), 0.13, 0.03, "ArmBig_Lower")):
    d = V(d).normalized()
    det.add(cyl_between(base - d * 0.03, base + d * L, r, 7, 0.003), "Bone", bone, 0.0)
for S, sx in (("L", 1), ("R", -1)):
    A = LEG[S]["A"]
    det.add(cyl_between(A + V((0, 0.02, 0)), A + V((sx * 0.01, 0.12, 0.04)), 0.025, 6, 0.003), "Bone", "Foot_" + S, 0.0)
# --- костяные наросты-бугры (поверх корки): большая рука, горб, шея слева
growth_pts = []
for _ in range(22):
    t = random.uniform(0.0, 1.0)
    if t < 0.45:
        c = SHL.lerp(ELL, random.uniform(0.15, 0.95))
        a = random.uniform(-0.5, 1.8)
        o = V((math.cos(a), math.sin(a), 0)) * 0.3
    else:
        c = ELL.lerp(WRL, random.uniform(0.05, 0.95))
        a = random.uniform(-0.7, 2.3)
        o = V((math.cos(a), math.sin(a), 0)) * 0.35
    p, n = surf(c + o, -o)
    if p is not None:
        growth_pts.append((p, n, random.uniform(0.022, 0.045)))
for _ in range(10):
    p, n = surf(V((random.uniform(0.08, 0.5), random.uniform(-0.05, 0.12), 2.6)), (0, 0, -1))
    if p is not None:
        growth_pts.append((p, n, random.uniform(0.025, 0.05)))
for _ in range(6):
    p, n = surf(V((0.4, random.uniform(-0.3, -0.12), random.uniform(1.96, 2.1))), (-1, 0, 0))
    if p is not None:
        growth_pts.append((p, n, random.uniform(0.015, 0.028)))
for p, n, r in growth_pts:
    q = V((0, 0, 1)).rotation_difference(n)
    bm = sphere(V((0, 0, 0)), 1.0, 5, 3)
    M = Matrix.Translation(p - n * r * 0.35) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((r, r * 1.2, r * 0.75, 1))
    det.add(xf(bm, M), "Bone", fixed(flesh_weights(p)), 0.0, sharp=False)
# наросты на лице слева (на голове)
for (x, y, z, r) in ((0.085, -0.03, 0.06, 0.018), (0.08, -0.06, 0.01, 0.014), (0.07, 0.01, 0.10, 0.02),
                     (0.09, 0.02, 0.04, 0.015), (0.075, -0.075, -0.03, 0.011)):
    p, n = surf(H_(x, y, z) + V((0.2, 0, 0)), (-1, 0, 0), bvh=head_bvh)
    if p is not None:
        det.add(sphere(p - n * r * 0.3, r, 6, 4, (0.8, 1.1, 1.0)), "Bone", "Head", 0.0, sharp=False)
# --- слабое место: вздутые узлы ткани и светящиеся «вены» от очагов
def frame_m(x, y, z, c):
    M = Matrix((tuple(x), tuple(y), tuple(z))).transposed().to_4x4()
    M.translation = c
    return M


for ci, (c, n, r) in enumerate(TISSUE_S):
    # вздутая мембрана очага: сплюснутый бугристый эллипсоид, наполовину в груди
    t1 = n.orthogonal().normalized()
    t2 = n.cross(t1)
    bm = sphere(V((0, 0, 0)), 1.0, 12, 8)
    for v in bm.verts:
        v.co = v.co * (1 + 0.22 * noise.noise(v.co * 2.3 + V((ci * 3, 1, 2))))
    M = frame_m(t1, t2, n, c - n * r * 0.12) @ Matrix.Diagonal((r * 1.05, r * 0.9, r * 0.42, 1))
    det.add(xf(bm, M), "Tissue", lambda p_, i_: flesh_weights(p_), 0.0, sharp=False)
    for k in range(4):                                       # пузыри-узлы на мембране
        a = 2 * math.pi * k / 4 + random.uniform(-0.5, 0.5)
        p = c + (t1 * math.cos(a) + t2 * math.sin(a)) * r * 0.45 + n * r * 0.22
        rr = r * random.uniform(0.2, 0.32)
        det.add(sphere(p, rr, 6, 4, (1, 1, 0.75)), "Tissue", fixed(flesh_weights(p)), 0.0, sharp=False)
    for k in range(2):
        a = random.uniform(0, 2 * math.pi)
        t1 = n.orthogonal().normalized()
        t2 = n.cross(t1)
        dirv = t1 * math.cos(a) + t2 * math.sin(a)
        pts = []
        for i in range(7):
            q = c + dirv * (r * 0.8 + i * 0.05) + n.cross(dirv) * 0.02 * math.sin(i * 1.7 + k)
            p, nn = surf(q - n * 0.3, -n, 0.002)
            if p is not None:
                pts.append(p)
        if len(pts) >= 3:
            bmv, sv = tube(pts, 0.0075, 5, 8, 0.003)
            det.add(bmv, "Tissue", lambda p_, i_: flesh_weights(p_), 0.0, sharp=False)
# --- лицо: глаза, зубы, пасть
for sx, r, sink in ((-1, 0.0165, 0.0), (1, 0.012, 0.006)):          # правый глаз широко открыт, левый заплыл
    c = H_(sx * 0.036, -0.093 + sink, 0.008)
    det.add(sphere(c, r, 10, 7), "Eye", "Head", 0.0, sharp=False)
    det.add(sphere(c + V((sx * 0.002, -r * 0.92, 0.0)), r * 0.38, 8, 4, (1, 0.35, 1)), "Dark", "Head", 0.0, sharp=False)
det.add(sphere(H_(0, -0.045, -0.078), 0.042, 8, 5, (1, 1.2, 0.5)), "Dark", "Head", 0.0, sharp=False)   # пасть
det.add(sphere(H_(0, -0.05, -0.1), 0.036, 8, 5, (1, 1.2, 0.45)), "Dark", "Jaw", 0.0, sharp=False)
for k in range(10):
    a = math.radians(-70 + k * 140 / 9)
    for jaw_side, z, bone, bvh in ((1, -0.072, "Head", head_bvh), (-1, -0.086, "Jaw", jaw_bvh)):
        if random.random() < 0.12:
            continue                                                # нескольких зубов нет
        c = H_(math.sin(a) * 0.033, -0.068 - math.cos(a) * 0.03, z)
        ln = 0.010 + (0.008 if k in (2, 7) else 0.0) + random.uniform(0, 0.003)   # «клыки» вытянуты мутацией
        w = 0.0085
        p1 = c
        p2 = c + V((0, 0, -jaw_side * ln))
        det.add(cyl_between(p1, p2, w * 0.6, 4, w * 0.45), "Bone", bone, 0.0)
# --- ладонь и пальцы тонкой руки (жёсткие сегменты с суставами, на концах — длинные когти)
palm = sphere(V((0, 0, 0)), 1.0, 8, 6)


det.add(xf(palm, frame_m(pw, hd, pn, WRR.lerp(KNR, 0.55)) @ Matrix.Diagonal((0.05, 0.075, 0.02, 1))), "Soft",
        "ArmThin_Hand", 0.0, sharp=False)
det.add(sphere(WRR + hd * 0.02, 0.032, 8, 6), "Soft", {"ArmThin_Hand": 0.5, "ArmThin_Lower": 0.5}, 0.0, sharp=False)
for fn, pts in FINGERS.items():
    rad_ = 0.015 if "Thumb" not in fn else 0.016
    for i in range(3):
        a, b = pts[i], pts[i + 1]
        bn = "%s_%d" % (fn, i + 1)
        r0 = rad_ * (1 - 0.16 * i)
        det.add(cyl_between(a, b, r0, 7, r0 * 0.85), "Soft", bn, 0.0, sharp=False)
        det.add(sphere(a, r0 * 1.15, 6, 4), "Soft", bn if i else "ArmThin_Hand", 0.0, sharp=False)
    d = (pts[3] - pts[2]).normalized()
    tip = pts[3] + (Matrix.Rotation(math.radians(18), 3, pw) @ d) * 0.085
    det.add(tube([pts[3] - d * 0.03, pts[3] + d * 0.035, tip], 0.012, 6, 6, 0.0015)[0], "Bone", "%s_3" % fn, 0.0,
            sharp=False)
# --- браслет подопытного на тонком запястье и бирка с номером
bd = (WRR - ELR).normalized()
bc = WRR + bd * 0.05
u1 = bd.orthogonal().normalized()
u2 = bd.cross(u1)
bm = bmesh.new()
rings = []
for s in (-0.016, 0.016):
    ring = []
    for k in range(14):
        a = 2 * math.pi * k / 14
        dd = u1 * math.cos(a) + u2 * math.sin(a)
        for rr in (0.041,):
            ring.append(bm.verts.new(bc + bd * s + dd * rr))
    rings.append(ring)
inner = []
for s in (-0.016, 0.016):
    inner.append([bm.verts.new(bc + bd * s + (u1 * math.cos(2 * math.pi * k / 14) + u2 * math.sin(2 * math.pi * k / 14)) * 0.034)
                  for k in range(14)])
for k in range(14):
    k2 = (k + 1) % 14
    bm.faces.new((rings[0][k], rings[0][k2], rings[1][k2], rings[1][k]))
    bm.faces.new((inner[1][k], inner[1][k2], inner[0][k2], inner[0][k]))
    bm.faces.new((inner[0][k], inner[0][k2], rings[0][k2], rings[0][k]))
    bm.faces.new((rings[1][k], rings[1][k2], inner[1][k2], inner[1][k]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
det.add(bm, "Band", "ArmThin_Lower", 0.0, sharp=True)
lat = V((-1, 0, 0))                                           # бирка снаружи запястья
lat = (lat - bd * lat.dot(bd)).normalized()
tag_c = bc + lat * 0.046 + bd * 0.03
tag_up = -bd
tag_side = tag_up.cross(lat).normalized()
det.add(xf(box(V((0, 0, 0)), V((0.048, 0.032, 0.004)), 0.002), frame_m(tag_side, tag_up, lat, tag_c)), "Band",
        "ArmThin_Lower", 0.0)
TEXT_OK = False
try:
    cu = bpy.data.curves.new("TagText", "FONT")
    cu.body = "S-01"
    cu.size = 0.016
    cu.extrude = 0.0006
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.resolution_u = 2
    to = bpy.data.objects.new("TagText", cu)
    sc.collection.objects.link(to)
    bpy.context.view_layer.update()
    tme = bpy.data.meshes.new_from_object(to.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(to)
    tbm = bmesh.new()
    tbm.from_mesh(tme)
    bpy.data.meshes.remove(tme)
    bmesh.ops.triangulate(tbm, faces=tbm.faces)
    det.add(xf(tbm, frame_m(tag_side, tag_up, lat, tag_c + lat * 0.0025)), "Dark", "ArmThin_Lower", 0.0)
    TEXT_OK = True
except Exception as ex:
    print("TAG TEXT FAILED", ex)
# --- ногти на пальцах ног
for S, sx in (("L", 1), ("R", -1)):
    for dx in (-0.05, -0.017, 0.017, 0.05):
        tip = V((sx * (0.245 + dx * 1.3), -0.175, 0.035))
        det.add(sphere(tip, 0.016, 5, 3, (1, 1.3, 0.5)), "Dark", "Toe_" + S, 0.0, sharp=False)

# ================================================================ остатки одежды: штаны и роба (оболочка поверх кожи)
cloth = flesh.copy()
cloth.data = flesh.data.copy()
cloth.name = "Cloth"
sc.collection.objects.link(cloth)
cg = {g.index: g.name for g in cloth.vertex_groups}


def cloth_keep(p, n, dgp):
    if in_tissue(p, 0.03):
        return False
    if dgp.startswith("ArmBig") or dgp in ("ArmThin_Lower", "ArmThin_Hand") or dgp.startswith(("Shin", "Foot", "Toe")):
        return False
    hole = noise.noise(p * 7 + V((3, 1, 2))) > 0.42                     # дыры
    if hole:
        return False
    # штаны: от пояса до середины бедра, рваный низ
    if 0.70 + 0.07 * noise.noise(p * 13) < p.z < 1.22 + 0.02 * noise.noise(p * 9):
        return True
    # роба: правая сторона и спина, левая сорвана наростами; рваный подол
    if 1.15 + 0.08 * noise.noise(p * 10) < p.z < 2.05:
        if dgp == "ArmThin_Upper":
            return p.z > 1.62 + 0.05 * noise.noise(p * 15)                # остаток рукава
        if p.x < -0.24 and p.z < 1.85:
            return False                                                   # подмышка/бок у тонкой руки — открыто
        lim = 0.02 + 0.10 * noise.noise(p * 6 + V((5, 5, 5))) + (0.15 if p.y > 0.05 else 0.0)
        if p.x < lim and dgp not in ("Neck", "Head"):
            return True
    return False


bm = bmesh.new()
bm.from_mesh(cloth.data)
dl = bm.verts.layers.deform.verify()
kill = []
for f in bm.faces:
    c = f.calc_center_median()
    v0 = f.verts[0]
    dgp = cg[max(v0[dl].items(), key=lambda kv: kv[1])[0]] if v0[dl] else ""
    if not cloth_keep(c, f.normal, dgp):
        kill.append(f)
bmesh.ops.delete(bm, geom=kill, context="FACES")
# мелкие обрывки — убрать
bm.verts.ensure_lookup_table()
for v in bm.verts:
    v.co = v.co + v.normal * (0.011 + 0.006 * max(0.0, -v.normal.z))
# рваные лоскуты по подолу робы и по низу штанин
bnd = [e for e in bm.edges if e.is_boundary and all(v.normal.z > -0.6 for v in e.verts)]
low = [e for e in bnd if (e.verts[0].co.z < 1.35 and e.verts[0].co.z > 1.05) or e.verts[0].co.z < 0.86]
ext = bmesh.ops.extrude_edge_only(bm, edges=low)
nv = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
for v in nv:
    L = 0.03 + 0.07 * max(0.0, noise.noise(v.co * 25))
    v.co = v.co + V((0, 0, -L)) + v.normal * 0.004
for f in bm.faces:
    f.material_index = MI["Cloth"]
    f.smooth = True
bm.to_mesh(cloth.data)
bm.free()
cloth.modifiers.clear()
dec = cloth.modifiers.new("dec", "DECIMATE")
dec.ratio = min(1.0, 1400 / max(1, tri_count(cloth)))
apply_modifiers(cloth)
sol = cloth.modifiers.new("sol", "SOLIDIFY")
sol.thickness = 0.006
sol.offset = -1.0
apply_modifiers(cloth)
cloth.modifiers.clear()
print("CLOTH tris", tri_count(cloth))

# ================================================================ сборка тела
parts = [det.build(MATS)]
print("PART TRIS", [(o.name, tri_count(o)) for o in parts + [head, jaw, cloth]])
for o in sc.objects:
    o.select_set(False)
for o in parts + [head, jaw, cloth]:
    o.select_set(True)
flesh.select_set(True)
bpy.context.view_layer.objects.active = flesh
bpy.ops.object.join()
body = flesh
body.name = "Regulator"
bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
bpy.ops.object.mode_set(mode="OBJECT")
for g in list(body.vertex_groups):
    if g.name == "Root":
        body.vertex_groups.remove(g)
box_uv(body, 2.0)
body.parent = rig
body.matrix_parent_inverse = Matrix.Identity(4)
if not any(m.type == "ARMATURE" for m in body.modifiers):
    mm = body.modifiers.new("Armature", "ARMATURE")
    mm.object = rig
body_bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())   # уже с головой (для пластин)


# ================================================================ пластины брони (отдельные объекты на костях)
def plate(name, bone, origin, ray, uax, su, sv, thick, n_u=9, n_v=7, gap=0.008, spikes=(), seed=0):
    ray = V(ray).normalized()
    ua = (V(uax) - ray * V(uax).dot(ray)).normalized()
    va = ray.cross(ua).normalized()
    outer, inner = {}, {}
    hit0 = body_bvh.ray_cast(V(origin), ray, 3.0)
    d0 = (hit0[0] - V(origin)).length if hit0[0] is not None else 0.5
    rnd = random.Random(seed)
    ph = V((rnd.uniform(0, 9), rnd.uniform(0, 9), rnd.uniform(0, 9)))
    for i in range(n_u):
        for j in range(n_v):
            s = -1 + 2 * i / (n_u - 1)
            t = -1 + 2 * j / (n_v - 1)
            x = s * math.sqrt(max(0.0, 1 - t * t / 2))
            y = t * math.sqrt(max(0.0, 1 - s * s / 2))
            r2 = x * x + y * y
            edge = max(abs(s), abs(t)) > 0.99
            k = 1 + (0.09 * noise.noise(V((x * 1.5, y * 1.5, 0)) + ph) if edge else 0.0)
            P0 = V(origin) + ua * x * su * k + va * y * sv * k
            loc, nrm, fi, dist = body_bvh.ray_cast(P0, ray, d0 + 0.10)
            if loc is None:                                      # обхватить конечность: ближайшая точка на глубине центра
                loc, nrm, fi, dist = body_bvh.find_nearest(P0 + ray * d0)
            th = thick * (0.45 + 0.55 * max(0.0, 1 - r2)) * (1 + 0.15 * noise.noise(P0 * 12 + ph))
            base_ = loc - ray * gap - ray * 0.004 * (1 - r2)
            inner[i, j] = base_
            outer[i, j] = base_ - ray * th
    bm = bmesh.new()
    vo = {k: bm.verts.new(p) for k, p in outer.items()}
    vi = {k: bm.verts.new(p) for k, p in inner.items()}
    for i in range(n_u - 1):
        for j in range(n_v - 1):
            bm.faces.new((vo[i, j], vo[i + 1, j], vo[i + 1, j + 1], vo[i, j + 1]))
            bm.faces.new((vi[i, j + 1], vi[i + 1, j + 1], vi[i + 1, j], vi[i, j]))
    ring = [(i, 0) for i in range(n_u - 1)] + [(n_u - 1, j) for j in range(n_v - 1)] + \
           [(i, n_v - 1) for i in range(n_u - 1, 0, -1)] + [(0, j) for j in range(n_v - 1, 0, -1)]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        bm.faces.new((vo[a], vi[a], vi[b], vo[b]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if e.is_manifold and e.calc_face_angle(0) > math.radians(50):
            e.smooth = False
    # шипы на пластине — ломаются вместе с ней
    for (s, t, L, r, lean) in spikes:
        i, j = int(round((s + 1) / 2 * (n_u - 1))), int(round((t + 1) / 2 * (n_v - 1)))
        p = outer[i, j]
        d = (-ray + V(lean)).normalized()
        sp = cyl_between(p + ray * 0.02, p + d * L, r, 7, 0.003)
        me = bpy.data.meshes.new("_t")
        sp.to_mesh(me)
        sp.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    c = sum((v.co for v in me.vertices), V()) / len(me.vertices)
    me.transform(Matrix.Translation(-c))
    me.materials.append(MATS[MI["Plate"]])
    for p in me.polygons:
        p.material_index = 0
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    box_uv(ob, 2.0)
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    bpy.context.view_layer.update()
    ob.matrix_world = Matrix.Translation(c)
    return ob


PLATES = [
    plate("Plate_ShoulderL", "ArmBig_Upper", (0.70, -0.12, 2.30), (-0.6, 0.15, -0.75), (0, 1, 0), 0.25, 0.22, 0.065,
          spikes=((0.3, 0.2, 0.17, 0.03, (0.3, 0.3, 0.5)), (-0.3, 0.3, 0.14, 0.027, (0.3, 0.4, 0.5)),
                  (0.0, 0.7, 0.11, 0.024, (0.2, 0.5, 0.6))), seed=1),
    plate("Plate_UpperArmL", "ArmBig_Upper", (1.0, -0.05, 1.66), (-1, 0.1, 0.0), (0, 0, 1), 0.17, 0.20, 0.05, seed=2),
    plate("Plate_ForeArmL_A", "ArmBig_Lower", (1.05, 0.0, 1.30), (-1, -0.1, 0.2), (0, 0.4, 1), 0.19, 0.20, 0.06,
          spikes=((0.2, 0.5, 0.11, 0.024, (0.4, 0.5, 0.2)),), seed=3),
    plate("Plate_ForeArmL_B", "ArmBig_Lower", (0.755, -0.75, 1.20), (-0.1, 1, 0.15), (0, 0.4, 1), 0.17, 0.19, 0.055,
          spikes=((0.0, 0.3, 0.10, 0.022, (0.3, -0.5, 0.1)),), seed=4),
    plate("Plate_ForeArmL_C", "ArmBig_Lower", (0.735, 0.50, 1.25), (0.1, -1, 0.2), (0, 0, 1), 0.16, 0.20, 0.05,
          seed=5),
    plate("Plate_HandL", "ArmBig_Hand", (0.73, -0.75, 0.80), (0, 1, 0.15), (0, 0, 1), 0.15, 0.15, 0.05,
          spikes=((0.0, -0.4, 0.07, 0.02, (0, -0.2, -0.5)), (-0.6, -0.3, 0.06, 0.018, (0.2, -0.2, -0.5)),
                  (0.6, -0.3, 0.06, 0.018, (-0.2, -0.2, -0.5))), seed=6),
    plate("Plate_BackL", "Chest", (0.22, 0.75, 1.88), (-0.25, -1, -0.1), (0, 0, 1), 0.20, 0.17, 0.055, seed=7),
    plate("Plate_BackR", "Chest", (-0.17, 0.75, 1.86), (0.25, -1, -0.1), (0, 0, 1), 0.15, 0.13, 0.04, seed=8),
    plate("Plate_BackLow", "Spine", (0.08, 0.8, 1.48), (-0.1, -1, 0), (0, 0, 1), 0.15, 0.17, 0.045, seed=9),
    plate("Plate_ShoulderR", "ArmThin_Shoulder", (-0.55, 0.0, 2.3), (0.5, 0, -0.85), (0, 1, 0), 0.11, 0.10, 0.03,
          seed=10),
]


# ================================================================ итоги и экспорт
zs = [v.co.z for v in body.data.vertices]
xs = [v.co.x for v in body.data.vertices]
ys = [v.co.y for v in body.data.vertices]
TRIS = tri_count(body)
PTRIS = sum(tri_count(p) for p in PLATES)
pz = max((p.matrix_world @ v.co).z for p in PLATES for v in p.data.vertices)
print("TRIS body", TRIS, "plates", PTRIS, "total", TRIS + PTRIS)
print("Z", round(min(zs), 3), round(max(zs), 3), "plates top", round(pz, 3), "X", round(min(xs), 3), round(max(xs), 3),
      "Y", round(min(ys), 3), round(max(ys), 3))
print("MATS", [m.name for m in body.data.materials], "TEXT", TEXT_OK)
print("BONES", len(arm_data.bones), [b.name for b in arm_data.bones])
print("PLATES", [(p.name, p.parent_bone, tri_count(p)) for p in PLATES])
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Regulator.blend"))

if "noexport" not in ARGS:
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, "Regulator.fbx")
    for o in sc.objects:
        o.select_set(o in [rig, body] + PLATES)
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
    exec(open(os.path.join(HERE, "render_regulator.py"), encoding="utf-8").read())
