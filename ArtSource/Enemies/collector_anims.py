# Анимации «Сборщика». Запуск: blender -b Collector.blend --python collector_anims.py [-- norender] [-- noexport] [-- only A,B]
# Поза задаётся параметрами (таз, позвоночник, голова, цели запястий и лодыжек) — ноги и руки решаются
# двухзвенным IK. Параметры — дорожки ключей по кадрам (30 fps) с выбором сглаживания на каждом отрезке.
# Корень на месте: таз смещается только внутри клипа; ходьба — «на месте» (стопы скользят назад).
import bpy, math, os, sys
from mathutils import Matrix, Vector, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "Enemies", "Collector")
RENDER_DIR = os.path.join(HERE, "renders")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FPS = 30

sc = bpy.context.scene
sc.render.fps = FPS
rig = bpy.data.objects["Armature"]
body = bpy.data.objects["Collector"]
for pb in rig.pose.bones:
    pb.rotation_mode = "QUATERNION"
PB = rig.pose.bones
upd = bpy.context.view_layer.update
V = Vector

# ================================================================ примитивы позы


def reset():
    for pb in PB:
        pb.matrix_basis = Matrix.Identity(4)
    upd()


def rot(name, axis, deg):
    if abs(deg) < 1e-6:
        return
    pb = PB[name]
    M = pb.matrix.copy()
    piv = M.translation.copy()
    pb.matrix = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-piv) @ M
    upd()


def basis(d, up):
    x = V(d).normalized()
    z = V(up) - x * V(up).dot(x)
    if z.length < 1e-6:
        z = x.orthogonal()
    z.normalize()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed()


def orient(name, d1, up1, d0, up0):
    """Повернуть кость так, чтобы её направление d0/опорный вектор up0 (в покое, мир) стали d1/up1."""
    pb = PB[name]
    Rm = basis(d1, up1) @ basis(d0, up0).transposed()
    M = (Rm @ pb.bone.matrix_local.to_3x3()).to_4x4()
    M.translation = pb.head.copy()
    pb.matrix = M
    upd()


def rest_dir(name):
    b = PB[name].bone
    return (b.tail_local - b.head_local).normalized()


def two_bone(root, L1, L2, target, pole):
    """Точка локтя/колена: плоскость через pole, длины L1, L2. Возвращает (E, достижимая цель)."""
    T = V(target)
    d = T - root
    dist = min(d.length, (L1 + L2) * 0.999)
    u = d.normalized()
    T = root + u * dist
    n = V(pole) - u * V(pole).dot(u)
    n.normalize()
    a = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(L1 * L1 - a * a, 0.0))
    return root + u * a + n * h, T


def arm_ik(S, wrist, pole, hand=None):
    sx = 1 if S == "Left" else -1
    up, lo = PB[S + "Arm"], PB[S + "ForeArm"]
    Sh = up.head.copy()
    E, W = two_bone(Sh, up.bone.length, lo.bone.length, wrist, pole)
    pole_v = (E - (Sh + W) / 2)
    if pole_v.length < 1e-4:
        pole_v = V(pole)
    d0 = V((sx, 0, 0))
    orient(S + "Arm", E - Sh, pole_v, d0, V((0, 1, 0)))
    orient(S + "ForeArm", W - E, pole_v, d0, V((0, 1, 0)))
    if hand:  # (направление кисти, нормаль ладони) в мире
        orient(S + "Hand", hand[0], hand[1], d0, V((0, 0, -1)))


def leg_ik(S, ankle, knee_dir=(0, -1, 0), pitch=0.0, yaw=0.0, toe=0.0):
    up, lo = PB[S + "UpLeg"], PB[S + "Leg"]
    H = up.head.copy()
    K, A = two_bone(H, up.bone.length, lo.bone.length, ankle, knee_dir)
    pole_v = K - (H + A) / 2
    if pole_v.length < 1e-4:
        pole_v = V(knee_dir)
    orient(S + "UpLeg", K - H, pole_v, V((0, 0, -1)), V((0, -1, 0)))
    orient(S + "Leg", A - K, pole_v, V((0, 0, -1)), V((0, -1, 0)))
    fb = PB[S + "Foot"]
    Rm = (Matrix.Rotation(math.radians(yaw), 3, "Z") @ Matrix.Rotation(math.radians(pitch), 3, "X"))
    M = (Rm @ fb.bone.matrix_local.to_3x3()).to_4x4()
    M.translation = fb.head.copy()
    fb.matrix = M
    upd()
    if toe:
        rot(S + "ToeBase", "X", toe)


HIPS0 = PB["Hips"].bone.head_local.copy()


def set_hips(off, pitch, roll, yaw):
    pb = PB["Hips"]
    Rm = (Matrix.Rotation(math.radians(yaw), 3, "Z") @ Matrix.Rotation(math.radians(roll), 3, "Y")
          @ Matrix.Rotation(math.radians(pitch), 3, "X"))
    M = (Rm @ pb.bone.matrix_local.to_3x3()).to_4x4()
    M.translation = HIPS0 + V(off)
    pb.matrix = M
    upd()


# ================================================================ дорожки ключей
EASE = {
    "io": lambda t: t * t * (3 - 2 * t),
    "i": lambda t: t * t * t,                 # разгон к ключу (удар)
    "o": lambda t: 1 - (1 - t) ** 3,          # торможение после
    "l": lambda t: t,
    "s": lambda t: 0.0 if t < 1 else 1.0,     # ступенька
}


def lerp(a, b, t):
    if isinstance(a, (tuple, list)):
        return V(a).lerp(V(b), t)
    if isinstance(a, Vector):
        return a.lerp(V(b), t)
    return a + (b - a) * t


