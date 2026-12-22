# Анимации «Резака». Запуск: blender -b Cutter.blend --python cutter_anims.py [-- norender] [-- noexport] [-- only A,B]
# Поза = параметры (смещение/поворот корпуса Body, изгибы позвоночника, шеи, головы, хвоста, ключиц, челюсти) + цели:
# руки — двухзвенный IK до запястья (цель в пространстве груди, клинок продолжает предплечье),
# ноги — IK до голеностопа от точки «подушки» (основание пальцев) и направления стопы.
# Хвост после позы автоматически приподнимается над полом (каждое звено, от основания к кончику).
# Корень (Root) всегда в нуле: перемещает существо код. Ходьба, бег и рывок — «на месте» (стопы скользят по земле).
# Соглашения: существо смотрит в -Y, его левая сторона +X. pitch>0 — нос вверх, yaw>0 — поворот влево, roll>0 — левым боком вниз.
# Для звеньев хвоста (смотрят назад) pitch>0 опускает хвост.
import bpy, math, os, sys
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "Enemies", "Cutter")
RENDER_DIR = os.path.join(HERE, "renders_cutter")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FPS = 30

sc = bpy.context.scene
sc.render.fps = FPS
rig = bpy.data.objects["Armature"]
body = bpy.data.objects["Cutter"]
for pb in rig.pose.bones:
    pb.rotation_mode = "QUATERNION"
PB = rig.pose.bones
upd = bpy.context.view_layer.update
V = Vector
rad = math.radians


# ================================================================ рест-геометрия
def H(n):
    return PB[n].bone.head_local.copy()


def T_(n):
    return PB[n].bone.tail_local.copy()


BODY0 = H("Body")
SC = BODY0.z / 1.32                    # итоговый масштаб модели относительно «рабочих» единиц build_cutter.py
SIDES = (("L", 1), ("R", -1))
SH0 = {S: H("UpperArm" + S) for S, _ in SIDES}
EL0 = {S: H("ForeArm" + S) for S, _ in SIDES}
W0 = {S: H("Hand" + S) for S, _ in SIDES}
APOLE0 = {S: EL0[S] - (SH0[S] + W0[S]) / 2 for S, _ in SIDES}
L_UA = {S: (EL0[S] - SH0[S]).length for S, _ in SIDES}
L_FA = {S: (W0[S] - EL0[S]).length for S, _ in SIDES}
HIP0 = {S: H("Thigh" + S) for S, _ in SIDES}
KN0 = {S: H("Shin" + S) for S, _ in SIDES}
AN0 = {S: H("Foot" + S) for S, _ in SIDES}
B0 = {S: H("Toe" + S) for S, _ in SIDES}
FD0 = {S: (B0[S] - AN0[S]).normalized() for S, _ in SIDES}
L_FT = {S: (B0[S] - AN0[S]).length for S, _ in SIDES}
TD0 = {S: (T_("Toe" + S) - H("Toe" + S)).normalized() for S, _ in SIDES}
KPOLE0 = {S: KN0[S] - (HIP0[S] + AN0[S]) / 2 for S, _ in SIDES}
L_TH = {S: (KN0[S] - HIP0[S]).length for S, _ in SIDES}
L_SH = {S: (AN0[S] - KN0[S]).length for S, _ in SIDES}
TAILB = ["Tail%d" % k for k in range(1, 7)]
TAIL_R = [r * SC + 0.012 for r in (0.15, 0.12, 0.095, 0.07, 0.045, 0.02)]   # «радиус» хвоста в конце звена
Z = V((0, 0, 1))


def reset():
    for pb in PB:
        pb.matrix_basis = Matrix.Identity(4)
    upd()


def R3(e):
    """e = (pitch, roll, yaw) в градусах -> матрица поворота в мире."""
    return Matrix.Rotation(rad(e[2]), 3, "Z") @ Matrix.Rotation(rad(e[1]), 3, "Y") @ Matrix.Rotation(-rad(e[0]), 3, "X")


def bodyM(off, rot):
    return Matrix.Translation(BODY0 + V(off)) @ R3(rot).to_4x4() @ Matrix.Translation(-BODY0)


def lrot(name, e):
    """e = (pitch, yaw, roll) относительно рест-осей мира, вокруг головки кости, с наследованием от родителя."""
    if not e or not any(abs(x) > 1e-6 for x in e):
        return
    Rm = Matrix.Rotation(rad(e[1]), 3, "Z") @ Matrix.Rotation(rad(e[2]), 3, "Y") @ Matrix.Rotation(-rad(e[0]), 3, "X")
    B = PB[name].bone.matrix_local.to_3x3()
    PB[name].rotation_quaternion = (B.inverted() @ Rm @ B).to_quaternion()


def basis(d, up):
    x = V(d).normalized()
    z = V(up) - x * V(up).dot(x)
    if z.length < 1e-6:
        z = x.orthogonal()
    z.normalize()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed()


def orient(name, d1, up1, d0, up0):
    pb = PB[name]
    Rm = basis(d1, up1) @ basis(d0, up0).transposed()
    M = (Rm @ pb.bone.matrix_local.to_3x3()).to_4x4()
    M.translation = pb.head.copy()
    pb.matrix = M
    upd()


def two_bone(root, L1, L2, target, pole):
    T = V(target)
    d = T - root
    dist = max(min(d.length, (L1 + L2) * 0.999), abs(L1 - L2) * 1.001 + 1e-4)
    u = d.normalized()
    T = root + u * dist
    n = V(pole) - u * V(pole).dot(u)
    if n.length < 1e-6:
        n = u.orthogonal()
    n.normalize()
    a = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(L1 * L1 - a * a, 0.0))
    return root + u * a + n * h, T


def rot_of(name):
    pb = PB[name]
    return pb.matrix.to_3x3() @ pb.bone.matrix_local.to_3x3().inverted()


# ================================================================ состояние позы
ROT_KEYS = ("pelvis", "spine", "chest", "neck", "head", "t1", "t2", "t3", "t4", "t5", "t6", "clL", "clR")
BONE_OF = {"pelvis": "Pelvis", "spine": "Spine", "chest": "Chest", "neck": "Neck", "head": "Head",
           "t1": "Tail1", "t2": "Tail2", "t3": "Tail3", "t4": "Tail4", "t5": "Tail5", "t6": "Tail6",
           "clL": "ClavL", "clR": "ClavR"}


def base():
    st = {"off": V((0, 0, 0)), "rot": V((0, 0, 0)), "jaw": 0.0, "floor": None}
    for k in ROT_KEYS:
        st[k] = V((0, 0, 0))
    for S, _ in SIDES:
        st["a" + S] = ("c", W0[S].copy())          # запястье в рест-пространстве груди
        st["ap" + S] = APOLE0[S].copy()            # куда смотрит локоть, в пространстве груди
        st["f" + S] = B0[S].copy()                 # «подушка» стопы в мире
        st["fd" + S] = FD0[S].copy()               # направление голеностоп -> подушка (в мире / в рамке цели)
        st["tf" + S] = 0.0                         # пальцы: 0 — плоско на полу, 1 — продолжают стопу
    return st