def track(keys, f):
    """keys: [(кадр, значение[, сглаживание отрезка, ведущего к этому ключу])]."""
    if f <= keys[0][0]:
        return keys[0][1]
    for k0, k1 in zip(keys[:-1], keys[1:]):
        if f <= k1[0]:
            t = (f - k0[0]) / max(k1[0] - k0[0], 1e-6)
            e = EASE[k1[2] if len(k1) > 2 else "io"](t)
            return lerp(k0[1], k1[1], e)
    return keys[-1][1]


# ================================================================ базовая стойка
SHL, SHR = PB["LeftArm"].bone.head_local.copy(), PB["RightArm"].bone.head_local.copy()
AZ = PB["LeftFoot"].bone.head_local.z      # высота лодыжки при плоской стопе


def stance():
    return dict(
        hip=V((0, 0.0, -0.06)), hp=12.0, hr=0.0, hy=0.0,
        sp=7.0, sr=0.0, sy=0.0,                                  # позвоночник: наклон/крен/поворот (сумма)
        np=-12.0, ny=0.0, hdp=-6.0, hdy=0.0, hdr=0.0,            # шея и голова
        shL=0.0, shR=0.0,                                        # пожатие плеч (ключицы), град
        fL=V((0.19, -0.07, AZ)), fR=V((-0.20, 0.07, AZ)),        # лодыжки (мир)
        fpL=0.0, fpR=0.0, fyL=10.0, fyR=-12.0, tL=0.0, tR=0.0,  # наклон/разворот стоп, пальцы
        kL=V((0.25, -1, 0)), kR=V((-0.25, -1, 0)),               # куда смотрят колени
        # запястья: относительно плечевого сустава (s) либо в мире (w)
        wL=("s", V((0.07, -0.10, -0.55))), wR=("s", V((-0.10, -0.12, -0.66))),
        pL=V((0.5, 1, -0.1)), pR=V((-0.5, 1, -0.1)),            # куда смотрят локти
        hL=None, hR=None,                                        # (направление кисти, нормаль ладони) или None
    )


def apply(st):
    reset()
    set_hips(st["hip"], st["hp"], st["hr"], st["hy"])
    for bn, k in (("Spine", 0.3), ("Chest", 0.35), ("UpperChest", 0.35)):
        rot(bn, "X", st["sp"] * k)
        rot(bn, "Y", st["sr"] * k)
        rot(bn, "Z", st["sy"] * k)
    rot("Neck", "X", st["np"])
    rot("Neck", "Z", st["ny"] * 0.5)
    rot("Head", "X", st["hdp"])
    rot("Head", "Z", st["hdy"] + st["ny"] * 0.5)
    rot("Head", "Y", st["hdr"])
    for S, s in (("Left", 1), ("Right", -1)):
        rot(S + "Shoulder", "Y", -st["sh" + S[0]] * s)
    for S in ("Left", "Right"):
        c = S[0]
        leg_ik(S, st["f" + c], st["k" + c], st["fp" + c], st["fy" + c], st["t" + c])
    for S in ("Left", "Right"):
        c = S[0]
        tgt = resolve_w(S, st["w" + c])
        arm_ik(S, tgt, st["p" + c], st["h" + c])


def make_clip(keys_or_fn, length):
    """keys: {параметр: [(кадр, значение, сглаживание)...]} -> функция позы по кадру."""
    def fn(f):
        st = stance()
        if callable(keys_or_fn):
            keys_or_fn(st, f)
        else:
            for k, ks in keys_or_fn.items():
                if k in ("wL", "wR"):
                    st[k] = wtrack(ks, f)
                else:
                    st[k] = track(ks, f)
        return st
    return fn



def wtrack(keys, f):
    """Цель запястья: ключи в разных пространствах (s — от плеча, w — мир) смешиваются после позы торса."""
    if f <= keys[0][0]:
        return keys[0][1]
    for k0, k1 in zip(keys[:-1], keys[1:]):
        if f <= k1[0]:
            t = (f - k0[0]) / max(k1[0] - k0[0], 1e-6)
            return ("mix", k0[1], k1[1], EASE[k1[2] if len(k1) > 2 else "io"](t))
    return keys[-1][1]


def resolve_w(S, spec):
    if spec[0] == "mix":
        return resolve_w(S, spec[1]).lerp(resolve_w(S, spec[2]), spec[3])
    return (PB[S + "Arm"].head + V(spec[1])) if spec[0] == "s" else V(spec[1])

def W(x, y, z):
    return ("w", V((x, y, z)))


def Sv(x, y, z):
    return ("s", V((x, y, z)))


# ================================================================ клипы
CLIPS = []          # (имя, функция кадра -> состояние, длина в кадрах, петля)
EVENTS = {}         # имя -> [(метка, кадр)]


# ---------------- Idle: тяжёлое дыхание (3.0 с, петля)
def idle_fn(st, f, n=90):
    b = 0.5 - 0.5 * math.cos(2 * math.pi * f / n * 2)       # два вдоха за цикл — тяжёлое, частое дыхание
    w = 2 * math.pi * f / n
    st["sp"] += -3.0 * b
    st["hip"] = st["hip"] + V((0, 0, 0.008 * b))
    st["shL"] += 4 * b
    st["shR"] += 3 * b
    st["np"] += 2.5 * b
    st["hdp"] += -3 * b + 1.5 * math.sin(w * 3)
    st["hdy"] += 4 * math.sin(w)                          # водит рылом
    st["hr"] += 1.2 * math.sin(w)
    st["wL"] = ("s", st["wL"][1] + V((0.01 * math.sin(w), 0.015 * math.sin(w + 1), 0.01 * b)))
    st["wR"] = ("s", st["wR"][1] + V((0.008 * math.sin(w + 0.6), 0.02 * math.sin(w + 1.6), 0.006 * b)))


CLIPS.append(("Idle", make_clip(idle_fn, 90), 90, True))

# ---------------- Walk: тяжёлый косолапый шаг (1.333 с, петля, на месте)
WALK_N = 40
STRIDE = 0.56
DUTY = 0.62


def foot_cycle(ph):
    """ph 0..1: 0 — касание пяткой. Возвращает (смещение по Y, подъём, наклон стопы)."""
    ph %= 1.0
    if ph < DUTY:
        s = ph / DUTY
        y = -STRIDE / 2 + STRIDE * s
        pitch = -12 * max(0.0, 1 - s / 0.15)                 # после касания пяткой стопа опускается
        pitch += 22 * max(0.0, (s - 0.8) / 0.2)               # отрыв пятки
        return y, 0.0, pitch
    s = (ph - DUTY) / (1 - DUTY)
    # перенос: кривая Эрмита со скоростью опоры на обоих концах — без излома скорости стопы на отрыве и касании
    m = STRIDE / DUTY * (1 - DUTY)
    y = ((2 * s ** 3 - 3 * s * s + 1) * (STRIDE / 2) + (s ** 3 - 2 * s * s + s) * m
         + (-2 * s ** 3 + 3 * s * s) * (-STRIDE / 2) + (s ** 3 - s * s) * m)
    lift = 0.12 * math.sin(math.pi * s) ** 1.5           # плавно отрывается и плавно ставится (без «удара» колена)
    pitch = 22 * (1 - s) - 12 * s
    return y, lift, pitch


def walk_fn(st, f, n=WALK_N):
    ph = f / n
    w = 2 * math.pi * ph
    for c, sx, off in (("L", 1, 0.0), ("R", -1, 0.5)):
        y, lift, pitch = foot_cycle(ph + off)
        st["f" + c] = V((sx * 0.20, y, AZ + lift))
        st["fp" + c] = pitch
        st["fy" + c] = sx * 12
    # таз: ниже всего в момент касания пяткой (двойная опора), выше всего в середине опоры; качание к опорной ноге.
    # (Раньше фаза была обратной: при касании нога не дотягивалась, IK упирался в предел и колено дёргалось.)
    st["hip"] = V((0.045 * math.cos(w), 0.0, -0.092 - 0.022 * math.cos(2 * w)))
    st["hr"] = -5 * math.cos(w)
    st["hy"] = 7 * math.sin(w)
    st["hp"] = 15
    st["sp"] = 9 + 2 * math.cos(2 * w)
    st["sy"] = -11 * math.sin(w)
    st["sr"] = 5 * math.cos(w)
    st["np"] = -14
    st["ny"] = 4 * math.sin(w)
    st["hdr"] = -3 * math.cos(w)
    st["hdp"] = -5 + 2 * math.cos(2 * w)
    # руки: живая машет против ноги, механическая тяжело раскачивается с запаздыванием
    sL = math.sin(w - 0.3)
    sR = math.sin(w + math.pi - 0.6)
    st["wL"] = ("s", V((0.08, -0.10 - 0.20 * sL, -0.52 + 0.06 * max(sL, 0))))
    st["wR"] = ("s", V((-0.13, -0.12 - 0.13 * sR, -0.64 + 0.04 * max(sR, 0))))
    st["shL"] = 3 * sL
    st["shR"] = -2 + 2 * sR


CLIPS.append(("Walk", make_clip(walk_fn, WALK_N), WALK_N, True))

# общие позы для атак
PL_FWD = V((0.19, -0.20, AZ))       # левая нога выставлена вперёд
PR_BACK = V((-0.22, 0.14, AZ))