def resolve(t, Mb, Mc):
    """Цель: Vector (мир), ('c', p) — пространство груди, ('b', p) — корпуса, ('rz', p, град) — поворот вокруг оси Z."""
    if isinstance(t, tuple):
        if t[0] == "c":
            return Mc @ V(t[1]), Mc.to_3x3()
        if t[0] == "b":
            return Mb @ V(t[1]), Mb.to_3x3()
        if t[0] == "rz":
            c = V((0, BODY0.y, 0))
            R = Matrix.Rotation(rad(t[2]), 3, "Z")
            return c + R @ (V(t[1]) - c), R
    return V(t), Matrix.Identity(3)


def tail_fit():
    """Каждое звено хвоста по очереди приподнимается так, чтобы его конец не уходил под пол."""
    for k, n in enumerate(TAILB):
        for _ in range(3):
            t = PB[n].tail
            dz = TAIL_R[k] - t.z
            if dz <= 0.002:
                break
            h = PB[n].head.copy()
            v = t - h
            hz = V((v.x, v.y, 0))
            if hz.length < 1e-3:
                break
            axis = hz.normalized().cross(Z)
            ang = min(dz / hz.length, 0.6)
            PB[n].matrix = Matrix.Translation(h) @ Matrix.Rotation(ang, 4, axis) @ Matrix.Translation(-h) @ PB[n].matrix
            upd()


def apply(st):
    reset()
    Mb = bodyM(st["off"], st["rot"])
    PB["Body"].matrix = Mb @ PB["Body"].bone.matrix_local
    upd()
    for k in ROT_KEYS:
        lrot(BONE_OF[k], st[k])
    lrot("Jaw", (-st["jaw"], 0, 0))
    upd()
    Mc = PB["Chest"].matrix @ PB["Chest"].bone.matrix_local.inverted()
    Rc = Mc.to_3x3()
    Rp = rot_of("Pelvis")
    for S, sx in SIDES:
        # рука: плечо -> локоть -> запястье; кисть и клинок едут с предплечьем
        W, _ = resolve(st["a" + S], Mb, Mc)
        Sh = PB["UpperArm" + S].head.copy()
        pole = Rc @ V(st["ap" + S])
        E, W = two_bone(Sh, L_UA[S], L_FA[S], W, pole)
        pv = E - (Sh + W) / 2
        if pv.length < 1e-4:
            pv = pole
        orient("UpperArm" + S, E - Sh, pv, EL0[S] - SH0[S], APOLE0[S])
        orient("ForeArm" + S, W - E, pv, W0[S] - EL0[S], APOLE0[S])
        # нога: подушка стопы + направление стопы -> голеностоп; бедро -> колено -> голеностоп
        Bt, Rf = resolve(st["f" + S], Mb, Mc)
        fd = (Rf @ V(st["fd" + S])).normalized()
        up = Rf @ Z
        An = Bt - fd * L_FT[S]
        Hp = PB["Thigh" + S].head.copy()
        pole = st.get("kp" + S, Rp @ KPOLE0[S])
        Kn, An = two_bone(Hp, L_TH[S], L_SH[S], An, pole)
        pv = Kn - (Hp + An) / 2
        if pv.length < 1e-4:
            pv = pole
        orient("Thigh" + S, Kn - Hp, pv, KN0[S] - HIP0[S], KPOLE0[S])
        orient("Shin" + S, An - Kn, pv, AN0[S] - KN0[S], KPOLE0[S])
        orient("Foot" + S, fd, up, FD0[S], Z)
        Rfoot = basis(fd, up) @ basis(FD0[S], Z).transposed()
        td = (Rf @ TD0[S]).lerp(Rfoot @ TD0[S], st["tf" + S])
        orient("Toe" + S, td, up, TD0[S], Z)
    if st.get("tailfit", True):
        tail_fit()


def body_min_z():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    mz = min((body.matrix_world @ v.co).z for v in me.vertices)
    ev.to_mesh_clear()
    return mz


def pose(st):
    """apply + посадка на пол: floor='raise' — не проваливаться (сдвиг вверх получают корпус и мировые цели стоп)."""
    apply(st)
    if not st["floor"]:
        return
    for _ in range(3):
        mz = body_min_z()
        if mz > -0.004:
            break
        dz = V((0, 0, -mz))
        st["off"] = st["off"] + dz
        for k in ("fL", "fR"):
            if not isinstance(st[k], tuple):
                st[k] = V(st[k]) + dz
        apply(st)


# ================================================================ дорожки ключей
def sm(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def cl(t):
    return min(max(t, 0.0), 1.0)


EASE = {"s": sm, "l": cl, "o": lambda t: 1 - (1 - cl(t)) ** 2, "i": lambda t: cl(t) ** 2}


def _lerp(a, b, t):
    if isinstance(a, tuple):
        return tuple(_lerp(x, y, t) if not isinstance(x, str) else x for x, y in zip(a, b))
    if isinstance(a, Vector):
        return a.lerp(b, t)
    return a + (b - a) * t


def trk(keys, f):
    """keys: [(кадр, значение[, сглаживание отрезка до этого ключа])]."""
    if f <= keys[0][0]:
        return keys[0][1]
    for a, b in zip(keys[:-1], keys[1:]):
        if f <= b[0]:
            t = (f - a[0]) / max(b[0] - a[0], 1e-6)
            return _lerp(a[1], b[1], EASE[b[2] if len(b) > 2 else "s"](t))
    return keys[-1][1]


def blend(a, b, t):
    o = {}
    for k in a:
        if k in b and a[k] is not None and b[k] is not None and not isinstance(a[k], (str, bool)):
            o[k] = _lerp(a[k], b[k], t)
        else:
            o[k] = a[k] if t < 0.5 else b.get(k, a[k])
    for k in b:
        if k not in o:
            o[k] = b[k]
    return o


def seq(keys, f):
    """keys: [(кадр, состояние[, сглаживание])] — смешивание целых поз."""
    if f <= keys[0][0]:
        return dict(keys[0][1])
    for a, b in zip(keys[:-1], keys[1:]):
        if f <= b[0]:
            t = (f - a[0]) / max(b[0] - a[0], 1e-6)
            return blend(a[1], b[1], EASE[b[2] if len(b) > 2 else "s"](t))
    return dict(keys[-1][1])


def wave(f, n, k=1, ph=0.0):
    return math.sin(2 * math.pi * (k * f / n + ph))


def ev3(p=0.0, r=0.0, y=0.0):
    return V((p, r, y))


def e3(p=0.0, y=0.0, r=0.0):
    return V((p, y, r))


def clav(sx, up=0.0, fwd=0.0):
    return e3(0, -sx * fwd, -sx * up)


def arm_pt(S, az, el, ext):
    """Точка запястья в пространстве груди: от плеча под азимутом az (0 — вперёд, + влево) и углом el (+ вверх)."""
    a, e = rad(az), rad(el)
    d = V((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    return SH0[S] + d * ext * (L_UA[S] + L_FA[S])


def arm_pole(S, p_prev, p_next, base_pole, gain=1.0):
    """Локоть «отстаёт» от направления взмаха: лезвие (внутренняя кромка) идёт вперёд по ходу удара."""
    tv = p_next - p_prev
    w = cl(tv.length / 0.10) * gain
    if w < 1e-3:
        return V(base_pole)
    pole = (-tv.normalized() + V((0, 0, -0.25))).normalized()
    return V(base_pole).normalized().lerp(pole, w).normalized()


def foot_dir(S, pitch, yaw=0.0):
    """Направление стопы: pitch>0 — пятка вверх (перекат на подушку), <0 — носок вверх."""
    return Matrix.Rotation(rad(yaw), 3, "Z") @ Matrix.Rotation(rad(pitch), 3, "X") @ FD0[S]


def tail_wave(st, f, n, amp, lag=0.09, k=1, ph=0.0, pitch=None):
    for i in range(6):
        y = amp * (0.55 + 0.12 * i) * wave(f, n, k, ph - lag * i)
        p = 0.0 if pitch is None else pitch[i]
        st["t%d" % (i + 1)] = st["t%d" % (i + 1)] + e3(p, y)


# ================================================================ клипы
CLIPS, EVENTS, NOTES = [], {}, {}


def clip(name, n, loop):
    def deco(fn):
        CLIPS.append((name, fn, n, loop))
        return fn
    return deco


def stance():
    """Боевая стойка: присел, корпус наклонён, голова вперёд, клинки вперёд-вниз, хвост почти у пола."""
    st = base()
    st["off"] = V((0, 0.03, -0.10))
    st["rot"] = ev3(-9)
    st["spine"] = e3(-4)
    st["chest"] = e3(-5)
    st["neck"] = e3(6)
    st["head"] = e3(8)
    st["jaw"] = 4.0
    st["t1"] = e3(-2)
    for S, sx in SIDES:
        st["a" + S] = ("c", W0[S] + V((sx * 0.07, -0.12, 0.12)))
        st["cl" + S] = clav(sx, 2, 3)
    st["fL"] = B0["L"] + V((0.03, -0.07, 0))
    st["fR"] = B0["R"] + V((-0.03, 0.08, 0))
    st["fdL"] = foot_dir("L", 0, 8)
    st["fdR"] = foot_dir("R", 0, -10)
    return st


STANCE = stance()

# ---------------------------------------------------------------- Idle: тяжёлое дыхание, хвост качается
IDLE_N = 80


@clip("Idle", IDLE_N, True)
def c_idle(f):
    st = stance()
    br = wave(f, IDLE_N, 2)
    st["off"] = st["off"] + V((0.008 * wave(f, IDLE_N), 0, 0.012 * br))
    st["chest"] = st["chest"] + e3(2.0 * br)
    st["spine"] = st["spine"] + e3(-0.8 * br, 1.5 * wave(f, IDLE_N))
    st["neck"] = st["neck"] + e3(-1.5 * br, 6 * wave(f, IDLE_N, 1, 0.1))
    st["head"] = st["head"] + e3(1.5 * br + 3 * wave(f, IDLE_N, 3), 5 * wave(f, IDLE_N, 1, 0.2), 3 * wave(f, IDLE_N, 1, 0.35))
    st["jaw"] = 4 + 2.5 * (0.5 + 0.5 * br) + 10 * max(0.0, wave(f, IDLE_N, 1, 0.55)) ** 6
    for S, sx in SIDES:
        st["cl" + S] = st["cl" + S] + clav(sx, 2.5 * br)
        st["a" + S] = ("c", st["a" + S][1] + V((sx * 0.012 * br, 0.015 * wave(f, IDLE_N, 1, 0.25 * sx), -0.02 * br)))
    tail_wave(st, f, IDLE_N, 9, 0.07)
    return st


# ---------------------------------------------------------------- Walk: тяжёлая крадущаяся походка
WALK_N, WALK_DUTY, WALK_D, WALK_LIFT = 40, 0.62, 0.95, 0.17
WALK_SPEED = WALK_D / (WALK_DUTY * WALK_N / FPS)


def foot_cycle(ph, D, duty, lift, heel=28, toe_up=14, yc=0.0):
    ph %= 1.0
    if ph < duty:
        u = ph / duty
        pitch = heel * sm((u - 0.72) / 0.28)
        return yc - D / 2 + D * u, 0.0, pitch, 0.0
    u = (ph - duty) / (1 - duty)
    y = yc + D / 2 - D * sm(u)
    z = lift * math.sin(math.pi * u ** 0.85)
    pitch = heel * (1 - sm(u / 0.45)) - toe_up * math.sin(math.pi * cl((u - 0.25) / 0.75))
    return y, z, pitch, sm(cl((u - 0.08) / 0.3))


def legs_cycle(st, ph, D, duty, lift, yc=0.0, width=0.0, heel=28, toe_up=14):
    for S, sx, o in (("L", 1, 0.0), ("R", -1, 0.5)):
        y, z, p, fol = foot_cycle(ph + o, D, duty, lift, heel, toe_up, yc)
        st["f" + S] = V((B0[S].x + sx * width, B0[S].y + y, B0[S].z + z))
        st["fd" + S] = foot_dir(S, p, sx * 4)
        st["tf" + S] = fol


@clip("Walk", WALK_N, True)
def c_walk(f):
    st = stance()
    ph = f / WALK_N
    c1 = math.cos(2 * math.pi * ph)
    legs_cycle(st, ph, WALK_D, WALK_DUTY, WALK_LIFT, 0.02, 0.01)
    sway = math.cos(2 * math.pi * (ph - 0.31))
    st["off"] = V((0.035 * sway, 0.03, -0.115 - 0.03 * math.cos(4 * math.pi * (ph - 0.08))))
    st["rot"] = ev3(-11 + 1.5 * math.cos(4 * math.pi * (ph - 0.08)), 3 * sway, -6 * c1)
    st["spine"] = e3(-4, 3 * c1)
    st["chest"] = e3(-5, 6 * c1, -1.5 * sway)
    st["neck"] = e3(8 - 1.5 * math.cos(4 * math.pi * ph), -4 * c1)
    st["head"] = e3(8, -2 * c1, -2 * sway)
    st["jaw"] = 5.0
    for S, sx in SIDES:
        sw = sx * c1                       # левая рука назад, когда левая нога впереди
        st["a" + S] = ("c", W0[S] + V((sx * 0.07, -0.10 + 0.13 * sw, 0.12 + 0.05 * max(0.0, -sw))))
        st["cl" + S] = clav(sx, 2, 3 - 4 * sw)
    tail_wave(st, f, WALK_N, 8, 0.08, 1, 0.3)
    return st


EVENTS["Walk"] = [("footdown_L", 0), ("footdown_R", WALK_N // 2)]

# ---------------------------------------------------------------- Run: тяжёлый бег, наклон, хвост на весу
RUN_N, RUN_DUTY, RUN_D, RUN_LIFT = 20, 0.36, 1.05, 0.32
RUN_SPEED = RUN_D / (RUN_DUTY * RUN_N / FPS)


@clip("Run", RUN_N, True)
def c_run(f):
    st = stance()
    ph = f / RUN_N
    c1 = math.cos(2 * math.pi * ph)
    legs_cycle(st, ph, RUN_D, RUN_DUTY, RUN_LIFT, -0.08, 0.0, 35, 20)
    st["off"] = V((0.02 * math.cos(2 * math.pi * (ph - 0.2)), 0.0, -0.15 + 0.05 * math.cos(4 * math.pi * (ph - 0.33))))
    st["rot"] = ev3(-21, 2 * math.cos(2 * math.pi * (ph - 0.2)), -8 * c1)
    st["spine"] = e3(-4, 5 * c1)
    st["chest"] = e3(-4, 9 * c1)
    st["neck"] = e3(18, -6 * c1)
    st["head"] = e3(10, -3 * c1)
    st["jaw"] = 10 + 4 * math.cos(4 * math.pi * ph)
    for S, sx in SIDES:
        sw = sx * c1
        st["a" + S] = ("c", W0[S] + V((sx * 0.09, -0.08 + 0.26 * sw, 0.16 + 0.14 * max(0.0, -sw))))
        st["cl" + S] = clav(sx, 3, 2 - 6 * sw)
    st["t1"] = e3(-12)
    tail_wave(st, f, RUN_N, 5, 0.1, 1, 0.3, (-4, -3, -2, -1, 0, 0))
    return st


EVENTS["Run"] = [("footdown_L", 0), ("footdown_R", RUN_N // 2)]

# ---------------------------------------------------------------- Sweep: широкий горизонтальный взмах правым клинком
SW_N = 40
SW_TW = [(0, 0), (11, -45), (13, -43, "i"), (21, 40, "l"), (25, 48, "o"), (40, 0, "s")]
SW_AZ = [(0, -30), (11, -72), (13, -66, "i"), (21, 60, "l"), (25, 74, "o"), (40, 20, "s")]
SW_EL = [(0, -40), (11, 4), (13, -4), (17, -9, "l"), (21, -10, "l"), (25, -30), (40, -45)]
SW_EX = [(0, 0.8), (11, 0.8), (13, 0.92), (17, 0.98, "l"), (21, 0.95, "l"), (25, 0.86), (40, 0.85)]
SW_W = [(0, 0.0), (8, 1.0), (27, 1.0), (40, 0.0)]


def sw_wrist(f):
    return arm_pt("R", trk(SW_AZ, f), trk(SW_EL, f), trk(SW_EX, f))


@clip("Sweep", SW_N, False)
def c_sweep(f):
    st = stance()
    tw = trk(SW_TW, f)
    w = trk(SW_W, f)
    st["off"] = st["off"] + V((0.0, 0.0, trk([(0, 0), (11, -0.06), (17, -0.08), (25, -0.05), (40, 0)], f)))
    st["rot"] = ev3(trk([(0, -9), (11, -5), (17, -12), (25, -12), (40, -9)], f), 0, 0.3 * tw)
    st["spine"] = e3(-4, 0.3 * tw)
    st["chest"] = e3(-5, 0.4 * tw, trk([(0, 0), (10, -4), (19, 5), (36, 0)], f))
    st["neck"] = e3(6, -0.5 * tw)
    st["head"] = e3(8 + 4 * spike_t(f, 15, 3, 10), -0.2 * tw)
    st["jaw"] = 4 + 22 * spike_t(f, 14, 3, 12)
    p = sw_wrist(f)
    st["aR"] = ("c", STANCE["aR"][1].lerp(p, w))
    st["apR"] = arm_pole("R", sw_wrist(f - 0.5), sw_wrist(f + 0.5), APOLE0["R"], w)
    st["clR"] = clav(-1, trk([(0, 2), (11, 6), (21, 0), (40, 2)], f), trk([(0, 3), (11, -10), (21, 16), (40, 3)], f))
    st["aL"] = ("c", STANCE["aL"][1].lerp(W0["L"] + V((0.16, -0.02, 0.18)), sm(w)))
    for i in range(6):
        st["t%d" % (i + 1)] = st["t%d" % (i + 1)] + e3(0, -0.14 * trk(SW_TW, f - 2 - i) * (0.6 + 0.1 * i))
    return st


def spike_t(f, t0, up=2, down=5):
    x = f - t0
    if x < 0 or x > up + down:
        return 0.0
    return sm(x / up) if x < up else 1 - sm((x - up) / down)


EVENTS["Sweep"] = [("windup_end", 11)]      # удар и окно — из замера (ниже)

# ---------------------------------------------------------------- DoubleStrike: два быстрых косых удара (правый, затем левый)
DS_N = 36
DS_R = {"az": [(0, -25), (5, -45), (10, 35, "i"), (14, 45, "o"), (26, -10, "s")],
        "el": [(0, -40), (5, 55), (10, -45, "i"), (14, -55, "o"), (26, -40, "s")],
        "ex": [(0, 0.8), (5, 0.85), (8, 0.97), (10, 0.95), (14, 0.85), (26, 0.8)],
        "w": [(0, 0.0), (4, 1.0), (16, 1.0), (28, 0.0)]}
DS_L = {"az": [(0, 25), (7, 30), (12, 45), (17, -35, "i"), (21, -45, "o"), (33, 10, "s")],
        "el": [(0, -40), (7, -10), (12, 55), (17, -45, "i"), (21, -55, "o"), (33, -40, "s")],
        "ex": [(0, 0.8), (12, 0.85), (15, 0.97), (17, 0.95), (21, 0.85), (33, 0.8)],
        "w": [(0, 0.0), (8, 1.0), (23, 1.0), (34, 0.0)]}
DS_TW = [(0, 0), (5, -25), (10, 22, "i"), (12, 18), (17, -22, "i"), (21, -24), (34, 0, "s")]


def ds_wrist(S, f):
    K = DS_R if S == "R" else DS_L
    return arm_pt(S, trk(K["az"], f), trk(K["el"], f), trk(K["ex"], f))


@clip("DoubleStrike", DS_N, False)
def c_double(f):
    st = stance()
    tw = trk(DS_TW, f)
    st["off"] = st["off"] + V((0, trk([(0, 0), (5, 0.03), (10, -0.06), (17, -0.08), (34, 0)], f),
                               trk([(0, 0), (5, -0.02), (10, -0.07), (13, -0.04), (17, -0.08), (34, 0)], f)))
    st["rot"] = ev3(trk([(0, -9), (5, -4), (10, -17), (12, -10), (17, -18), (22, -14), (34, -9)], f), 0, 0.3 * tw)
    st["spine"] = e3(-4, 0.3 * tw)
    st["chest"] = e3(-5, 0.4 * tw)
    st["neck"] = e3(6, -0.5 * tw)
    st["head"] = e3(8, -0.2 * tw)
    st["jaw"] = 4 + 18 * spike_t(f, 8, 2, 4) + 22 * spike_t(f, 15, 2, 8)
    for S, sx in SIDES:
        K = DS_R if S == "R" else DS_L
        w = trk(K["w"], f)
        st["a" + S] = ("c", STANCE["a" + S][1].lerp(ds_wrist(S, f), w))
        st["ap" + S] = arm_pole(S, ds_wrist(S, f - 0.5), ds_wrist(S, f + 0.5), APOLE0[S], w)
    st["clR"] = clav(-1, trk([(0, 2), (5, 10), (10, -2), (26, 2)], f), trk([(0, 3), (5, -4), (10, 14), (26, 3)], f))
    st["clL"] = clav(1, trk([(0, 2), (12, 10), (17, -2), (33, 2)], f), trk([(0, 3), (12, -4), (17, 14), (33, 3)], f))
    for i in range(6):
        st["t%d" % (i + 1)] = st["t%d" % (i + 1)] + e3(0, -0.2 * trk(DS_TW, f - 2 - i) * (0.6 + 0.1 * i))
    return st


# ---------------------------------------------------------------- DashWindup: приседает и сжимается — явный сигнал рывка
DW_N = 15


def coil_pose():
    st = stance()
    st["off"] = V((0, 0.10, -0.33))
    st["rot"] = ev3(-30)
    st["spine"] = e3(-8)
    st["chest"] = e3(-4)
    st["neck"] = e3(26)
    st["head"] = e3(12)
    st["jaw"] = 30.0
    for S, sx in SIDES:
        st["a" + S] = ("c", arm_pt(S, sx * 115, -12, 0.82))
        st["ap" + S] = V((sx * 0.2, -0.3, -1.0))
        st["cl" + S] = clav(sx, 8, -12)
    st["fL"] = B0["L"] + V((0.05, -0.14, 0))
    st["fR"] = B0["R"] + V((-0.05, 0.36, 0))
    st["fdL"] = foot_dir("L", 0, 6)
    st["fdR"] = foot_dir("R", 30, -6)
    st["t1"] = e3(-22)
    st["t2"] = e3(-10)
    st["t3"] = e3(-6)
    st["t4"] = e3(-2)
    return st


COIL = coil_pose()


@clip("DashWindup", DW_N, False)
def c_dash_windup(f):
    st = blend(STANCE, COIL, EASE["o"](f / 11))
    # правая нога отшагивает назад (дуга)
    u = cl(f / 8)
    st["fR"] = STANCE["fR"].lerp(COIL["fR"], sm(u)) + V((0, 0, 0.1 * math.sin(math.pi * u)))
    st["tfR"] = math.sin(math.pi * u)
    tr = cl((f - 9) / 3)                            # дрожь сжатой пружины и треск хвоста
    st["off"] = st["off"] + V((0.006 * tr * math.sin(f * 3.1), 0, 0.005 * tr * math.sin(f * 4.3)))
    for i in range(6):
        st["t%d" % (i + 1)] = st["t%d" % (i + 1)] + e3(0, tr * (3 + i) * math.sin(f * 2.4 - i * 0.6))
    return st


EVENTS["DashWindup"] = [("coiled", 11), ("release", DW_N)]

# ---------------------------------------------------------------- Dash: рывок с выставленными вперёд клинками (петля)
DA_N, DA_DUTY, DA_D, DA_LIFT = 12, 0.36, 1.35, 0.30
DA_SPEED = DA_D / (DA_DUTY * DA_N / FPS)


@clip("Dash", DA_N, True)
def c_dash(f):
    st = stance()
    ph = f / DA_N
    c1 = math.cos(2 * math.pi * ph)
    legs_cycle(st, ph, DA_D, DA_DUTY, DA_LIFT, -0.12, 0.0, 38, 18)
    st["off"] = V((0, -0.02, -0.24 + 0.04 * math.cos(4 * math.pi * (ph - 0.33))))
    st["rot"] = ev3(-34, 0, -5 * c1)
    st["spine"] = e3(-4, 3 * c1)
    st["chest"] = e3(-2, 4 * c1)
    st["neck"] = e3(34, -3 * c1)
    st["head"] = e3(14)
    st["jaw"] = 30 + 4 * math.cos(4 * math.pi * ph)
    for S, sx in SIDES:
        st["a" + S] = ("c", arm_pt(S, sx * 18, 22 + 2 * math.cos(4 * math.pi * ph), 0.95))
        st["ap" + S] = V((sx * 1.0, 0.3, -0.4))
        st["cl" + S] = clav(sx, 4, 14)
    st["t1"] = e3(12)
    st["t2"] = e3(4)
    tail_wave(st, f, DA_N, 4, 0.1, 1, 0.3)
    return st


# ---------------------------------------------------------------- DashEnd: торможение и восстановление
DE_N = 24


def brake_pose():
    st = stance()
    st["off"] = V((0, 0.10, -0.30))
    st["rot"] = ev3(6, 0, 0)
    st["spine"] = e3(2)
    st["chest"] = e3(-2)
    st["neck"] = e3(-4)
    st["head"] = e3(4)
    st["jaw"] = 16.0
    for S, sx in SIDES:
        st["a" + S] = ("c", arm_pt(S, sx * 85, 5, 0.85))
        st["ap" + S] = V((0, 1.0, -0.3))
        st["cl" + S] = clav(sx, 8, -6)
    st["fL"] = B0["L"] + V((0.04, -0.42, L_FT["L"] * math.sin(rad(14)) + 0.01))
    st["fR"] = B0["R"] + V((-0.05, -0.16, L_FT["R"] * math.sin(rad(6)) + 0.01))
    st["fdL"] = foot_dir("L", -14, 8)
    st["fdR"] = foot_dir("R", -6, -8)
    st["t1"] = e3(10)
    st["t2"] = e3(6)
    return st


BRAKE = brake_pose()


@clip("DashEnd", DE_N, False)
def c_dash_end(f):
    d0 = c_dash(0)
    if f <= 5:
        st = blend(d0, BRAKE, EASE["o"](f / 5))
        st["tfL"] = st["tfR"] = 0.0
        return st
    st = blend(BRAKE, STANCE, EASE["s"]((f - 9) / (DE_N - 9)))
    for S, a, b in (("R", 11, 16), ("L", 15, 21)):          # шаги назад в стойку
        u = cl((f - a) / (b - a))
        st["f" + S] = BRAKE["f" + S].lerp(STANCE["f" + S], sm(u)) + V((0, 0, 0.1 * math.sin(math.pi * u)))
        st["fd" + S] = BRAKE["fd" + S].lerp(STANCE["fd" + S], sm(u))
        st["tf" + S] = math.sin(math.pi * u)
    st["off"] = st["off"] + V((0, 0, -0.03 * spike_t(f, 6, 2, 6)))
    return st


EVENTS["DashEnd"] = [("planted", 5), ("recovered", DE_N)]

# ---------------------------------------------------------------- TailSweep: прыжок-разворот на 360°, хвост метёт на уровне голеней/колен
TS_N = 45
TS_YAW = [(0, 0), (9, 30), (11, 24, "i"), (24, -335, "l"), (28, -360, "o"), (45, -360)]
TS_FEET = [(0, 0), (11, 0), (26, -360, "s"), (45, -360)]
TS_HOP = (11, 26, 0.16)


@clip("TailSweep", TS_N, False)
def c_tail_sweep(f):
    st = stance()
    yaw = trk(TS_YAW, f)
    fy = trk(TS_FEET, f)
    h0, h1, hh = TS_HOP
    lift = hh * math.sin(math.pi * cl((f - h0) / (h1 - h0)))
    spin = cl((f - 10) / 3) * (1 - cl((f - 24) / 4))             # 0..1 — фаза вращения
    st["off"] = V((0, 0.03, trk([(0, -0.10), (9, -0.27), (12, -0.20), (18, -0.12), (26, -0.28), (32, -0.25), (45, -0.10)], f)))
    st["rot"] = ev3(trk([(0, -9), (9, -18), (14, -22), (26, -18), (45, -9)], f), 0, yaw)
    st["spine"] = e3(-4, trk([(0, 0), (9, 8), (12, -6), (24, -6), (30, 0)], f))
    st["chest"] = e3(-5, trk([(0, 0), (9, 10), (12, -8), (24, -8), (30, 0)], f))
    st["neck"] = e3(trk([(0, 6), (9, 14), (26, 14), (45, 6)], f), -12 * spin)
    st["head"] = e3(8)
    st["jaw"] = 4 + 20 * spin
    for S, sx in SIDES:
        st["f" + S] = ("rz", STANCE["f" + S] + V((0, 0, lift)), fy)
        st["fd" + S] = STANCE["fd" + S]
        st["tf" + S] = cl(lift / 0.05)
        aw = sm(cl(f / 9)) * (1 - sm(cl((f - 28) / 12)))
        st["a" + S] = ("c", STANCE["a" + S][1].lerp(arm_pt(S, sx * 75, -22, 0.78), aw))
        st["ap" + S] = APOLE0[S].lerp(V((0, 1.0, -0.6)), aw)
    # хвост: в замахе забирается влево, во вращении вытянут и опущен к голеням, отстаёт от поворота
    low = sm(cl((f - 6) / 5)) * (1 - sm(cl((f - 27) / 10)))
    drop = (16, -2, -3, -3, -2, -1)
    for i in range(6):
        y = trk([(0, 0), (9, -(4 + 2 * i)), (12, 0), (24, 0), (34, 0)], f) + 7 * spin * (0.5 + 0.15 * i)
        st["t%d" % (i + 1)] = e3(drop[i] * low, y)
    return st


EVENTS["TailSweep"] = [("windup_end", 9), ("lands", 26)]

# ---------------------------------------------------------------- Hit
HIT_N = 15


def hit_pose(k=1.0):
    st = stance()
    st["off"] = V((0.02 * k, 0.03 + 0.10 * k, -0.10 + 0.01 * k))
    st["rot"] = ev3(-9 + 11 * k, 4 * k, 6 * k)
    st["spine"] = e3(-4 + 4 * k, 4 * k)
    st["chest"] = e3(-5 + 8 * k, 8 * k, 4 * k)
    st["neck"] = e3(6 - 4 * k, -10 * k)
    st["head"] = e3(8 + 18 * k, -14 * k, 8 * k)
    st["jaw"] = 4 + 30 * k
    st["aL"] = ("c", STANCE["aL"][1] + V((0.12, 0.10, 0.10)) * k)
    st["aR"] = ("c", STANCE["aR"][1] + V((-0.08, 0.14, 0.05)) * k)
    st["clL"] = clav(1, 2 + 8 * k, 3 - 6 * k)
    st["clR"] = clav(-1, 2 + 6 * k, 3 - 8 * k)
    for i in range(6):
        st["t%d" % (i + 1)] = e3(-2 if i == 0 else 0, 6 * k * (1 if i < 3 else -1))
    return st


@clip("Hit", HIT_N, False)
def c_hit(f):
    if f <= 3:
        return hit_pose(EASE["o"](f / 3))
    return hit_pose(1 - EASE["s"]((f - 3) / (HIT_N - 3)))


EVENTS["Hit"] = [("flinch_peak", 3)]

# ---------------------------------------------------------------- Death: отшатнулся, рухнул на колени, упал ничком
DEATH_N = 66


def d_recoil():
    st = hit_pose(1.3)
    st["jaw"] = 40.0
    return st


def d_kneel():
    st = stance()
    st["off"] = V((0.0, 0.0, -0.64))
    st["rot"] = ev3(-4, 7, -6)
    st["spine"] = e3(-6)
    st["chest"] = e3(-8)
    st["neck"] = e3(-18, 8)
    st["head"] = e3(-10, 4, 10)
    st["jaw"] = 22.0
    for S, sx in SIDES:
        st["a" + S] = ("c", W0[S] + V((sx * 0.14, 0.06, -0.02)))
        st["cl" + S] = clav(sx, -4, 6)
        st["f" + S] = B0[S] + V((sx * 0.04, 0.62, 0))
        st["fd" + S] = V((0, 1, -0.25)).normalized()
        st["tf" + S] = 1.0
    st["t1"] = e3(4)
    st["floor"] = "raise"
    return st


def d_prone(twitch=0.0):
    st = stance()
    st["off"] = V((0.05, 0.22, -1.06))
    st["rot"] = ev3(-84, 9, -8)
    st["spine"] = e3(-4, 4)
    st["chest"] = e3(-2, 6)
    st["neck"] = e3(8, 32, 24)
    st["head"] = e3(4, 18, 20)
    st["jaw"] = 26.0
    st["aL"] = ("c", arm_pt("L", 78, 55, 0.92))          # левая рука вытянута вперёд-вбок по полу
    st["aR"] = ("c", arm_pt("R", -80, -55, 0.9))         # правая — вдоль тела назад
    st["apL"] = V((1.0, 0.0, -0.5))
    st["apR"] = V((-1.0, 0.0, 0.5))
    for S, sx in SIDES:
        st["cl" + S] = clav(sx, 6, 8)
        st["f" + S] = B0[S] + V((sx * 0.12, 1.45, 0.02))
        st["fd" + S] = V((sx * 0.1, 0.45, -0.9)).normalized()
        st["tf" + S] = 1.0
        st["kp" + S] = V((sx * 0.2, 0, -1))
    for i, p in enumerate((62, 12, 4, 2, 0, 0)):
        st["t%d" % (i + 1)] = e3(p, (-4 + 2 * i) + twitch * 8 * (1 if i % 2 else -1))
    st["floor"] = "raise"
    return st


@clip("Death", DEATH_N, False)
def c_death(f):
    tw = spike_t(f, 47, 2, 6)
    keys = [(0, STANCE), (6, d_recoil(), "o"), (20, d_kneel(), "s"), (38, d_prone(), "i"), (42, d_prone(), "s"),
            (66, d_prone(tw), "s")]
    st = seq(keys, f)
    if 38 <= f <= 46:                         # отскок после удара о пол
        st["off"] = st["off"] + V((0, 0, 0.035 * math.sin(math.pi * (f - 38) / 8)))
    if f >= 46:
        st = d_prone(tw)
    st["floor"] = "raise" if f >= 12 else None
    return st


EVENTS["Death"] = [("knees", 20), ("hits_floor", 38), ("last_twitch", 49), ("still", 56)]


# ================================================================ снятие ключей + замеры
def u(v):
    """Blender (x, y, z) -> Unity-локальные (x, y, z) модели: x_u = -x, y_u = z, z_u = -y."""
    return V((-v.x, v.z, -v.y))


def az_of(p):
    """Азимут точки от корня, градусы: 0 — прямо вперёд, + — влево от существа."""
    return math.degrees(math.atan2(p.x, -p.y))


MEAS = {}


def bake(name, fn, n, loop):
    act = bpy.data.actions.new(name)
    if rig.animation_data is None:
        rig.animation_data_create()
    rig.animation_data.action = act
    worst = 9.0
    prev = {}
    rec = []
    for f in range(n + 1):
        st = fn(f % n if loop else f)
        pose(st)
        mz = body_min_z()
        worst = min(worst, mz)
        if mz < -0.01:
            print("  below floor: %s f%d z=%.3f" % (name, f, mz))
        rec.append({"bladeL": PB["BladeL"].tail.copy(), "bladeR": PB["BladeR"].tail.copy(),
                    "bladeLm": PB["BladeL"].head.lerp(PB["BladeL"].tail, 0.6), "bladeRm": PB["BladeR"].head.lerp(PB["BladeR"].tail, 0.6),
                    "tail": [PB[t].tail.copy() for t in TAILB], "mz": mz,
                    "head": PB["Head"].head.copy(), "top": max(PB["Head"].head.z, PB["Neck"].head.z)})
        for pb in PB:
            pb.scale = (1, 1, 1)
            q = pb.rotation_quaternion.normalized()
            if pb.name in prev and prev[pb.name].dot(q) < 0:
                q.negate()
            prev[pb.name] = q.copy()
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if pb.name == "Body":
                pb.keyframe_insert("location", frame=f)
    act.use_fake_user = True
    MEAS[name] = rec
    return act, worst


ONLY = ARGS[ARGS.index("only") + 1].split(",") if "only" in ARGS else None
made = []
for name, fn, n, loop in CLIPS:
    if ONLY and name not in ONLY:
        continue
    act, worst = bake(name, fn, n, loop)
    made.append((name, act, n, loop))
    print("CLIP %-12s frames 0..%d (%.3f s) loop=%s  min_body_z=%.3f" % (name, n, n / FPS, loop, worst))
if rig.animation_data:
    rig.animation_data.action = None
reset()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Cutter_Anims.blend"))


def crossing(vals, lo, hi, target=0.0):
    """Дробный кадр, где ряд vals пересекает target на отрезке кадров [lo, hi]."""
    for f in range(lo, hi):
        a, b = vals[f] - target, vals[f + 1] - target
        if a == 0:
            return float(f)
        if a * b < 0:
            return f + a / (a - b)
    return None


def window(flags):
    fr = [f for f, ok in enumerate(flags) if ok]
    return (fr[0], fr[-1]) if fr else None


def ft(f, n):
    return "кадр %s / %.3f с / доля %.3f" % (("%.1f" % f) if f != int(f) else "%d" % f, f / FPS, f / n)


REPORT = []
if "Sweep" in MEAS:
    m = MEAS["Sweep"]
    azs = [az_of(r["bladeR"]) for r in m]
    imp = crossing(azs, 11, 26)
    win = window([11 <= f <= 26 and -60 <= az_of(m[f]["bladeR"]) <= 60 for f in range(len(m))])
    fi = int(round(imp))
    tip, mid = m[fi]["bladeR"], m[fi]["bladeRm"]
    EVENTS["Sweep"] += [("active_start", win[0]), ("impact", imp), ("active_end", win[1]), ("recovered", SW_N)]
    REPORT.append("Sweep: правый клинок проходит дугу от правого бока существа к левому (азимут + = влево от существа): "
                  "азимут острия %s° в кадре 11, %+.0f° в %d, %+.0f° в %d, %+.0f° в 25. Сектор ±60° перед существом — "
                  "кадры %d–%d (%.3f–%.3f с); центр удара (остриё прямо впереди) — кадр %.1f (%.3f с). "
                  "В момент удара остриё в (%.2f, %.2f, %.2f) м от корня (Unity), дальность по горизонтали %.2f м; "
                  "середина клинка на высоте %.2f м." % (
                      "%+.0f" % azs[11], azs[win[0]], win[0], azs[win[1]], win[1], azs[25], win[0], win[1],
                      win[0] / FPS, win[1] / FPS, imp, imp / FPS, *u(tip), V((tip.x, tip.y)).length, mid.z))
if "DoubleStrike" in MEAS:
    m = MEAS["DoubleStrike"]
    out = []
    for S, lo, hi in (("R", 4, 14), ("L", 11, 21)):
        xs = [r["blade" + S].x for r in m]
        imp = crossing(xs, lo, hi)
        win = window([lo <= f <= hi and abs(az_of(m[f]["blade" + S])) <= 50 and m[f]["blade" + S].z < 2.3
                      for f in range(len(m))])
        fi = int(round(imp))
        tip = m[fi]["blade" + S]
        EVENTS["DoubleStrike"] = EVENTS.get("DoubleStrike", []) + [("strike%s_start" % S, win[0]), ("impact_" + S, imp),
                                                                   ("strike%s_end" % S, win[1])]
        out.append("%s клинок: окно кадры %d–%d (%.3f–%.3f с), удар (остриё пересекает ось перед мордой) кадр %.1f "
                   "(%.3f с), остриё в (%.2f, %.2f, %.2f) м, дальность %.2f м" % (
                       "правый" if S == "R" else "левый", win[0], win[1], win[0] / FPS, win[1] / FPS, imp, imp / FPS,
                       *u(tip), V((tip.x, tip.y)).length))
    EVENTS["DoubleStrike"].append(("recovered", 34))
    REPORT.append("DoubleStrike: два косых удара сверху вниз — " + "; ".join(out) + ".")
if "Dash" in MEAS:
    m = MEAS["Dash"]
    tips = [u(r["bladeL"]) for r in m] + [u(r["bladeR"]) for r in m]
    REPORT.append("Dash: оба клинка выставлены вперёд; острия на %.2f–%.2f м впереди корня, высота %.2f–%.2f м, "
                  "разнесены на ±%.2f м. Шаг ног соответствует ≈ %.1f м/с (на месте; реальную скорость рывка задаёт код)."
                  % (min(t.z for t in tips), max(t.z for t in tips), min(t.y for t in tips), max(t.y for t in tips),
                     max(abs(t.x) for t in tips), DA_SPEED))
if "TailSweep" in MEAS:
    m = MEAS["TailSweep"]
    lowf = []
    for f, r in enumerate(m):
        segs = r["tail"][2:]                   # Tail3..Tail6 (концы)
        lowf.append(10 <= f <= 27 and max(p.z for p in segs) < 0.95 and min(p.z for p in segs) < 0.6)
    win = window(lowf)
    tip_r = [V((r["tail"][-1].x, r["tail"][-1].y)).length for r in m]
    angs = [az_of(r["tail"][-1]) for r in m]
    swept = 0.0
    for f in range(win[0], win[1]):
        d = angs[f + 1] - angs[f]
        d = (d + 180) % 360 - 180
        swept += d
    hz = [p.z for f in range(win[0], win[1] + 1) for p in m[f]["tail"][2:]]
    EVENTS["TailSweep"] = [("windup_end", 9), ("sweep_start", win[0]), ("sweep_end", win[1]), ("lands", 26),
                           ("recovered", TS_N)]
    REPORT.append("TailSweep: разворот вправо (по часовой, если смотреть сверху) на 360° в прыжке; хвост вытянут и "
                  "опущен. Хвост метёт кадры %d–%d (%.3f–%.3f с), за окно кончик проходит %.0f°; радиус кончика "
                  "%.2f–%.2f м от корня, вторая половина хвоста на высоте %.2f–%.2f м (голень/колено робота 0.1–0.6 м). "
                  "Приземление кадр 26 (%.3f с)." % (win[0], win[1], win[0] / FPS, win[1] / FPS, abs(swept),
                                                     min(tip_r[win[0]:win[1] + 1]), max(tip_r[win[0]:win[1] + 1]),
                                                     min(hz), max(hz), 26 / FPS))
if "Idle" in MEAS:
    r = MEAS["Idle"][0]
    REPORT.append("Idle: голова (основание черепа) на высоте %.2f м; острия клинков в (%.2f, %.2f, %.2f) и (%.2f, %.2f, %.2f) м."
                  % (r["head"].z, *u(r["bladeL"]), *u(r["bladeR"])))
for line in REPORT:
    print("MEAS", line)

if not ONLY:
    with open(os.path.join(HERE, "cutter_timings.md"), "w", encoding="utf-8") as fh:
        fh.write("# Тайминги клипов Резака (30 fps). Генерируется cutter_anims.py — не править руками.\n")
        fh.write("# Время события в долях клипа (для AnimationEvent / normalizedTime) = кадр / последний кадр.\n")
        fh.write("# Координаты — в локальных осях модели Unity: X вправо, Y вверх, Z вперёд; от корня (Root, в нуле).\n\n")
        fh.write("| клип | петля | кадров | длина, с | события (кадр / с / доля) |\n|---|---|---|---|---|\n")
        for name, fn, n, loop in CLIPS:
            ev = ", ".join("%s %s / %.3f / %.3f" % (k, ("%.1f" % f) if f != int(f) else "%d" % f, f / FPS, f / n)
                           for k, f in EVENTS.get(name, []))
            fh.write("| %s | %s | %d | %.3f | %s |\n" % (name, "да" if loop else "нет", n, n / FPS, ev or "—"))
        fh.write("\nWalk: ходьба на месте, цикл %.3f с, стопа в опоре %.3f с проезжает %.2f м -> скорость земли ≈ %.2f м/с.\n"
                 % (WALK_N / FPS, WALK_DUTY * WALK_N / FPS, WALK_D, WALK_SPEED))
        fh.write("Run: бег на месте, цикл %.3f с, стопа в опоре %.3f с проезжает %.2f м -> скорость земли ≈ %.2f м/с.\n"
                 % (RUN_N / FPS, RUN_DUTY * RUN_N / FPS, RUN_D, RUN_SPEED))
        fh.write("Dash: цикл %.3f с, стопа в опоре %.3f с проезжает %.2f м -> ≈ %.1f м/с.\n"
                 % (DA_N / FPS, DA_DUTY * DA_N / FPS, DA_D, DA_SPEED))
        for line in REPORT:
            fh.write(line + "\n")

# ================================================================ экспорт
if "noexport" not in ARGS:
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, act, n, loop in made:
        rig.animation_data.action = act
        sc.frame_start, sc.frame_end = 0, n
        for o in bpy.data.objects:
            o.select_set(o == rig)
        bpy.context.view_layer.objects.active = rig
        out = os.path.join(OUT_DIR, "Cutter@%s.fbx" % name)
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
    __name__ = "__cutter_anims__"
    exec(open(os.path.join(HERE, "render_cutter.py"), encoding="utf-8").read())
    setup_stage()
    for name, act, n, loop in made:
        rig.animation_data.action = act
        evs = [int(round(f)) for _, f in EVENTS.get(name, [])]
        frames = sorted(set([0, n // 4, n // 2, (3 * n) // 4, n] + evs))
        if len(frames) > 8:
            frames = sorted(set([0, n] + evs))[:8]
        yaw, scl, tgt = -55, 4.6, (0, 0.3, 1.15)
        if name == "TailSweep":
            yaw, scl, tgt = -20, 5.4, (0, 0.0, 1.0)
        paths = []
        for f in frames:
            sc.frame_set(f)
            paths.append(shoot(os.path.join(RENDER_DIR, "_a_%s_%d.png" % (name, f)), yaw, 14, tgt, scl, (420, 420)))
        sheet(paths, os.path.join(RENDER_DIR, "anim_%s.png" % name), 4)
        print("SHEET", name, frames)
        if name in ("Sweep", "DoubleStrike", "TailSweep", "Dash"):
            top = {"Sweep": [11, 13, 15, 17, 19, 21, 23, 25], "DoubleStrike": [3, 6, 8, 10, 12, 14, 16, 18],
                   "TailSweep": [9, 12, 14, 16, 18, 20, 22, 24], "Dash": [0, 6]}[name]
            paths = []
            for f in top:
                sc.frame_set(f)
                paths.append(shoot(os.path.join(RENDER_DIR, "_t_%s_%d.png" % (name, f)), 0, 62, (0, -0.4, 0.6), 5.4,
                                   (420, 420)))
            sheet(paths, os.path.join(RENDER_DIR, "top_%s.png" % name), 4)