# ---------------- Overhead: медленный замах механической рукой и тяжёлый удар сверху
OV_PEAK, OV_HIT = 26, 38
CLIPS.append(("Overhead", make_clip({
    "hip": [(0, V((0, 0, -0.06))), (10, V((0.03, 0.05, -0.09))), (OV_PEAK, V((0.04, 0.08, -0.05))),
            (32, V((0.04, 0.09, -0.05))), (OV_HIT, V((-0.02, -0.12, -0.16)), "i"), (44, V((-0.02, -0.14, -0.19)), "o"),
            (52, V((-0.02, -0.13, -0.18))), (66, V((0, 0, -0.06)))],
    "hp": [(0, 12), (10, 6), (OV_PEAK, -2), (32, -4), (OV_HIT, 32, "i"), (44, 40, "o"), (52, 38), (66, 12)],
    "hy": [(0, 0), (OV_PEAK, 14), (32, 16), (OV_HIT, -10, "i"), (52, -8), (66, 0)],
    "hr": [(0, 0), (OV_PEAK, 4), (OV_HIT, -3, "i"), (66, 0)],
    "sp": [(0, 7), (OV_PEAK, -16), (32, -19), (OV_HIT, 22, "i"), (44, 28, "o"), (52, 26), (66, 7)],
    "sy": [(0, 0), (OV_PEAK, 20), (32, 22), (OV_HIT, -14, "i"), (52, -10), (66, 0)],
    "sr": [(0, 0), (OV_PEAK, 10), (32, 11), (OV_HIT, -6, "i"), (66, 0)],
    "np": [(0, -12), (OV_PEAK, 6), (OV_HIT, -30, "i"), (52, -28), (66, -12)],
    "hdp": [(0, -6), (OV_PEAK, -8), (OV_HIT, -12, "i"), (66, -6)],
    "shR": [(0, 0), (OV_PEAK, 16), (OV_HIT, -6, "i"), (66, 0)],
    "fL": [(0, V((0.19, -0.07, AZ))), (8, V((0.21, -0.22, AZ))), (66, V((0.21, -0.22, AZ)))],
    "fR": [(0, V((-0.20, 0.07, AZ))), (66, V((-0.22, 0.12, AZ)))],
    # механическая рука: над головой за спиной -> вниз перед собой
    "wR": [(0, Sv(-0.10, -0.12, -0.66)), (10, Sv(-0.20, 0.05, -0.30)), (OV_PEAK, Sv(0.02, 0.20, 0.50)),
           (32, Sv(0.04, 0.22, 0.52)), (OV_HIT, Sv(0.16, -0.58, -0.30), "i"), (44, Sv(0.17, -0.50, -0.55), "o"),
           (52, Sv(0.15, -0.48, -0.55)), (66, Sv(-0.10, -0.12, -0.66))],
    "pR": [(0, V((-0.5, 1, -0.1))), (10, V((-1, 0.4, -0.3))), (OV_PEAK, V((-1, 0.0, 0.6))), (OV_HIT, V((-1, 0.6, 0.4)), "i"),
           (52, V((-0.6, 1, 0.2))), (66, V((-0.5, 1, -0.1)))],
    "wL": [(0, Sv(0.07, -0.10, -0.55)), (OV_PEAK, Sv(0.22, -0.32, -0.22)), (OV_HIT, Sv(0.25, 0.05, -0.45), "i"),
           (66, Sv(0.07, -0.10, -0.55))],
    "pL": [(0, V((0.5, 1, -0.1))), (OV_PEAK, V((0.6, 0.3, -1))), (OV_HIT, V((0.6, 1, 0))), (66, V((0.5, 1, -0.1)))],
}, 66), 66, False))
EVENTS["Overhead"] = [("windup_peak", OV_PEAK), ("hit", OV_HIT), ("recover", 52)]

# ---------------- Shoulder: короткий шаг правой ногой и удар правым (бронированным) плечом
SB_HIT = 17
CLIPS.append(("Shoulder", make_clip({
    "hip": [(0, V((0, 0, -0.06))), (9, V((0.03, 0.06, -0.12))), (SB_HIT, V((-0.03, -0.30, -0.11)), "i"),
            (22, V((-0.03, -0.32, -0.12)), "o"), (34, V((0, -0.06, -0.07))), (42, V((0, 0, -0.06)))],
    "hp": [(0, 12), (9, 18), (SB_HIT, 22, "i"), (24, 20), (42, 12)],
    "hy": [(0, 0), (9, -16), (SB_HIT, 34, "i"), (24, 30), (42, 0)],
    "hr": [(0, 0), (9, 5), (SB_HIT, -6, "i"), (42, 0)],
    "sp": [(0, 7), (9, 12), (SB_HIT, 10, "i"), (42, 7)],
    "sy": [(0, 0), (9, -18), (SB_HIT, 22, "i"), (24, 20), (42, 0)],
    "sr": [(0, 0), (9, 6), (SB_HIT, -10, "i"), (24, -8), (42, 0)],
    "np": [(0, -12), (9, -18), (SB_HIT, -14), (42, -12)],
    "hdy": [(0, 0), (9, 12), (SB_HIT, -26, "i"), (24, -22), (42, 0)],
    "shR": [(0, 0), (9, 10), (SB_HIT, 14, "i"), (24, 12), (42, 0)],
    "fR": [(0, V((-0.20, 0.07, AZ))), (6, V((-0.20, 0.07, AZ))), (12, V((-0.18, -0.20, AZ + 0.10))),
           (SB_HIT, V((-0.17, -0.46, AZ)), "o"), (26, V((-0.17, -0.46, AZ))), (32, V((-0.19, -0.18, AZ + 0.07))),
           (38, V((-0.20, 0.07, AZ)), "o"), (42, V((-0.20, 0.07, AZ)))],
    "fpR": [(0, 0), (10, 15), (14, -10), (SB_HIT, 0), (30, 10), (36, -6), (40, 0)],
    "fL": [(0, V((0.19, -0.07, AZ))), (42, V((0.19, -0.07, AZ)))],
    "fpL": [(0, 0), (SB_HIT, 18), (26, 16), (38, 0)],
    "wR": [(0, Sv(-0.10, -0.12, -0.66)), (9, Sv(-0.02, -0.18, -0.50)), (SB_HIT, Sv(0.10, -0.20, -0.48), "i"),
           (26, Sv(0.08, -0.20, -0.50)), (42, Sv(-0.10, -0.12, -0.66))],
    "pR": [(0, V((-0.5, 1, -0.1))), (9, V((-1, 0.6, -0.4))), (SB_HIT, V((-1, 0.2, -0.3))), (42, V((-0.5, 1, -0.1)))],
    "wL": [(0, Sv(0.07, -0.10, -0.55)), (9, Sv(0.15, -0.20, -0.40)), (SB_HIT, Sv(0.10, 0.28, -0.42), "i"),
           (26, Sv(0.10, 0.25, -0.45)), (42, Sv(0.07, -0.10, -0.55))],
}, 42), 42, False))
EVENTS["Shoulder"] = [("windup_peak", 9), ("hit", SB_HIT), ("recover", 26)]

# ---------------- GrabHold-поза (общая для захвата/удержания/броска/срыва)
HOLD_Y, HOLD_Z, HOLD_X = -0.60, 1.22, 0.135
HOLD = dict(
    hip=V((0, -0.06, -0.10)), hp=20.0, sp=10.0, np=-24.0, hdp=-8.0,
    fL=V((0.21, -0.16, AZ)), fR=V((-0.22, 0.12, AZ)), fyL=12.0, fyR=-14.0,
    wL=W(HOLD_X, HOLD_Y, HOLD_Z), wR=W(-HOLD_X - 0.02, HOLD_Y, HOLD_Z + 0.02),
    pL=V((0.6, 0.3, -1)), pR=V((-0.6, 0.3, -1)),
)


def hk(name, f, val=None, ease="io"):
    return (f, HOLD[name] if val is None else val, ease)


GR_HIT = 17
CLIPS.append(("GrabReach", make_clip({
    "hip": [(0, V((0, 0, -0.06))), (8, V((0, 0.06, -0.13))), (GR_HIT, V((0, -0.24, -0.15)), "i"), (21, V((0, -0.26, -0.15)), "o"),
            hk("hip", 36)],
    "hp": [(0, 12), (8, 20), (GR_HIT, 28, "i"), (22, 28), hk("hp", 36)],
    "sp": [(0, 7), (8, 4), (GR_HIT, 14, "i"), hk("sp", 36)],
    "np": [(0, -12), (8, -20), (GR_HIT, -28), hk("np", 36)],
    "hdp": [(0, -6), (8, -10), (GR_HIT, -6), hk("hdp", 36)],
    "shL": [(0, 0), (8, 12), (GR_HIT, 6), (36, 0)],
    "shR": [(0, 0), (8, 12), (GR_HIT, 6), (36, 0)],
    "fL": [(0, V((0.19, -0.07, AZ))), (6, V((0.19, -0.07, AZ))), (11, V((0.20, -0.25, AZ + 0.09))),
           (GR_HIT, V((0.21, -0.40, AZ)), "o"), (24, V((0.21, -0.40, AZ))), (30, V((0.21, -0.25, AZ + 0.05))), hk("fL", 36)],
    "fpL": [(0, 0), (9, 14), (13, -10), (GR_HIT, 0), (26, 6), (30, -4), (36, 0)],
    "fR": [(0, V((-0.20, 0.07, AZ))), (GR_HIT, V((-0.22, 0.10, AZ))), hk("fR", 36)],
    "fpR": [(0, 0), (GR_HIT, 22), (26, 18), (36, 0)],
    "fyL": [(0, 10.0), hk("fyL", 36)], "fyR": [(0, -12.0), hk("fyR", 36)],
    "wL": [(0, Sv(0.07, -0.10, -0.55)), (8, Sv(0.38, -0.28, -0.12)), (14, Sv(0.15, -0.58, -0.05), "o"),
           (GR_HIT, W(HOLD_X - 0.01, HOLD_Y - 0.18, HOLD_Z - 0.05), "i"), (24, W(HOLD_X, HOLD_Y - 0.12, HOLD_Z - 0.04)),
           hk("wL", 36)],
    "wR": [(0, Sv(-0.10, -0.12, -0.66)), (8, Sv(-0.42, -0.28, -0.14)), (14, Sv(-0.17, -0.60, -0.05), "o"),
           (GR_HIT, W(-HOLD_X - 0.01, HOLD_Y - 0.18, HOLD_Z - 0.03), "i"), (24, W(-HOLD_X - 0.02, HOLD_Y - 0.12, HOLD_Z - 0.02)),
           hk("wR", 36)],
    "pL": [(0, V((0.5, 1, -0.1))), (8, V((1, 0.6, -0.3))), (GR_HIT, V((0.7, 0.3, -1))), hk("pL", 36)],
    "pR": [(0, V((-0.5, 1, -0.1))), (8, V((-1, 0.6, -0.3))), (GR_HIT, V((-0.7, 0.3, -1))), hk("pR", 36)],
}, 36), 36, False))
EVENTS["GrabReach"] = [("windup_peak", 8), ("grab", GR_HIT), ("hold_pose", 36)]


# ---------------- GrabHold: удержание и сдавливание жертвы перед грудью (1.6 с, петля)
def hold_fn(st, f, n=48):
    st.update({k: (v.copy() if isinstance(v, Vector) else v) for k, v in HOLD.items()})
    w = 2 * math.pi * f / n
    sq = 0.5 - 0.5 * math.cos(2 * w)                # два сжатия за цикл
    sq = sq ** 1.5
    st["wL"] = W(HOLD_X - 0.035 * sq, HOLD_Y + 0.01 * math.sin(w), HOLD_Z + 0.015 * sq)
    st["wR"] = W(-HOLD_X - 0.02 + 0.03 * sq, HOLD_Y + 0.01 * math.sin(w + 1), HOLD_Z + 0.02 + 0.012 * sq)
    st["sp"] += 3 * sq
    st["shL"] += 7 * sq
    st["shR"] += 7 * sq
    st["np"] += -4 * sq
    st["hdp"] += -6 * sq + 2 * math.sin(3 * w)
    st["hdy"] = 6 * math.sin(w) + 3 * math.sin(5 * w)      # трясёт головой, рычит
    st["hdr"] = 4 * math.sin(2 * w + 0.5)
    st["hip"] = st["hip"] + V((0.01 * math.sin(w), 0, -0.012 * sq))
    st["sy"] = 4 * math.sin(w)


CLIPS.append(("GrabHold", make_clip(hold_fn, 48), 48, True))

# ---------------- Throw: поднимает жертву, разворачивается и швыряет вперёд
TH_REL = 22
CLIPS.append(("Throw", make_clip({
    "hip": [hk("hip", 0), (12, V((0.03, 0.10, -0.08))), (TH_REL, V((-0.02, -0.22, -0.13)), "i"), (28, V((-0.02, -0.26, -0.16)), "o"),
            (45, V((0, 0, -0.06)))],
    "hp": [hk("hp", 0), (12, 2), (TH_REL, 26, "i"), (28, 30), (45, 12)],
    "hy": [(0, 0), (12, -18), (TH_REL, 16, "i"), (28, 18), (45, 0)],
    "sp": [hk("sp", 0), (12, -14), (TH_REL, 18, "i"), (28, 22), (45, 7)],
    "sy": [(0, 0), (12, -20), (TH_REL, 16, "i"), (28, 18), (45, 0)],
    "np": [hk("np", 0), (12, -2), (TH_REL, -26), (45, -12)],
    "hdp": [hk("hdp", 0), (12, -14), (TH_REL, -2), (45, -6)],
    "shL": [(0, 0), (12, 16), (TH_REL, 4), (45, 0)],
    "shR": [(0, 0), (12, 16), (TH_REL, 4), (45, 0)],
    "fL": [hk("fL", 0), (TH_REL, V((0.21, -0.22, AZ))), (45, V((0.19, -0.07, AZ)))],
    "fR": [hk("fR", 0), (45, V((-0.20, 0.07, AZ)))],
    "fpR": [(0, 0), (TH_REL, 20), (30, 18), (42, 0)],
    "fyL": [hk("fyL", 0), (45, 10.0)], "fyR": [hk("fyR", 0), (45, -12.0)],
    "wL": [hk("wL", 0), (12, W(0.12, -0.38, 1.62)), (TH_REL, W(0.16, -0.88, 1.38), "i"), (28, W(0.28, -0.74, 0.95), "o"),
           (45, Sv(0.07, -0.10, -0.55))],
    "wR": [hk("wR", 0), (12, W(-0.14, -0.38, 1.64)), (TH_REL, W(-0.18, -0.90, 1.40), "i"), (28, W(-0.32, -0.76, 0.92), "o"),
           (45, Sv(-0.10, -0.12, -0.66))],
    "pL": [hk("pL", 0), (12, V((0.8, 0.2, -0.6))), (TH_REL, V((0.6, 0.6, -0.6))), (45, V((0.5, 1, -0.1)))],
    "pR": [hk("pR", 0), (12, V((-0.8, 0.2, -0.6))), (TH_REL, V((-0.6, 0.6, -0.6))), (45, V((-0.5, 1, -0.1)))],
}, 45), 45, False))
EVENTS["Throw"] = [("lift_peak", 12), ("release", TH_REL), ("recover", 30)]

# ---------------- GrabBreak: жертва вырвалась — руки разбрасывает, пятится назад
CLIPS.append(("GrabBreak", make_clip({
    "hip": [hk("hip", 0), (5, V((0, 0.06, -0.08)), "o"), (13, V((0.02, 0.26, -0.14))), (20, V((0.02, 0.22, -0.10))),
            (36, V((0, 0, -0.06)))],
    "hp": [hk("hp", 0), (5, 4, "o"), (13, -2), (22, 8), (36, 12)],
    "hr": [(0, 0), (8, 6), (16, -4), (36, 0)],
    "sp": [hk("sp", 0), (5, -14, "o"), (13, -8), (24, 6), (36, 7)],
    "sr": [(0, 0), (6, 8), (16, -6), (36, 0)],
    "np": [hk("np", 0), (5, 4, "o"), (16, -16), (36, -12)],
    "hdp": [hk("hdp", 0), (5, -18, "o"), (16, -4), (36, -6)],
    "hdy": [(0, 0), (6, 14), (14, -10), (36, 0)],
    "shL": [(0, 0), (5, 14), (20, 0)], "shR": [(0, 0), (5, 14), (20, 0)],
    "fL": [hk("fL", 0), (14, V((0.21, -0.12, AZ))), (36, V((0.19, -0.07, AZ)))],
    "fR": [hk("fR", 0), (4, V((-0.22, 0.12, AZ))), (9, V((-0.23, 0.30, AZ + 0.08))), (13, V((-0.24, 0.42, AZ)), "o"),
           (24, V((-0.24, 0.42, AZ))), (30, V((-0.22, 0.22, AZ + 0.06))), (36, V((-0.20, 0.07, AZ)), "o")],
    "fpR": [(0, 0), (7, -12), (13, 0), (28, 10), (34, -4), (36, 0)],
    "fpL": [(0, 0), (12, 16), (20, 10), (30, 0)],
    "fyL": [hk("fyL", 0), (36, 10.0)], "fyR": [hk("fyR", 0), (36, -12.0)],
    "wL": [hk("wL", 0), (5, Sv(0.45, -0.25, -0.10), "o"), (14, Sv(0.30, 0.05, -0.40)), (36, Sv(0.07, -0.10, -0.55))],
    "wR": [hk("wR", 0), (5, Sv(-0.50, -0.25, -0.15), "o"), (14, Sv(-0.30, 0.02, -0.52)), (36, Sv(-0.10, -0.12, -0.66))],
    "pL": [hk("pL", 0), (5, V((0.6, 1, 0))), (36, V((0.5, 1, -0.1)))],
    "pR": [hk("pR", 0), (5, V((-0.6, 1, 0))), (36, V((-0.5, 1, -0.1)))],
}, 36), 36, False))
EVENTS["GrabBreak"] = [("break", 0), ("arms_flung", 5), ("recover", 24)]

# ---------------- Hit: короткое вздрагивание
CLIPS.append(("Hit", make_clip({
    "hip": [(0, V((0, 0, -0.06))), (3, V((0.01, 0.07, -0.08)), "o"), (15, V((0, 0, -0.06)))],
    "hp": [(0, 12), (3, 4, "o"), (15, 12)],
    "sp": [(0, 7), (3, -9, "o"), (15, 7)],
    "sy": [(0, 0), (3, 9, "o"), (15, 0)],
    "np": [(0, -12), (3, -2, "o"), (15, -12)],
    "hdp": [(0, -6), (3, -16, "o"), (15, -6)],
    "hdy": [(0, 0), (3, -10, "o"), (15, 0)],
    "shL": [(0, 0), (3, 10, "o"), (15, 0)], "shR": [(0, 0), (3, 8, "o"), (15, 0)],
    "wL": [(0, Sv(0.07, -0.10, -0.55)), (3, Sv(0.16, -0.18, -0.45), "o"), (15, Sv(0.07, -0.10, -0.55))],
    "wR": [(0, Sv(-0.10, -0.12, -0.66)), (3, Sv(-0.16, -0.05, -0.62), "o"), (15, Sv(-0.10, -0.12, -0.66))],
}, 15), 15, False))
EVENTS["Hit"] = [("flinch_peak", 3)]

# ---------------- Death: шатается, падает на колени, валится лицом вперёд
DE_KNEE, DE_FALL, DE_N = 24, 46, 78
KNEEL_HIP = V((0, 0.02, -0.47))
CLIPS.append(("Death", make_clip({
    "hip": [(0, V((0, 0, -0.06))), (6, V((0.02, 0.10, -0.09)), "o"), (14, V((0.0, 0.06, -0.18))),
            (DE_KNEE, KNEEL_HIP, "i"), (27, KNEEL_HIP + V((0, 0, 0.02)), "o"), (34, KNEEL_HIP + V((0, 0.04, 0.0))),
            (DE_FALL, V((0, -0.05, -0.74)), "i"), (49, V((0, -0.05, -0.72)), "o"), (53, V((0, -0.05, -0.745))), (DE_N, V((0, -0.05, -0.745)))],
    "hp": [(0, 12), (6, 0, "o"), (14, 10), (DE_KNEE, 14, "i"), (34, 6), (DE_FALL, 84, "i"), (49, 81, "o"), (53, 85), (DE_N, 85)],
    "hr": [(0, 0), (14, -4), (34, 5), (DE_FALL, 8, "i"), (DE_N, 8)],
    "hy": [(0, 0), (14, 6), (34, -4), (DE_FALL, -12, "i"), (DE_N, -12)],
    "sp": [(0, 7), (6, -12, "o"), (14, 6), (DE_KNEE, 20), (34, 26), (DE_FALL, 4, "i"), (49, 8, "o"), (53, 3), (DE_N, 3)],
    "sr": [(0, 0), (14, 6), (34, -8), (DE_FALL, 6), (DE_N, 6)],
    "np": [(0, -12), (6, 2, "o"), (14, -4), (DE_KNEE, 20), (34, 26), (DE_FALL, -14, "i"), (53, -18), (DE_N, -18)],
    "hdp": [(0, -6), (6, -18, "o"), (DE_KNEE, 10), (34, 18), (DE_FALL, -20, "i"), (DE_N, -20)],
    "hdy": [(0, 0), (34, 10), (DE_FALL, 55, "i"), (53, 60), (DE_N, 60)],
    "hdr": [(0, 0), (DE_FALL, -20, "i"), (DE_N, -25)],
    "fL": [(0, V((0.19, -0.07, AZ))), (14, V((0.20, -0.05, AZ))), (DE_KNEE, V((0.21, 0.36, 0.07)), "i"),
           (34, V((0.21, 0.38, 0.07))), (DE_FALL, V((0.24, 0.72, 0.075)), "i"), (DE_N, V((0.24, 0.72, 0.075)))],
    "fR": [(0, V((-0.20, 0.07, AZ))), (8, V((-0.21, 0.16, AZ))), (DE_KNEE, V((-0.21, 0.40, 0.07)), "i"),
           (34, V((-0.21, 0.42, 0.07))), (DE_FALL, V((-0.26, 0.76, 0.075)), "i"), (DE_N, V((-0.26, 0.76, 0.075)))],
    "fpL": [(0, 0), (14, 6), (DE_KNEE, 150, "i"), (DE_FALL, 175), (DE_N, 175)],
    "fpR": [(0, 0), (14, 8), (DE_KNEE, 150, "i"), (DE_FALL, 175), (DE_N, 175)],
    "kL": [(0, V((0.25, -1, 0))), (DE_KNEE, V((0.2, -1, -0.3))), (DE_FALL, V((0.2, -0.2, -1))), (DE_N, V((0.2, -0.2, -1)))],
    "kR": [(0, V((-0.25, -1, 0))), (DE_KNEE, V((-0.2, -1, -0.3))), (DE_FALL, V((-0.2, -0.2, -1))), (DE_N, V((-0.2, -0.2, -1)))],
    "wL": [(0, Sv(0.07, -0.10, -0.55)), (6, Sv(0.22, -0.05, -0.42), "o"), (DE_KNEE, Sv(0.06, -0.16, -0.56)),
           (34, Sv(0.05, -0.20, -0.55)), (DE_FALL, W(0.52, -0.62, 0.07), "i"), (DE_N, W(0.54, -0.62, 0.06))],
    "wR": [(0, Sv(-0.10, -0.12, -0.66)), (6, Sv(-0.18, -0.02, -0.62), "o"), (DE_KNEE, Sv(-0.06, -0.20, -0.64)),
           (34, Sv(-0.05, -0.26, -0.62)), (DE_FALL, W(-0.62, -1.02, 0.12), "i"), (DE_N, W(-0.64, -1.04, 0.12))],
    "pL": [(0, V((0.5, 1, -0.1))), (34, V((0.5, 1, 0))), (DE_FALL, V((0.3, 0.2, 1))), (DE_N, V((0.3, 0.2, 1)))],
    "pR": [(0, V((-0.5, 1, -0.1))), (34, V((-0.5, 1, 0))), (DE_FALL, V((-0.6, 0.3, 1))), (DE_N, V((-0.6, 0.3, 1)))],
}, DE_N), DE_N, False))
EVENTS["Death"] = [("knees_hit_floor", DE_KNEE), ("body_hits_floor", DE_FALL)]

# ================================================================ снятие ключей
FLOOR_FIX = {"Death"}     # в этих клипах таз приподнимается, если тело уходит под пол


def body_min_z():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    mz = min((body.matrix_world @ v.co).z for v in me.vertices)
    ev.to_mesh_clear()
    return mz


def bake(name, fn, n, loop):
    act = bpy.data.actions.new(name)
    if rig.animation_data is None:
        rig.animation_data_create()
    rig.animation_data.action = act
    worst = 0.0
    for f in range(n + 1):
        st = fn(n if (loop and f == n) else f) if not loop else fn(f % n)
        apply(st)
        if name in FLOOR_FIX:
            mz = body_min_z()
            if mz < -0.005:
                st["hip"] = st["hip"] + V((0, 0, -mz - 0.005))
                apply(st)
        worst = min(worst, body_min_z()) if f % 3 == 0 else worst
        for pb in PB:
            pb.scale = (1, 1, 1)                      # IK-матрицы дают микроскопический масштаб — убираем
            pb.rotation_quaternion = pb.rotation_quaternion.normalized()
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if pb.name == "Hips":
                pb.keyframe_insert("location", frame=f)
    act.use_fake_user = True
    return act, worst


ONLY = ARGS[ARGS.index("only") + 1].split(",") if "only" in ARGS else None
made = []
for name, fn, n, loop in CLIPS:
    if ONLY and name not in ONLY:
        continue
    act, worst = bake(name, fn, n, loop)
    made.append((name, act, n, loop))
    print("CLIP %-10s frames 0..%d (%.3f s) loop=%s  min_body_z=%.3f" % (name, n, n / FPS, loop, worst))

reset()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Collector_Anims.blend"))

# ================================================================ тайминги
if not ONLY:
    with open(os.path.join(HERE, "collector_timings.md"), "w", encoding="utf-8") as fh:
        fh.write("# Тайминги клипов Сборщика (30 fps). Генерируется collector_anims.py — не править руками.\n")
        fh.write("# Время события в долях клипа (для AnimationEvent / normalizedTime) = кадр / последний кадр.\n\n")
        fh.write("| клип | петля | кадров | длина, с | события (кадр / с / доля) |\n|---|---|---|---|---|\n")
        for name, fn, n, loop in CLIPS:
            ev = ", ".join("%s %d / %.3f / %.3f" % (k, f, f / FPS, f / n) for k, f in EVENTS.get(name, []))
            fh.write("| %s | %s | %d | %.3f | %s |\n" % (name, "да" if loop else "нет", n, n / FPS, ev or "—"))
        fh.write("\nGrabHold: запястья в %.2f м перед корнем, на высоте %.2f м, %.2f м между ними; центр жертвы ≈ 0.65–0.7 м вперёд.\n"
                 % (-HOLD_Y, HOLD_Z, 2 * HOLD_X))
        fh.write("Walk: шаг на месте, длина шага %.2f м, цикл %.3f с -> скорость земли ≈ %.2f м/с.\n"
                 % (STRIDE, WALK_N / FPS, STRIDE / (DUTY * WALK_N / FPS)))

# ================================================================ экспорт
if "noexport" not in ARGS:
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, act, n, loop in made:
        rig.animation_data.action = act
        sc.frame_start, sc.frame_end = 0, n
        for o in bpy.data.objects:
            o.select_set(o == rig)
        bpy.context.view_layer.objects.active = rig
        out = os.path.join(OUT_DIR, "Collector@%s.fbx" % name)
        bpy.ops.export_scene.fbx(
            filepath=out, use_selection=True, object_types={"ARMATURE"},
            apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
            axis_forward="-Z", axis_up="Y", add_leaf_bones=False,
            primary_bone_axis="Y", secondary_bone_axis="X", armature_nodetype="NULL",
            bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
            bake_anim_step=1.0, bake_anim_simplify_factor=0.0)
        print("EXPORTED", out)

# ================================================================ превью: кадры клипов
if "norender" not in ARGS:
    __name__ = "__collector_anims__"
    exec(open(os.path.join(HERE, "render_collector.py"), encoding="utf-8").read())
    setup_stage()
    for name, act, n, loop in made:
        rig.animation_data.action = act
        evs = [f for _, f in EVENTS.get(name, [])]
        frames = sorted(set([0, n // 4, n // 2, (3 * n) // 4, n] + evs))[:8]
        paths = []
        for f in frames:
            sc.frame_set(f)
            paths.append(shoot(os.path.join(RENDER_DIR, "_a_%s_%d.png" % (name, f)), -60, 8, (0, -0.2, 0.95), 2.6, (420, 560)))
        sheet(paths, os.path.join(RENDER_DIR, "anim_%s.png" % name))
        print("SHEET", name, frames)
