# Анимации «Регулятора». Запуск: blender -b Regulator.blend --python regulator_anims.py [-- norender] [-- noexport] [-- only A,B]
# Каркас — как у Резака (cutter_anims.py): поза = параметры корпуса/позвоночника/шеи/головы/ключиц/челюсти + цели:
# руки — двухзвенный IK до запястья (цель: ('c', p) в пространстве груди, Vector — мир, ('mix', a, b, t) — смесь),
# ноги — IK до скакательного сустава от «подушки» стопы и направления стопы (ноги с «высокой пяткой»).
# Тонкая рука умеет растягиваться (st["str"] — доля длины; суставы ArmThin_Lower/Hand смещаются, ключи location).
# Пальцы тонкой руки: st["fc"] — сгиб (град, + к ладони, - раскрыть), st["fs"] — веер.
# Корень (Root) всегда в нуле: перемещает существо код. Ходьба/бег/рывок — на месте.
# Соглашения: существо смотрит в -Y, его левая сторона +X. pitch>0 — нос вверх, yaw>0 — поворот влево, roll>0 — левым боком вниз.
import bpy, math, os, sys
from mathutils import Matrix, Vector, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "Enemies", "Regulator")
RENDER_DIR = os.path.join(HERE, "renders_regulator")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FPS = 30

sc = bpy.context.scene
sc.render.fps = FPS
rig = bpy.data.objects["Armature"]
body = bpy.data.objects["Regulator"]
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
SIDES = (("L", 1), ("R", -1))
UA = {"L": "ArmBig_Upper", "R": "ArmThin_Upper"}
FA = {"L": "ArmBig_Lower", "R": "ArmThin_Lower"}
HA = {"L": "ArmBig_Hand", "R": "ArmThin_Hand"}
CL = {"L": "ArmBig_Shoulder", "R": "ArmThin_Shoulder"}
SH0 = {S: H(UA[S]) for S, _ in SIDES}
EL0 = {S: H(FA[S]) for S, _ in SIDES}
W0 = {S: H(HA[S]) for S, _ in SIDES}
APOLE0 = {S: EL0[S] - (SH0[S] + W0[S]) / 2 for S, _ in SIDES}
L_UA = {S: (EL0[S] - SH0[S]).length for S, _ in SIDES}
L_FA = {S: (W0[S] - EL0[S]).length for S, _ in SIDES}
HIP0 = {S: H("Thigh_" + S) for S, _ in SIDES}
KN0 = {S: H("Shin_" + S) for S, _ in SIDES}
AN0 = {S: H("Foot_" + S) for S, _ in SIDES}
B0 = {S: H("Toe_" + S) for S, _ in SIDES}
FD0 = {S: (B0[S] - AN0[S]).normalized() for S, _ in SIDES}
L_FT = {S: (B0[S] - AN0[S]).length for S, _ in SIDES}
TD0 = {S: (T_("Toe_" + S) - H("Toe_" + S)).normalized() for S, _ in SIDES}
KPOLE0 = {S: KN0[S] - (HIP0[S] + AN0[S]) / 2 for S, _ in SIDES}
L_TH = {S: (KN0[S] - HIP0[S]).length for S, _ in SIDES}
L_SH = {S: (AN0[S] - KN0[S]).length for S, _ in SIDES}
FINGERS = ["ArmThin_Finger1", "ArmThin_Finger2", "ArmThin_Finger3", "ArmThin_Thumb"]
F_SPREAD = {"ArmThin_Finger1": -1.0, "ArmThin_Finger2": 0.0, "ArmThin_Finger3": 1.0, "ArmThin_Thumb": -0.6}
CLAW = 0.085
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


def orient(name, d1, up1, d0, up0, head=None):
    pb = PB[name]
    Rm = basis(d1, up1) @ basis(d0, up0).transposed()
    M = (Rm @ pb.bone.matrix_local.to_3x3()).to_4x4()
    M.translation = pb.head.copy() if head is None else V(head)
    pb.matrix = M
    upd()


def set_head(name, p):
    pb = PB[name]
    M = pb.matrix.copy()
    M.translation = V(p)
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
ROT_KEYS = ("pelvis", "spine", "chest", "neck", "head", "clL", "clR")
BONE_OF = {"pelvis": "Pelvis", "spine": "Spine", "chest": "Chest", "neck": "Neck", "head": "Head",
           "clL": CL["L"], "clR": CL["R"]}


def base():
    st = {"off": V((0, 0, 0)), "rot": V((0, 0, 0)), "jaw": 0.0, "floor": None, "str": 0.0, "fc": 0.0, "fs": 0.0,
          "wL": V((0, 0, 0)), "wR": V((0, 0, 0))}
    for k in ROT_KEYS:
        st[k] = V((0, 0, 0))
    for S, _ in SIDES:
        st["a" + S] = ("c", W0[S].copy())
        st["ap" + S] = APOLE0[S].copy()
        st["f" + S] = B0[S].copy()
        st["fd" + S] = FD0[S].copy()
        st["tf" + S] = 0.0
    return st


def resolve(t, Mb, Mc):
    if isinstance(t, tuple):
        if t[0] == "c":
            return Mc @ V(t[1])
        if t[0] == "b":
            return Mb @ V(t[1])
        if t[0] == "mix":
            return resolve(t[1], Mb, Mc).lerp(resolve(t[2], Mb, Mc), t[3])
    return V(t)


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
        W = resolve(st["a" + S], Mb, Mc)
        Sh = PB[UA[S]].head.copy()
        pole = Rc @ V(st["ap" + S])
        s = 1.0 + (st["str"] if S == "R" else 0.0)
        E, W = two_bone(Sh, L_UA[S] * s, L_FA[S] * s, W, pole)
        pv = E - (Sh + W) / 2
        if pv.length < 1e-4:
            pv = pole
        orient(UA[S], E - Sh, pv, EL0[S] - SH0[S], APOLE0[S])
        orient(FA[S], W - E, pv, W0[S] - EL0[S], APOLE0[S], E if S == "R" else None)
        if S == "R":
            set_head(HA[S], W)
        lrot(HA[S], st["w" + S])
        # нога
        Bt = resolve(st["f" + S], Mb, Mc)
        fd = V(st["fd" + S]).normalized()
        An = Bt - fd * L_FT[S]
        Hp = PB["Thigh_" + S].head.copy()
        pole = st.get("kp" + S, Rp @ KPOLE0[S])
        Kn, An = two_bone(Hp, L_TH[S], L_SH[S], An, pole)
        pv = Kn - (Hp + An) / 2
        if pv.length < 1e-4:
            pv = pole
        orient("Thigh_" + S, Kn - Hp, pv, KN0[S] - HIP0[S], KPOLE0[S])
        orient("Shin_" + S, An - Kn, pv, AN0[S] - KN0[S], KPOLE0[S])
        orient("Foot_" + S, fd, Z, FD0[S], Z)
        Rfoot = basis(fd, Z) @ basis(FD0[S], Z).transposed()
        td = TD0[S].lerp(Rfoot @ TD0[S], st["tf" + S])
        orient("Toe_" + S, td, Z, TD0[S], Z)
    fc, fs = st["fc"], st["fs"]
    for fn in FINGERS:
        k = st.get("fcx", {}).get(fn, 0.0)
        for i in range(3):
            c = (fc + k) * (0.8, 1.0, 0.9)[i]
            q = Quaternion((1, 0, 0), rad(c))
            if i == 0:
                q = q @ Quaternion((0, 0, 1), rad(fs * F_SPREAD[fn]))
            PB["%s_%d" % (fn, i + 1)].rotation_quaternion = q
    upd()


def body_min_z():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    mz = min((body.matrix_world @ v.co).z for v in me.vertices)
    ev.to_mesh_clear()
    return mz


def pose(st):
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
    if isinstance(a, tuple) or isinstance(b, tuple):
        if isinstance(a, tuple) and isinstance(b, tuple) and a[0] == b[0] == "c":
            return ("c", V(a[1]).lerp(V(b[1]), t))
        return ("mix", a, b, t)
    if isinstance(a, Vector):
        return a.lerp(V(b), t)
    return a + (b - a) * t


def trk(keys, f):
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
        if k in b and a[k] is not None and b[k] is not None and not isinstance(a[k], (str, bool, dict)):
            o[k] = _lerp(a[k], b[k], t)
        else:
            o[k] = a[k] if t < 0.5 else b.get(k, a[k])
    for k in b:
        if k not in o:
            o[k] = b[k]
    return o


def seq(keys, f):
    if f <= keys[0][0]:
        return dict(keys[0][1])
    for a, b in zip(keys[:-1], keys[1:]):
        if f <= b[0]:
            t = (f - a[0]) / max(b[0] - a[0], 1e-6)
            return blend(a[1], b[1], EASE[b[2] if len(b) > 2 else "s"](t))
    return dict(keys[-1][1])


def wave(f, n, k=1, ph=0.0):
    return math.sin(2 * math.pi * (k * f / n + ph))


def spike_t(f, t0, up=2, down=5):
    x = f - t0
    if x < 0 or x > up + down:
        return 0.0
    return sm(x / up) if x < up else 1 - sm((x - up) / down)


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


def foot_dir(S, pitch, yaw=0.0):
    """pitch>0 — пятка (скакательный сустав) выше, <0 — ниже."""
    return Matrix.Rotation(rad(yaw), 3, "Z") @ Matrix.Rotation(rad(pitch), 3, "X") @ FD0[S]


def plus(t, d):
    """Сдвиг цели руки."""
    if isinstance(t, tuple) and t[0] == "c":
        return ("c", V(t[1]) + V(d))
    return V(t) + V(d)


# ================================================================ клипы
CLIPS, EVENTS, NOTES = [], {}, {}


def clip(name, n, loop):
    def deco(fn):
        CLIPS.append((name, fn, n, loop))
        return fn
    return deco


def stance():
    """Сутулая стойка: тяжёлая левая рука тянет плечо вниз, голова вперёд и чуть набок."""
    st = base()
    st["off"] = V((0, 0.0, -0.04))
    st["rot"] = ev3(-5, 3, 0)
    st["spine"] = e3(-2)
    st["chest"] = e3(-3)
    st["neck"] = e3(4)
    st["head"] = e3(7, -4, 4)
    st["jaw"] = 4.0
    st["aL"] = ("c", W0["L"] + V((0.02, -0.08, 0.06)))
    st["aR"] = ("c", W0["R"] + V((-0.03, -0.10, 0.06)))
    st["clL"] = clav(1, -3, 2)
    st["clR"] = clav(-1, 2, 4)
    st["fL"] = B0["L"] + V((0.02, -0.10, 0))
    st["fR"] = B0["R"] + V((-0.02, 0.10, 0))
    st["fdL"] = foot_dir("L", 0, 6)
    st["fdR"] = foot_dir("R", 0, -8)
    st["fc"] = 5.0
    st["fs"] = 4.0
    return st


STANCE = stance()

# ---------------------------------------------------------------- Idle: тяжёлое дыхание, подёргивания пальцев и головы
IDLE_N = 90


@clip("Idle", IDLE_N, True)
def c_idle(f):
    st = stance()
    br = wave(f, IDLE_N, 2)
    tw = spike_t(f, 56, 1, 7)
    st["off"] = st["off"] + V((0.01 * wave(f, IDLE_N), 0, 0.015 * br))
    st["chest"] = st["chest"] + e3(2.5 * br)
    st["spine"] = st["spine"] + e3(-1.0 * br, 1.5 * wave(f, IDLE_N))
    st["neck"] = st["neck"] + e3(-1.5 * br, 3 * wave(f, IDLE_N, 1, 0.1))
    st["head"] = st["head"] + e3(2 * br + 4 * tw, 5 * wave(f, IDLE_N, 1, 0.25) - 14 * tw, 4 * wave(f, IDLE_N, 1, 0.5) + 10 * tw)
    st["jaw"] = 4 + 3 * (0.5 + 0.5 * br) + 6 * tw
    st["clL"] = st["clL"] + clav(1, 2 * br)
    st["clR"] = st["clR"] + clav(-1, 2 * br)
    st["aL"] = plus(st["aL"], (0.01 * br, 0.02 * wave(f, IDLE_N, 1, 0.3), -0.015 * br))
    st["aR"] = plus(st["aR"], (-0.01 * br, 0.025 * wave(f, IDLE_N, 1, 0.6), 0.01 * br))
    st["fc"] = 6 + 14 * max(0.0, wave(f, IDLE_N, 3, 0.2)) ** 4
    st["fcx"] = {fn: 7 * wave(f, IDLE_N, 5, 0.27 * i) for i, fn in enumerate(FINGERS)}
    return st


# ---------------------------------------------------------------- Walk: тяжёлая, чуть заваливающаяся влево походка
WALK_N, WALK_DUTY, WALK_D, WALK_LIFT = 40, 0.62, 0.75, 0.15
WALK_SPEED = WALK_D / (WALK_DUTY * WALK_N / FPS)


def foot_cycle(ph, D, duty, lift, heel=20, toe_up=10, yc=0.0):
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


def legs_cycle(st, ph, D, duty, lift, yc=0.0, width=0.0, heel=20, toe_up=10):
    for S, sx, o in (("L", 1, 0.0), ("R", -1, 0.5)):
        y, z, p, fol = foot_cycle(ph + o, D, duty, lift, heel, toe_up, yc)
        st["f" + S] = V((B0[S].x + sx * width, B0[S].y + y, B0[S].z + z))
        st["fd" + S] = foot_dir(S, p, sx * 5)
        st["tf" + S] = fol


@clip("Walk", WALK_N, True)
def c_walk(f):
    st = stance()
    ph = f / WALK_N
    c1 = math.cos(2 * math.pi * ph)
    legs_cycle(st, ph, WALK_D, WALK_DUTY, WALK_LIFT, 0.0, 0.01)
    sway = math.cos(2 * math.pi * (ph - 0.31))
    bob = math.cos(4 * math.pi * (ph - 0.08))
    st["off"] = V((0.04 * sway, 0.0, -0.06 - 0.03 * bob))
    st["rot"] = ev3(-8 + 1.5 * bob, 3 + 3 * sway, -5 * c1)
    st["spine"] = e3(-2, 3 * c1)
    st["chest"] = e3(-3, 6 * c1, -2 * sway)
    st["neck"] = e3(5 - 1.5 * bob, -4 * c1)
    st["head"] = e3(8, -2 * c1, 4)
    st["aL"] = ("c", W0["L"] + V((0.03, -0.06 + 0.13 * c1, 0.06 + 0.06 * max(0.0, -c1))))
    c2 = math.cos(2 * math.pi * (ph - 0.12))       # тонкая рука болтается с запаздыванием
    st["aR"] = ("c", W0["R"] + V((-0.03, -0.08 - 0.17 * c2, 0.06 + 0.07 * max(0.0, c2))))
    st["clL"] = clav(1, -3, 2 - 4 * c1)
    st["clR"] = clav(-1, 2, 4 + 5 * c2)
    st["fc"] = 6 + 4 * math.sin(2 * math.pi * ph)
    return st


EVENTS["Walk"] = [("footdown_L", 0), ("footdown_R", WALK_N // 2)]

# ---------------------------------------------------------------- Run: грузный бег, большая рука качается, тонкая волочится сзади
RUN_N, RUN_DUTY, RUN_D, RUN_LIFT = 24, 0.38, 1.2, 0.28
RUN_SPEED = RUN_D / (RUN_DUTY * RUN_N / FPS)


@clip("Run", RUN_N, True)
def c_run(f):
    st = stance()
    ph = f / RUN_N
    c1 = math.cos(2 * math.pi * ph)
    legs_cycle(st, ph, RUN_D, RUN_DUTY, RUN_LIFT, -0.06, 0.0, 25, 14)
    st["off"] = V((0.02 * math.cos(2 * math.pi * (ph - 0.2)), 0.0, -0.13 + 0.05 * math.cos(4 * math.pi * (ph - 0.33))))
    st["rot"] = ev3(-20, 4, -7 * c1)
    st["spine"] = e3(-3, 5 * c1)
    st["chest"] = e3(-4, 9 * c1)
    st["neck"] = e3(16, -6 * c1)
    st["head"] = e3(10, -3 * c1, 3)
    st["jaw"] = 12 + 5 * math.cos(4 * math.pi * ph)
    st["aL"] = ("c", W0["L"] + V((0.06, -0.10 + 0.28 * c1, 0.14 + 0.2 * max(0.0, -c1))))
    st["aR"] = ("c", arm_pt("R", -150 + 12 * c1, -55 + 6 * math.cos(4 * math.pi * ph), 0.95))
    st["apR"] = V((-1.0, 0.0, 0.3))
    st["clL"] = clav(1, -1, 2 - 6 * c1)
    st["clR"] = clav(-1, 2, -6)
    st["fc"] = 20.0
    return st


EVENTS["Run"] = [("footdown_L", 0), ("footdown_R", RUN_N // 2)]

# ---------------------------------------------------------------- Roar: откинулся, руки в стороны — рёв вперёд с дрожью
ROAR_N = 60


def roar_rear():
    st = stance()
    st["off"] = V((0, 0.08, 0.02))
    st["rot"] = ev3(10, 0, 0)
    st["chest"] = e3(10)
    st["neck"] = e3(-12)
    st["head"] = e3(-10)
    st["jaw"] = 14.0
    st["aL"] = ("c", arm_pt("L", 80, 5, 0.85))
    st["aR"] = ("c", arm_pt("R", -85, 25, 0.95))
    st["clL"] = clav(1, 12, -6)
    st["clR"] = clav(-1, 12, -6)
    st["fc"] = -15.0
    st["fs"] = 18.0
    return st


def roar_pose():
    st = stance()
    st["off"] = V((0, -0.12, -0.10))
    st["rot"] = ev3(-18, 0, 0)
    st["spine"] = e3(-6)
    st["chest"] = e3(-6)
    st["neck"] = e3(14)
    st["head"] = e3(22)
    st["jaw"] = 38.0
    st["aL"] = ("c", arm_pt("L", 62, -25, 0.9))
    st["aR"] = ("c", arm_pt("R", -60, -18, 1.0))
    st["clL"] = clav(1, 8, 10)
    st["clR"] = clav(-1, 8, 10)
    st["fL"] = B0["L"] + V((0.04, -0.22, 0))
    st["fR"] = B0["R"] + V((-0.04, 0.12, 0))
    st["fc"] = -20.0
    st["fs"] = 22.0
    return st


ROAR_REAR, ROAR_P = roar_rear(), roar_pose()


@clip("Roar", ROAR_N, False)
def c_roar(f):
    st = seq([(0, STANCE), (12, ROAR_REAR, "o"), (18, ROAR_P, "i"), (48, ROAR_P), (60, STANCE, "s")], f)
    tr = cl((f - 17) / 2) * (1 - cl((f - 46) / 4))
    st["head"] = st["head"] + e3(2 * tr * math.sin(f * 2.9), 4 * tr * math.sin(f * 1.7), 3 * tr * math.sin(f * 2.3))
    st["chest"] = st["chest"] + e3(1.5 * tr * math.sin(f * 2.3))
    st["off"] = st["off"] + V((0, 0, 0.006 * tr * math.sin(f * 3.1)))
    st["jaw"] = st["jaw"] + 3 * tr * math.sin(f * 2.1)
    st["fcx"] = {fn: 10 * tr * math.sin(f * 1.3 + i) for i, fn in enumerate(FINGERS)}
    # шаг левой ногой вперёд при рёве и обратно
    for S, a, b in (("L", 12, 18),):
        u = cl((f - a) / (b - a))
        st["fL"] = STANCE["fL"].lerp(ROAR_P["fL"], sm(u)) + V((0, 0, 0.08 * math.sin(math.pi * u)))
    if f > 50:
        u = cl((f - 50) / 8)
        st["fL"] = ROAR_P["fL"].lerp(STANCE["fL"], sm(u)) + V((0, 0, 0.08 * math.sin(math.pi * u)))
    return st


EVENTS["Roar"] = [("rear", 12), ("roar_start", 18), ("roar_end", 48), ("recovered", ROAR_N)]

# ---------------------------------------------------------------- HeavySlam: долгий замах, удар в пол, кулак застрял (~1.5 с), выдернул
SL_N = 110
SL_IMPACT_KEY = 31
SL_STUCK_END = 78
SL_WRIST = V((0.36, -0.98, 0.18))      # запястье в момент удара (кулак уходит в пол)


def sl_up(k=1.0):
    st = stance()
    st["off"] = V((0, 0.12, 0.0))
    st["rot"] = ev3(8, -3, 12 * k)
    st["spine"] = e3(4)
    st["chest"] = e3(8, 6)
    st["neck"] = e3(-6)
    st["head"] = e3(-4, -8)
    st["jaw"] = 14.0
    st["aL"] = ("c", arm_pt("L", 22, 80, 0.9))
    st["apL"] = V((1.0, 0.3, 0.0))
    st["clL"] = clav(1, 16, -4)
    st["aR"] = ("c", arm_pt("R", -70, -10, 0.85))
    st["clR"] = clav(-1, 4, -4)
    st["fL"] = B0["L"] + V((0.04, -0.30, 0))
    st["fR"] = B0["R"] + V((-0.03, 0.22, 0))
    st["fdR"] = foot_dir("R", 18, -8)
    st["fc"] = 0.0
    st["fs"] = 12.0
    return st


def sl_hit():
    st = sl_up()
    st["off"] = V((0.02, -0.20, -0.58))
    st["rot"] = ev3(-36, 6, -10)
    st["spine"] = e3(-6)
    st["chest"] = e3(-6, -4)
    st["neck"] = e3(18)
    st["head"] = e3(10)
    st["jaw"] = 30.0
    st["aL"] = SL_WRIST.copy()
    st["apL"] = V((1.0, 0.3, 0.2))
    st["clL"] = clav(1, 2, 14)
    st["aR"] = V((-0.62, -0.78, 0.14))          # тонкая рука упирается в пол
    st["apR"] = V((-1.0, 0.4, 0.0))
    st["clR"] = clav(-1, 0, 8)
    st["fL"] = B0["L"] + V((0.04, -0.38, 0))
    st["fc"] = 30.0
    st["fs"] = 14.0
    return st


SL_UP, SL_TREM, SL_HIT = sl_up(), sl_up(), sl_hit()
SL_TREM["chest"] = e3(10, 8)
SL_TREM["aL"] = ("c", arm_pt("L", 18, 84, 0.92))


def sl_pull():
    st = stance()
    st["off"] = V((0, 0.12, -0.08))
    st["rot"] = ev3(4, -2, 8)
    st["chest"] = e3(6)
    st["neck"] = e3(-4)
    st["head"] = e3(-6)
    st["jaw"] = 26.0
    st["aL"] = ("c", arm_pt("L", 38, 15, 0.8))
    st["apL"] = V((1.0, 0.3, 0.0))
    st["aR"] = ("c", arm_pt("R", -70, -20, 0.85))
    st["fL"] = B0["L"] + V((0.04, -0.30, 0))
    st["fR"] = B0["R"] + V((-0.03, 0.22, 0))
    st["fc"] = 10.0
    return st


SL_PULL = sl_pull()


@clip("HeavySlam", SL_N, False)
def c_slam(f):
    st = seq([(0, STANCE), (20, SL_UP, "o"), (27, SL_TREM, "s"), (SL_IMPACT_KEY, SL_HIT, "i"), (SL_STUCK_END, SL_HIT),
              (84, SL_PULL, "o"), (SL_N, STANCE, "s")], f)
    tr = cl((f - 20) / 2) * (1 - cl((f - 27) / 1))           # дрожь в верхней точке замаха
    st["chest"] = st["chest"] + e3(1.2 * tr * math.sin(f * 3.3), 1.5 * tr * math.sin(f * 2.1))
    if SL_IMPACT_KEY <= f <= SL_STUCK_END:
        # отдача удара и три рывка: пытается выдернуть застрявший кулак (грудь открыта)
        jolt = spike_t(f, SL_IMPACT_KEY, 1, 4)
        tug = spike_t(f, 44, 3, 6) + spike_t(f, 57, 3, 6) * 1.1 + spike_t(f, 69, 3, 6) * 1.25
        st["off"] = st["off"] + V((0, 0.05 * tug, -0.04 * jolt + 0.03 * tug))
        st["rot"] = st["rot"] + ev3(5 * tug + 2 * jolt, 0, 2 * tug)
        st["chest"] = st["chest"] + e3(5 * tug, 0, 0)
        st["neck"] = st["neck"] + e3(-4 * tug, 6 * math.sin(f * 0.9) * cl((f - 36) / 6))
        st["jaw"] = st["jaw"] - 8 + 18 * tug
        st["fc"] = 30 + 12 * tug
    # шаги: левая нога вперёд в замахе, правая назад
    return st


EVENTS["HeavySlam"] = [("windup_start", 0), ("windup_peak", 20)]

# ---------------------------------------------------------------- DoubleSweep: широкая дуга большой рукой влево->вправо, затем обратно дальше
DS_N = 64
DS_AZ = [(0, 30), (12, 110), (14, 105, "i"), (21, -60, "l"), (24, -75, "o"), (28, -70), (30, -65, "i"), (37, 100, "l"),
         (41, 115, "o"), (64, 30, "s")]
DS_EL = [(0, -60), (12, -5), (17, -20), (24, -8), (30, -8), (34, -22), (41, -8), (64, -60)]
DS_EX = [(0, 0.85), (12, 0.85), (17, 0.97), (24, 0.9), (30, 0.9), (34, 1.0), (41, 0.92), (64, 0.85)]
DS_TW = [(0, 0), (12, 32), (14, 30, "i"), (21, -28, "l"), (24, -34, "o"), (28, -32), (30, -30, "i"), (37, 30, "l"),
         (41, 36, "o"), (64, 0, "s")]
DS_W = [(0, 0.0), (8, 1.0), (50, 1.0), (64, 0.0)]


def ds_wrist(f):
    return arm_pt("L", trk(DS_AZ, f), trk(DS_EL, f), trk(DS_EX, f))


@clip("DoubleSweep", DS_N, False)
def c_dsweep(f):
    st = stance()
    tw = trk(DS_TW, f)
    w = trk(DS_W, f)
    st["off"] = V((0, trk([(0, 0), (26, 0.03), (34, -0.30), (44, -0.28), (64, 0)], f),
                   trk([(0, -0.04), (12, -0.08), (17, -0.12), (24, -0.08), (30, -0.08), (34, -0.16), (44, -0.12),
                        (64, -0.04)], f)))
    st["rot"] = ev3(trk([(0, -5), (12, -6), (17, -14), (24, -10), (30, -10), (34, -20), (44, -14), (64, -5)], f),
                    3, 0.5 * tw)
    st["spine"] = e3(-2, 0.25 * tw)
    st["chest"] = e3(-3, 0.35 * tw)
    st["neck"] = e3(5, -0.6 * tw)
    st["head"] = e3(8, -0.3 * tw, 2)
    st["jaw"] = 6 + 18 * spike_t(f, 15, 2, 8) + 24 * spike_t(f, 32, 2, 10)
    st["aL"] = ("mix", STANCE["aL"], ("c", ds_wrist(f)), sm(w))
    st["apL"] = APOLE0["L"].lerp(V((0.6, 0.6, -0.5)), w)
    st["clL"] = clav(1, trk([(0, -3), (12, 8), (21, 2), (28, 6), (37, 2), (64, -3)], f),
                     trk([(0, 2), (12, -14), (21, 16), (28, 14), (37, -10), (64, 2)], f))
    st["aR"] = ("mix", STANCE["aR"], ("c", arm_pt("R", -95 - 0.6 * tw, -25, 0.85)), sm(w))
    # шаг левой ногой вперёд перед вторым, более дальним взмахом, и возврат
    u1 = cl((f - 26) / 6)
    u2 = cl((f - 48) / 8)
    fwd = sm(u1) - sm(u2)
    st["fL"] = STANCE["fL"] + V((0.02, -0.36 * fwd, 0.10 * (math.sin(math.pi * u1) + math.sin(math.pi * u2))))
    st["tfL"] = math.sin(math.pi * u1) + math.sin(math.pi * u2)
    st["fc"] = 10.0
    return st


# ---------------------------------------------------------------- DashWindup: пригнулся, левое плечо (пластины) вперёд
DW_N = 18


def coil_pose():
    st = stance()
    st["off"] = V((0, 0.10, -0.28))
    st["rot"] = ev3(-28, 2, -22)
    st["spine"] = e3(-6, -6)
    st["chest"] = e3(-6, -8)
    st["neck"] = e3(24, 16)
    st["head"] = e3(10, 8)
    st["jaw"] = 20.0
    st["aL"] = ("c", arm_pt("L", 12, 8, 0.55))
    st["apL"] = V((1.0, 0.0, -0.3))
    st["clL"] = clav(1, 4, 14)
    st["aR"] = ("c", arm_pt("R", -125, -45, 0.92))
    st["apR"] = V((-1.0, 0.0, 0.3))
    st["clR"] = clav(-1, 4, -8)
    st["fL"] = B0["L"] + V((0.04, -0.25, 0))
    st["fR"] = B0["R"] + V((-0.04, 0.35, 0))
    st["fdR"] = foot_dir("R", 28, -6)
    st["fc"] = 25.0
    return st


COIL = coil_pose()


@clip("DashWindup", DW_N, False)
def c_dash_windup(f):
    st = blend(STANCE, COIL, EASE["o"](f / 14))
    u = cl(f / 9)
    st["fR"] = STANCE["fR"].lerp(COIL["fR"], sm(u)) + V((0, 0, 0.1 * math.sin(math.pi * u)))
    st["tfR"] = math.sin(math.pi * u)
    tr = cl((f - 12) / 3)
    st["off"] = st["off"] + V((0.006 * tr * math.sin(f * 3.1), 0, 0.005 * tr * math.sin(f * 4.3)))
    return st


EVENTS["DashWindup"] = [("coiled", 14), ("release", DW_N)]

# ---------------------------------------------------------------- Dash: таран левым плечом (петля)
DA_N, DA_DUTY, DA_D, DA_LIFT = 14, 0.34, 1.2, 0.28
DA_SPEED = DA_D / (DA_DUTY * DA_N / FPS)


@clip("Dash", DA_N, True)
def c_dash(f):
    st = coil_pose()
    ph = f / DA_N
    c1 = math.cos(2 * math.pi * ph)
    c2 = math.cos(4 * math.pi * (ph - 0.33))
    legs_cycle(st, ph, DA_D, DA_DUTY, DA_LIFT, -0.08, 0.0, 30, 16)
    st["off"] = V((0, -0.02, -0.22 + 0.04 * c2))
    st["rot"] = ev3(-30, 2, -20 - 4 * c1)
    st["spine"] = e3(-6, -6 + 3 * c1)
    st["chest"] = e3(-6, -8 + 4 * c1)
    st["jaw"] = 26 + 4 * c2
    st["aL"] = ("c", arm_pt("L", 12, 10 + 3 * c2, 0.55))
    st["aR"] = ("c", arm_pt("R", -140 + 8 * c1, -45, 0.95))
    return st


# ---------------------------------------------------------------- DashEnd: тормозит ногами и кулаком по полу после промаха
DE_N = 30


def brake_pose():
    st = stance()
    st["off"] = V((0, 0.12, -0.30))
    st["rot"] = ev3(4, 4, -10)
    st["spine"] = e3(2)
    st["chest"] = e3(-2, -4)
    st["neck"] = e3(6)
    st["head"] = e3(4)
    st["jaw"] = 18.0
    st["aL"] = V((0.66, -0.62, 0.24))           # кулак волочится по полу
    st["apL"] = V((1.0, 0.3, 0.0))
    st["aR"] = ("c", arm_pt("R", -95, 5, 0.9))
    st["fc"] = -10.0
    st["fs"] = 16.0
    st["fL"] = B0["L"] + V((0.04, -0.45, 0))
    st["fR"] = B0["R"] + V((-0.05, -0.08, 0))
    st["fdL"] = foot_dir("L", -12, 8)
    return st


BRAKE = brake_pose()


@clip("DashEnd", DE_N, False)
def c_dash_end(f):
    d0 = c_dash(0)
    if f <= 6:
        st = blend(d0, BRAKE, EASE["o"](f / 6))
        st["tfL"] = st["tfR"] = 0.0
        return st
    st = blend(BRAKE, STANCE, EASE["s"]((f - 10) / (DE_N - 10)))
    for S, a, b in (("L", 12, 18), ("R", 17, 23)):
        u = cl((f - a) / (b - a))
        st["f" + S] = BRAKE["f" + S].lerp(STANCE["f" + S], sm(u)) + V((0, 0, 0.1 * math.sin(math.pi * u)))
        st["fd" + S] = BRAKE["fd" + S].lerp(STANCE["fd" + S], sm(u))
        st["tf" + S] = math.sin(math.pi * u)
    st["off"] = st["off"] + V((0, 0, -0.03 * spike_t(f, 6, 2, 6)))
    return st


EVENTS["DashEnd"] = [("planted", 6), ("recovered", DE_N)]

# ---------------------------------------------------------------- WallStun: врезался в стену — отшатнулся, оглушён (~2 с), пришёл в себя
WS_N = 84
WS_DAZE0, WS_DAZE1 = 16, 72


def ws_impact():
    st = stance()
    st["off"] = V((0, 0.14, -0.05))
    st["rot"] = ev3(16, -6, 8)
    st["spine"] = e3(6)
    st["chest"] = e3(10, 4)
    st["neck"] = e3(-20)
    st["head"] = e3(-25, 10, -10)
    st["jaw"] = 30.0
    st["aL"] = ("c", W0["L"] + V((0.18, 0.15, 0.25)))
    st["aR"] = ("c", arm_pt("R", -80, 20, 0.9))
    st["fc"] = -20.0
    st["fs"] = 20.0
    return st


def ws_daze(f):
    st = stance()
    w = 2 * math.pi * (f - WS_DAZE0) / 56
    st["off"] = V((0.035 * math.sin(w), 0.16, -0.12 - 0.015 * math.sin(2 * w)))
    st["rot"] = ev3(-10 + 3 * math.sin(2 * w), 5 * math.sin(w), 6 * math.sin(w + 0.7))
    st["spine"] = e3(-3)
    st["chest"] = e3(-6, 3 * math.sin(w))
    st["neck"] = e3(-14 + 6 * math.sin(1.5 * w), 10 * math.sin(w + 1.0))
    st["head"] = e3(-8 + 9 * math.sin(1.5 * w), 15 * math.cos(1.5 * w), 13 * math.sin(1.5 * w + 0.5))
    st["jaw"] = 22 + 6 * math.sin(2 * w)
    st["aL"] = ("c", W0["L"] + V((0.06 + 0.03 * math.sin(w), 0.04, -0.04)))
    st["aR"] = ("c", W0["R"] + V((-0.02 + 0.03 * math.sin(w + 0.5), 0.03 + 0.03 * math.sin(w), -0.05)))
    st["clL"] = clav(1, -6, 0)
    st["clR"] = clav(-1, -3, 0)
    st["fL"] = B0["L"] + V((0.02, 0.08, 0))
    st["fR"] = B0["R"] + V((-0.03, 0.24, 0))
    st["fc"] = 15 + 14 * max(0.0, math.sin(3 * w)) ** 6
    return st


WS_IMP = ws_impact()


@clip("WallStun", WS_N, False)
def c_wallstun(f):
    if f <= 4:
        return blend(STANCE, WS_IMP, EASE["o"](f / 4))
    if f <= WS_DAZE0:
        st = blend(WS_IMP, ws_daze(WS_DAZE0), EASE["s"]((f - 4) / (WS_DAZE0 - 4)))
        for S, a, b in (("R", 4, 10), ("L", 9, 15)):                 # два шага назад
            u = cl((f - a) / (b - a))
            tgt = ws_daze(WS_DAZE0)["f" + S]
            st["f" + S] = STANCE["f" + S].lerp(tgt, sm(u)) + V((0, 0, 0.09 * math.sin(math.pi * u)))
            st["tf" + S] = math.sin(math.pi * u)
        return st
    if f <= WS_DAZE1:
        return ws_daze(f)
    st = blend(ws_daze(WS_DAZE1), STANCE, EASE["s"]((f - WS_DAZE1) / (WS_N - WS_DAZE1)))
    st["head"] = st["head"] + e3(0, 14 * spike_t(f, WS_DAZE1, 3, 5) - 10 * spike_t(f, WS_DAZE1 + 4, 2, 4))  # трясёт головой
    for S, a, b in (("R", 73, 79), ("L", 77, 83)):
        u = cl((f - a) / (b - a))
        st["f" + S] = ws_daze(WS_DAZE1)["f" + S].lerp(STANCE["f" + S], sm(u)) + V((0, 0, 0.08 * math.sin(math.pi * u)))
        st["tf" + S] = math.sin(math.pi * u)
    return st


EVENTS["WallStun"] = [("impact", 0), ("dazed_start", WS_DAZE0), ("dazed_end", WS_DAZE1), ("recovered", WS_N)]

# ---------------------------------------------------------------- захват: GrabReach / GrabHold / GrabPunch / GrabThrow / GrabBreak
HOLD_N = 40
HOLD_WRIST = V((-0.30, -0.98, 1.64))


def hold_pose(f=0.0):
    st = stance()
    ph = f / HOLD_N
    st["off"] = V((0, -0.05, -0.06 + 0.01 * math.sin(4 * math.pi * ph)))
    st["rot"] = ev3(-8, 2, 6)
    st["spine"] = e3(-2, 3)
    st["chest"] = e3(-3 + 1.5 * math.sin(4 * math.pi * ph), 4)
    st["neck"] = e3(10, -6)
    st["head"] = e3(6, -10 + 4 * math.sin(2 * math.pi * ph), 14 + 4 * math.sin(2 * math.pi * (ph + 0.2)))   # разглядывает
    st["jaw"] = 8 + 4 * math.sin(2 * math.pi * (ph + 0.4))
    st["aR"] = HOLD_WRIST + V((0.015 * math.sin(4 * math.pi * ph), 0.0, 0.025 * math.sin(2 * math.pi * ph)))
    st["apR"] = V((-0.8, 0.3, -0.6))
    st["wR"] = e3(0, 0, 0)
    st["clR"] = clav(-1, 6, 14)
    st["fc"] = 50 + 4 * math.sin(4 * math.pi * ph)
    st["fs"] = 2.0
    st["aL"] = ("c", arm_pt("L", 35, -30, 0.7))
    st["apL"] = V((1.0, 0.4, 0.0))
    st["fL"] = B0["L"] + V((0.03, -0.14, 0))
    st["fR"] = B0["R"] + V((-0.03, -0.02, 0))
    return st


HOLD = hold_pose(0)
GR_N = 26
GR_GRAB = 12


def gr_coil():
    st = stance()
    st["off"] = V((0, 0.04, -0.06))
    st["rot"] = ev3(-4, 2, -8)
    st["aR"] = ("c", arm_pt("R", -60, -15, 0.6))
    st["clR"] = clav(-1, 4, -10)
    st["fc"] = -10.0
    st["fs"] = 15.0
    st["jaw"] = 10.0
    return st


def gr_ext():
    st = stance()
    st["off"] = V((0, -0.50, -0.17))
    st["rot"] = ev3(-22, 0, 10)
    st["spine"] = e3(-4, 2)
    st["chest"] = e3(-4, 2)
    st["neck"] = e3(16, -10)
    st["head"] = e3(8, -6)
    st["jaw"] = 26.0
    st["aR"] = ("c", arm_pt("R", -4, 20, 1.22))
    st["apR"] = V((-0.6, 0.2, -1.0))
    st["str"] = 0.22
    st["clR"] = clav(-1, 6, 22)
    st["fc"] = -28.0
    st["fs"] = 22.0
    st["aL"] = ("c", arm_pt("L", 60, -40, 0.8))
    st["fR"] = B0["R"] + V((-0.02, -0.45, 0))
    st["fL"] = B0["L"] + V((0.02, 0.14, 0))
    st["fdL"] = foot_dir("L", 22, 6)
    return st


GR_COIL, GR_EXT = gr_coil(), gr_ext()


@clip("GrabReach", GR_N, False)
def c_grab_reach(f):
    st = seq([(0, STANCE), (4, GR_COIL, "s"), (10, GR_EXT, "o"), (GR_GRAB + 1, GR_EXT), (GR_N, HOLD, "s")], f)
    st["fc"] = trk([(0, 5), (4, -10), (10, -4), (11, -4), (GR_GRAB + 1, 55, "o"), (GR_N, HOLD["fc"])], f)
    st["fs"] = trk([(0, 4), (4, 15), (10, 16), (11, 16), (GR_GRAB + 1, 0), (GR_N, HOLD["fs"])], f)
    u = cl((f - 3) / 7)                                              # выпад правой ногой
    st["fR"] = STANCE["fR"].lerp(GR_EXT["fR"], sm(u)) + V((0, 0, 0.10 * math.sin(math.pi * u)))
    st["tfR"] = math.sin(math.pi * u)
    if f > 16:
        v = cl((f - 16) / 8)
        st["fR"] = GR_EXT["fR"].lerp(HOLD["fR"], sm(v)) + V((0, 0, 0.08 * math.sin(math.pi * v)))
        st["tfR"] = math.sin(math.pi * v)
    return st


EVENTS["GrabReach"] = [("extend_start", 4), ("grab", GR_GRAB), ("hold_pose", GR_N)]


@clip("GrabHold", HOLD_N, True)
def c_grab_hold(f):
    return hold_pose(f)


GP_N = 32


def gp_back():
    st = hold_pose(0)
    st["rot"] = ev3(-6, 2, 20)
    st["chest"] = e3(-2, 10)
    st["aL"] = ("c", arm_pt("L", 75, 15, 0.45))
    st["apL"] = V((1.0, 0.6, -0.3))
    st["clL"] = clav(1, 10, -12)
    st["jaw"] = 18.0
    return st


GP_BACK = gp_back()
GP_HIT_WRIST = None          # задаётся после замера точки хвата (HOLD)


@clip("GrabPunch", GP_N, False)
def c_grab_punch(f):
    hit = hold_pose(0)
    hit["off"] = V((0, -0.10, -0.08))
    hit["rot"] = ev3(-10, 2, -16)
    hit["chest"] = e3(-6, -10)
    hit["aL"] = GP_HIT_WRIST.copy()
    hit["apL"] = V((1.0, 0.3, -0.2))
    hit["clL"] = clav(1, 4, 18)
    hit["jaw"] = 30.0
    st = seq([(0, HOLD), (11, GP_BACK, "s"), (15, hit, "i"), (18, hit), (GP_N, HOLD, "s")], f)
    k = spike_t(f, 15, 1, 6)
    st["aR"] = plus(st["aR"], (0.02 * k, -0.06 * k, 0.03 * k))        # жертву отбрасывает в хвате
    st["fc"] = HOLD["fc"] + 6 * k
    return st


GT_N = 36
GT_REL = 17


@clip("GrabThrow", GT_N, False)
def c_grab_throw(f):
    back = hold_pose(0)
    back["rot"] = ev3(-4, 2, -30)
    back["chest"] = e3(0, -12)
    back["aR"] = ("c", arm_pt("R", -120, 25, 0.9))
    back["apR"] = V((-0.5, 0.6, -0.6))
    back["clR"] = clav(-1, 8, -12)
    back["jaw"] = 16.0
    rel = hold_pose(0)
    rel["off"] = V((0, -0.15, -0.10))
    rel["rot"] = ev3(-16, 2, 25)
    rel["chest"] = e3(-6, 10)
    rel["aR"] = ("c", arm_pt("R", 15, 30, 1.0))
    rel["apR"] = V((-0.6, 0.0, -1.0))
    rel["clR"] = clav(-1, 6, 20)
    rel["jaw"] = 30.0
    st = seq([(0, HOLD), (12, back, "s"), (GT_REL, rel, "i"), (20, rel, "o"), (GT_N, STANCE, "s")], f)
    st["fc"] = trk([(0, HOLD["fc"]), (GT_REL - 1, HOLD["fc"]), (GT_REL + 1, -25, "o"), (26, -10), (GT_N, STANCE["fc"])], f)
    st["fs"] = trk([(0, HOLD["fs"]), (GT_REL - 1, HOLD["fs"]), (GT_REL + 1, 22, "o"), (GT_N, STANCE["fs"])], f)
    return st


EVENTS["GrabThrow"] = [("windup_end", 12), ("release", GT_REL), ("recovered", GT_N)]
GB_N = 30


@clip("GrabBreak", GB_N, False)
def c_grab_break(f):
    rec = hold_pose(0)
    rec["off"] = V((0, 0.12, -0.03))
    rec["rot"] = ev3(10, 4, -10)
    rec["chest"] = e3(6)
    rec["neck"] = e3(-14)
    rec["head"] = e3(-18, 10)
    rec["jaw"] = 34.0
    rec["aR"] = ("c", W0["R"] + V((0.16, -0.22, 0.55)))           # отдёрнул руку к груди
    rec["apR"] = V((-1.0, 0.3, -0.2))
    rec["fc"] = 30.0
    rec["fs"] = 12.0
    rec["aL"] = ("c", arm_pt("L", 60, -20, 0.8))
    st = seq([(0, HOLD), (5, rec, "o"), (GB_N, STANCE, "s")], f)
    st["fc"] = trk([(0, HOLD["fc"]), (2, -25, "o"), (5, 30), (GB_N, STANCE["fc"])], f)
    return st


EVENTS["GrabBreak"] = [("released", 1), ("recoil_peak", 5), ("recovered", GB_N)]

# ---------------------------------------------------------------- ThinStrike: быстрый косой удар когтями тонкой руки
TS_N = 30
TS_AZ = [(0, -20), (8, -75), (10, -55, "i"), (13, 45, "l"), (16, 55, "o"), (TS_N, -20, "s")]
TS_EL = [(0, -50), (8, 62), (13, -35, "i"), (16, -45, "o"), (TS_N, -50)]
TS_EX = [(0, 0.8), (8, 0.95), (11, 1.0), (16, 0.9), (TS_N, 0.85)]
TS_STR = [(0, 0.0), (9, 0.0), (11, 0.10), (14, 0.08), (22, 0.0)]
TS_TW = [(0, 0), (8, -22), (10, -18, "i"), (13, 25, "l"), (16, 28, "o"), (TS_N, 0, "s")]
TS_W = [(0, 0.0), (5, 1.0), (20, 1.0), (TS_N, 0.0)]


def ts_wrist(f):
    return arm_pt("R", trk(TS_AZ, f), trk(TS_EL, f), trk(TS_EX, f))


@clip("ThinStrike", TS_N, False)
def c_thin_strike(f):
    st = stance()
    tw = trk(TS_TW, f)
    w = trk(TS_W, f)
    st["off"] = V((0, trk([(0, 0), (8, 0.03), (12, -0.20), (18, -0.18), (TS_N, 0)], f),
                   trk([(0, -0.04), (8, -0.03), (12, -0.12), (TS_N, -0.04)], f)))
    st["rot"] = ev3(trk([(0, -5), (8, 0), (12, -16), (TS_N, -5)], f), 3, -0.5 * tw)
    st["spine"] = e3(-2, -0.25 * tw)
    st["chest"] = e3(trk([(0, -3), (8, 4), (12, -6), (TS_N, -3)], f), -0.35 * tw)
    st["neck"] = e3(5, 0.5 * tw)
    st["head"] = e3(8, 0.3 * tw, 3)
    st["jaw"] = 5 + 24 * spike_t(f, 10, 2, 8)
    st["aR"] = ("mix", STANCE["aR"], ("c", ts_wrist(f)), sm(w))
    st["apR"] = APOLE0["R"].lerp(V((-0.8, 0.5, -0.4)), w)
    st["str"] = trk(TS_STR, f)
    st["clR"] = clav(-1, trk([(0, 2), (8, 14), (13, 4), (TS_N, 2)], f), trk([(0, 4), (8, -8), (13, 18), (TS_N, 4)], f))
    st["fc"] = trk([(0, 5), (6, -22), (11, -22), (15, 25), (TS_N, 5)], f)
    st["fs"] = trk([(0, 4), (6, 22), (12, 22), (18, 8), (TS_N, 4)], f)
    st["aL"] = ("mix", STANCE["aL"], ("c", arm_pt("L", 55, -45, 0.85)), sm(w))
    u = cl((f - 8) / 5)                                              # подшаг правой ногой
    v = cl((f - 20) / 7)
    st["fR"] = STANCE["fR"] + V((0, -0.25 * (sm(u) - sm(v)), 0.08 * (math.sin(math.pi * u) + math.sin(math.pi * v))))
    st["tfR"] = math.sin(math.pi * u) + math.sin(math.pi * v)
    return st


# ---------------------------------------------------------------- Hit
HIT_N = 15


def hit_pose(k=1.0):
    st = stance()
    st["off"] = V((0.02 * k, 0.08 * k, -0.04 - 0.02 * k))
    st["rot"] = ev3(-5 + 10 * k, 3 - 4 * k, -6 * k)
    st["spine"] = e3(-2 + 4 * k, -4 * k)
    st["chest"] = e3(-3 + 8 * k, -8 * k)
    st["neck"] = e3(4 - 6 * k, 8 * k)
    st["head"] = e3(7 + 16 * k, -4 + 10 * k, 4 - 10 * k)
    st["jaw"] = 4 + 26 * k
    st["aL"] = plus(STANCE["aL"], V((0.10, 0.10, 0.10)) * k)
    st["aR"] = plus(STANCE["aR"], V((-0.08, 0.15, 0.10)) * k)
    st["clL"] = clav(1, -3 + 8 * k, 2 - 6 * k)
    st["clR"] = clav(-1, 2 + 8 * k, 4 - 8 * k)
    st["fc"] = 5 - 20 * k
    st["fs"] = 4 + 14 * k
    return st


@clip("Hit", HIT_N, False)
def c_hit(f):
    if f <= 3:
        return hit_pose(EASE["o"](f / 3))
    return hit_pose(1 - EASE["s"]((f - 3) / (HIT_N - 3)))


EVENTS["Hit"] = [("flinch_peak", 3)]

# ---------------------------------------------------------------- Death: шатается, на колени, смотрит на свою (человеческую) руку, поднимает голову, падает
DEATH_N = 100


def d_stagger():
    st = stance()
    st["off"] = V((0.04, 0.10, -0.12))
    st["rot"] = ev3(-10, 8, 6)
    st["neck"] = e3(-2, 4)
    st["head"] = e3(-6, 6, 8)
    st["jaw"] = 18.0
    st["aL"] = ("c", W0["L"] + V((0.10, 0.06, 0.0)))
    st["aR"] = ("c", W0["R"] + V((0.0, -0.10, 0.20)))
    st["fL"] = B0["L"] + V((0.04, 0.04, 0))
    st["fR"] = B0["R"] + V((-0.06, 0.18, 0))
    st["fc"] = 12.0
    return st


def d_kneel(hand=0.0, look=0.0):
    st = stance()
    st["off"] = V((0.0, 0.05, -0.60))
    st["rot"] = ev3(-2, 6, -4)
    st["spine"] = e3(-4)
    st["chest"] = e3(-6)
    st["neck"] = e3(-6 + 10 * look)
    st["head"] = e3(-18 + 36 * look, 4 - 4 * look, 6)
    st["jaw"] = 10 + 10 * look
    st["aL"] = ("c", W0["L"] + V((0.14, 0.02, -0.02)))
    hand_pt = SH0["R"] + V((0.26, -0.42, -0.02))
    st["aR"] = ("c", (W0["R"] + V((-0.02, -0.08, 0.10))).lerp(hand_pt, hand * (1 - 0.6 * look)))
    st["apR"] = APOLE0["R"].lerp(V((-1.0, 0.2, -0.6)), hand)
    st["wR"] = e3(0, 0, 0)
    st["fc"] = 15 + 10 * hand
    st["fs"] = 10 * hand
    for S, sx in SIDES:
        st["f" + S] = V((B0[S].x + sx * 0.04, 0.66, 0.05))
        st["fd" + S] = V((0, 1, -0.12)).normalized()
        st["tf" + S] = 1.0
        st["kp" + S] = V((sx * 0.1, -1, -0.2))
    st["floor"] = "raise"
    return st


def d_fall(twitch=0.0):
    st = stance()
    st["off"] = V((0.10, -0.40, -0.95))
    st["rot"] = ev3(-82, 14, 12)
    st["spine"] = e3(-4, 4)
    st["chest"] = e3(-2, 6)
    st["neck"] = e3(6, 30, 20)
    st["head"] = e3(4, 25, 25)
    st["jaw"] = 16.0
    st["aL"] = ("c", arm_pt("L", 30, 72, 0.95))
    st["apL"] = V((1.0, 0.0, -0.5))
    st["aR"] = ("c", arm_pt("R", -35, -62, 0.9))
    st["apR"] = V((-1.0, 0.0, 0.5))
    st["fc"] = 20 + 25 * twitch
    st["fs"] = 8.0
    for S, sx in SIDES:
        st["f" + S] = V((B0[S].x + sx * 0.12, 1.25, 0.03))
        st["fd" + S] = V((sx * 0.1, 0.5, -0.85)).normalized()
        st["tf" + S] = 1.0
        st["kp" + S] = V((sx * 0.2, 0, -1))
    st["floor"] = "raise"
    return st


@clip("Death", DEATH_N, False)
def c_death(f):
    tw = spike_t(f, 86, 2, 7)
    keys = [(0, STANCE), (6, hit_pose(1.3), "o"), (22, d_stagger(), "s"), (40, d_kneel(0.3), "i"), (52, d_kneel(1.0), "s"),
            (64, d_kneel(1.0, 1.0), "s"), (70, d_kneel(0.6, 0.9), "s"), (80, d_fall(), "i"), (DEATH_N, d_fall(), "s")]
    st = seq(keys, f)
    if 80 <= f <= 88:
        st["off"] = st["off"] + V((0, 0, 0.03 * math.sin(math.pi * (f - 80) / 8)))
    if f >= 84:
        st = d_fall(tw)
    st["floor"] = "raise" if f >= 26 else None
    return st


EVENTS["Death"] = [("knees", 40), ("looks_at_hand", 52), ("looks_up", 64), ("hits_floor", 80), ("last_twitch", 87),
                   ("still", 94)]


# ================================================================ снятие ключей + замеры
def u(v):
    """Blender (x, y, z) -> Unity-локальные (x, y, z) модели: x_u = -x, y_u = z, z_u = -y."""
    return V((-v.x, v.z, -v.y))


def az_of(p):
    return math.degrees(math.atan2(p.x, -p.y))


def hdist(p):
    return V((p.x, p.y)).length


def claw_tips():
    out = []
    for fn in FINGERS:
        pb = PB[fn + "_3"]
        d = (pb.tail - pb.head).normalized()
        out.append(pb.tail + d * CLAW)
    return out


MEAS = {}
LOC_BONES = ("Body", "ArmThin_Lower", "ArmThin_Hand")


def record():
    return {"fist": PB["ArmBig_Fist"].head.copy(), "grip": PB["ArmThin_Grip"].head.copy(),
            "claws": claw_tips(), "head": PB["Head"].head.copy(), "weak": PB["WeakSpot"].head.copy(),
            "weakdir": (PB["WeakSpot"].tail - PB["WeakSpot"].head).normalized(),
            "wristR": PB["ArmThin_Hand"].head.copy()}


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
        r = record()
        r["mz"] = mz
        rec.append(r)
        for pb in PB:
            pb.scale = (1, 1, 1)
            q = pb.rotation_quaternion.normalized()
            if pb.name in prev and prev[pb.name].dot(q) < 0:
                q.negate()
            prev[pb.name] = q.copy()
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if pb.name in LOC_BONES:
                pb.keyframe_insert("location", frame=f)
    act.use_fake_user = True
    MEAS[name] = rec
    return act, worst


ONLY = ARGS[ARGS.index("only") + 1].split(",") if "only" in ARGS else None
DEP = {"GrabPunch": ["GrabHold"]}
made = []
for name, fn, n, loop in CLIPS:
    if ONLY and name not in ONLY and not any(name in DEP.get(o, []) for o in ONLY):
        continue
    if name == "GrabPunch":
        g = MEAS["GrabHold"][0]["grip"] if "GrabHold" in MEAS else None
        if g is None:
            pose(hold_pose(0))
            g = PB["ArmThin_Grip"].head.copy()
        GP_HIT_WRIST = g + V((0.16, 0.28, -0.04))     # кулак (центр ~0.15 впереди запястья) приходит в жертву
    act, worst = bake(name, fn, n, loop)
    made.append((name, act, n, loop))
    print("CLIP %-12s frames 0..%d (%.3f s) loop=%s  min_body_z=%.3f" % (name, n, n / FPS, loop, worst))
if rig.animation_data:
    rig.animation_data.action = None
reset()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Regulator_Anims.blend"))


def crossing(vals, lo, hi, target=0.0):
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


def at(seq_, f):
    i = int(math.floor(f))
    j = min(i + 1, len(seq_) - 1)
    return seq_[i].lerp(seq_[j], f - i)


def fmt(v):
    return "(%.2f, %.2f, %.2f)" % tuple(u(v))


REPORT = []
FIST_R = 0.17
if "Idle" in MEAS:
    r = MEAS["Idle"][0]
    REPORT.append("Idle: голова (кость Head, основание черепа) на высоте %.2f м; слабое место (WeakSpot) в %s, смотрит %s; "
                  "центр кулака (ArmBig_Fist) в %s; точка хвата (ArmThin_Grip) в %s." % (
                      r["head"].z, fmt(r["weak"]), "(%.2f, %.2f, %.2f)" % tuple(u(r["weakdir"])), fmt(r["fist"]),
                      fmt(r["grip"])))
if "HeavySlam" in MEAS:
    m = MEAS["HeavySlam"]
    bot = [r["fist"].z - FIST_R for r in m]
    imp = crossing(bot, 24, 40, 0.0)
    fi = int(math.ceil(imp))
    p_imp = m[fi]["fist"]
    s_end = fi
    for f in range(fi, len(m)):
        if (m[f]["fist"] - p_imp).length < 0.06:
            s_end = f
        else:
            break
    free = next((f for f in range(s_end, len(m)) if bot[f] > 0.05), s_end)
    ws = [m[f]["weak"] for f in range(fi, s_end + 1)]
    wd = [m[f]["weakdir"] for f in range(fi, s_end + 1)]
    EVENTS["HeavySlam"] += [("impact", round(imp, 1)), ("stuck_start", fi), ("stuck_end", s_end), ("fist_free", free),
                            ("recovered", SL_N)]
    REPORT.append("HeavySlam: замах кадры 0–27 (0–0.900 с, верхняя точка кулака на %.2f м), удар — низ кулака касается пола "
                  "кадр %.1f (%.3f с); центр кулака в %s (дальность %.2f м от корня, утоплен в пол на %.2f м). "
                  "Кулак застрял и неподвижен кадры %d–%d (%.3f–%.3f с, %.2f с) — главное окно для атаки: слабое место "
                  "(WeakSpot) на высоте %.2f–%.2f м, %.2f–%.2f м впереди корня, нормаль груди вниз-вперёд %s. Кулак выдернут "
                  "(низ выше 5 см) кадр %d (%.3f с)." % (
                      max(r["fist"].z for r in m[:30]), imp, imp / FPS, fmt(p_imp), hdist(p_imp), -min(bot), fi, s_end,
                      fi / FPS, s_end / FPS, (s_end - fi) / FPS, min(w.z for w in ws), max(w.z for w in ws),
                      min(-w.y for w in ws), max(-w.y for w in ws), "(%.2f, %.2f, %.2f)" % tuple(u(wd[len(wd) // 2])),
                      free, free / FPS))
if "DoubleSweep" in MEAS:
    m = MEAS["DoubleSweep"]
    azs = [az_of(r["fist"]) for r in m]
    out = []
    for k, (lo, hi) in enumerate(((12, 26), (28, 44))):
        imp = crossing(azs, lo, hi)
        win = window([lo <= f <= hi and abs(azs[f]) <= 60 for f in range(len(m))])
        p = at([r["fist"] for r in m], imp)
        EVENTS["DoubleSweep"] = EVENTS.get("DoubleSweep", []) + [("sweep%d_start" % (k + 1), win[0]),
                                                                 ("hit%d" % (k + 1), round(imp, 1)),
                                                                 ("sweep%d_end" % (k + 1), win[1])]
        out.append("%s взмах (%s): сектор ±60° кадры %d–%d (%.3f–%.3f с), кулак прямо впереди кадр %.1f (%.3f с), центр "
                   "кулака %s, дальность %.2f м, высота %.2f м" % (
                       "первый" if k == 0 else "второй", "слева направо" if k == 0 else "справа налево, с шагом вперёд",
                       win[0], win[1], win[0] / FPS, win[1] / FPS, imp, imp / FPS, fmt(p), hdist(p), p.z))
    EVENTS["DoubleSweep"].append(("recovered", DS_N))
    REPORT.append("DoubleSweep: " + "; ".join(out) + ". (Азимут считается от корня; радиус кулака ≈ 0.17 м.)")
if "GrabReach" in MEAS:
    m = MEAS["GrabReach"]
    reach = [max(hdist(c) for c in r["claws"]) for r in m]
    fm = max(range(len(m)), key=lambda f: reach[f])
    g = m[GR_GRAB]["grip"]
    REPORT.append("GrabReach: рука выстреливает кадры 4–10, максимум вылета кадр %d (%.3f с): кончики когтей %.2f м от корня "
                  "по горизонтали (высота %.2f м). Хват (пальцы смыкаются) кадр %d (%.3f с): точка хвата ArmThin_Grip в %s, "
                  "%.2f м впереди. К кадру %d поза = первый кадр GrabHold." % (
                      fm, fm / FPS, reach[fm], max(c.z for c in m[fm]["claws"]), GR_GRAB, GR_GRAB / FPS, fmt(g), hdist(g),
                      GR_N))
if "GrabHold" in MEAS:
    m = MEAS["GrabHold"]
    gs = [u(r["grip"]) for r in m]
    mean = sum(gs, V()) / len(gs)
    REPORT.append("GrabHold: точка хвата (кость ArmThin_Grip) в среднем (%.2f, %.2f, %.2f) м от корня (Unity: X вправо, Y "
                  "вверх, Z вперёд), разброс X %.2f…%.2f, Y %.2f…%.2f, Z %.2f…%.2f. Робота держать за торс в этой точке "
                  "(ноги робота ~%.2f м над полом при центре торса робота ~1.0 м над его стопами)." % (
                      mean.x, mean.y, mean.z, min(g.x for g in gs), max(g.x for g in gs), min(g.y for g in gs),
                      max(g.y for g in gs), min(g.z for g in gs), max(g.z for g in gs), mean.y - 1.0))
if "GrabPunch" in MEAS:
    m = MEAS["GrabPunch"]
    d = [(r["fist"] - r["grip"]).length for r in m]
    fh = next(f for f in range(12, 22) if d[f] <= d[f + 1])        # первый локальный минимум расстояния кулак -> хват
    EVENTS["GrabPunch"] = [("windup_end", 11), ("impact", fh), ("back_to_hold", GP_N)]
    REPORT.append("GrabPunch: замах большой рукой до кадра 11, удар кадр %d (%.3f с) — центр кулака в %.2f м от точки хвата "
                  "(т.е. в теле робота), кулак в %s. К кадру %d поза = GrabHold." % (fh, fh / FPS, d[fh], fmt(m[fh]["fist"]),
                                                                                    GP_N))
if "GrabThrow" in MEAS:
    m = MEAS["GrabThrow"]
    p0, p1 = m[GT_REL - 1]["grip"], m[GT_REL + 1]["grip"]
    vel = (p1 - p0) * (FPS / 2)
    REPORT.append("GrabThrow: замах назад до кадра 12, отпустить кадр %d (%.3f с): точка хвата в %s, её скорость %s м/с "
                  "(%.1f м/с) — направление броска." % (GT_REL, GT_REL / FPS, fmt(m[GT_REL]["grip"]),
                                                        "(%.1f, %.1f, %.1f)" % tuple(u(vel)), vel.length))
if "ThinStrike" in MEAS:
    m = MEAS["ThinStrike"]
    mid = [r["claws"][1] for r in m]
    azs = [az_of(p) for p in mid]
    imp = crossing(azs, 8, 16)
    win = window([8 <= f <= 17 and abs(azs[f]) <= 60 for f in range(len(m))])
    p = at(mid, imp)
    EVENTS["ThinStrike"] = [("windup_end", 8), ("active_start", win[0]), ("impact", round(imp, 1)), ("active_end", win[1]),
                            ("recovered", TS_N)]
    REPORT.append("ThinStrike: косой удар когтями сверху справа вниз влево; сектор ±60° кадры %d–%d (%.3f–%.3f с), когти прямо "
                  "впереди кадр %.1f (%.3f с), кончик среднего когтя %s, дальность %.2f м." % (
                      win[0], win[1], win[0] / FPS, win[1] / FPS, imp, imp / FPS, fmt(p), hdist(p)))
if "Dash" in MEAS:
    m = MEAS["Dash"]
    REPORT.append("Dash: таран левым плечом, кулак выставлен перед мордой (центр кулака %.2f–%.2f м впереди, высота %.2f–%.2f м)."
                  % (min(-r["fist"].y for r in m), max(-r["fist"].y for r in m), min(r["fist"].z for r in m),
                     max(r["fist"].z for r in m)))
for line in REPORT:
    print("MEAS", line)


# ---------------------------------------------------------------- зоны для коллайдеров (по рест-позе, вершины с весом кости > 0.5)
def zone_report():
    reset()
    me = body.data
    gidx = {g.name: g.index for g in body.vertex_groups}

    def verts_of(names):
        ids = {gidx[n] for n in names if n in gidx}
        out = []
        for v in me.vertices:
            w = sum(g.weight for g in v.groups if g.group in ids)
            if w > 0.5:
                out.append(v.co.copy())
        return out

    def seg(p, a, b):
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
        return (a + ab * t - p).length

    def pct(xs, q):
        xs = sorted(xs)
        return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else 0.0

    lines = []
    for title, bones in (("Большая рука — плечо (ArmBig_Upper)", ["ArmBig_Upper"]),
                         ("Большая рука — предплечье (ArmBig_Lower)", ["ArmBig_Lower"]),
                         ("Большая рука — кулак (ArmBig_Hand)", ["ArmBig_Hand"]),
                         ("Тонкая рука — плечо (ArmThin_Upper)", ["ArmThin_Upper"]),
                         ("Тонкая рука — предплечье (ArmThin_Lower)", ["ArmThin_Lower"]),
                         ("Бедро (Thigh_L/R)", ["Thigh_L"]), ("Голень (Shin_L/R)", ["Shin_L"]),
                         ("Стопа (Foot_L/R)", ["Foot_L"]), ("Голова (Head)", ["Head"])):
        a, b = H(bones[0]), T_(bones[0])
        vs = verts_of(bones)
        r = pct([seg(v, a, b) for v in vs], 0.8)
        lines.append("| %s | %.2f | %.2f |" % (title, (b - a).length, r))
    # грудь спереди и спина/плечи — по вершинам торса
    vs = verts_of(["Chest", "Spine"])
    front = [v for v in vs if v.y < -0.1]
    back = [v for v in vs if v.y > 0.05]
    lines.append("| Грудь спереди (Chest, слабое место — WeakSpot) | ширина %.2f, высота %.2f | передняя поверхность на %.2f м "
                 "впереди оси Chest |" % (max(v.x for v in front) - min(v.x for v in front),
                                          max(v.z for v in front) - min(v.z for v in front),
                                          -min(v.y for v in front) - (-H("Chest").y)))
    lines.append("| Спина и плечи (Chest/Spine сзади, пластины Plate_Back*) | ширина %.2f, высота %.2f | задняя поверхность "
                 "на %.2f м позади оси Chest |" % (max(v.x for v in back) - min(v.x for v in back),
                                                    max(v.z for v in back) - min(v.z for v in back),
                                                    max(v.y for v in back) - H("Chest").y))
    return lines


ZONES = zone_report()

if not ONLY:
    with open(os.path.join(HERE, "regulator_timings.md"), "w", encoding="utf-8") as fh:
        fh.write("# Тайминги клипов Регулятора (30 fps). Генерируется regulator_anims.py — не править руками.\n")
        fh.write("# Время события в долях клипа (для AnimationEvent / normalizedTime) = кадр / последний кадр.\n")
        fh.write("# Координаты — в локальных осях модели Unity: X вправо (от лица существа — влево у Blender), Y вверх, Z вперёд;"
                 " от корня (Root, в нуле).\n\n")
        fh.write("| клип | петля | кадров | длина, с | события (кадр / с / доля) |\n|---|---|---|---|---|\n")
        for name, fn, n, loop in CLIPS:
            ev = ", ".join("%s %s / %.3f / %.3f" % (k, ("%.1f" % f) if f != int(f) else "%d" % f, f / FPS, f / n)
                           for k, f in EVENTS.get(name, []))
            fh.write("| %s | %s | %d | %.3f | %s |\n" % (name, "да" if loop else "нет", n, n / FPS, ev or "—"))
        fh.write("\nWalk: ходьба на месте, цикл %.3f с, стопа в опоре %.3f с проезжает %.2f м -> скорость земли ≈ %.2f м/с.\n"
                 % (WALK_N / FPS, WALK_DUTY * WALK_N / FPS, WALK_D, WALK_SPEED))
        fh.write("Run: бег на месте, цикл %.3f с, стопа в опоре %.3f с проезжает %.2f м -> скорость земли ≈ %.2f м/с.\n"
                 % (RUN_N / FPS, RUN_DUTY * RUN_N / FPS, RUN_D, RUN_SPEED))
        fh.write("Dash: цикл %.3f с, стопа в опоре %.3f с проезжает %.2f м -> ≈ %.1f м/с (реальную скорость рывка задаёт код).\n"
                 % (DA_N / FPS, DA_DUTY * DA_N / FPS, DA_D, DA_SPEED))
        for line in REPORT:
            fh.write(line + "\n")
        fh.write("\n## Зоны для коллайдеров (рест-поза; длина кости и радиус, покрывающий ~80% вершин зоны)\n\n")
        fh.write("| зона (кость) | длина, м | радиус, м |\n|---|---|---|\n")
        for line in ZONES:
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
        out = os.path.join(OUT_DIR, "Regulator@%s.fbx" % name)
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
    __name__ = "__regulator_anims__"
    exec(open(os.path.join(HERE, "render_regulator.py"), encoding="utf-8").read())
    setup_stage()
    for name, act, n, loop in made:
        rig.animation_data.action = act
        evs = [int(round(f)) for _, f in EVENTS.get(name, [])]
        frames = sorted(set([0, n // 4, n // 2, (3 * n) // 4, n] + evs))
        if len(frames) > 8:
            frames = sorted(set([0, n] + evs))[:8]
        yaw, scl, tgt = -50, 3.9, (0, -0.4, 1.2)
        if name == "Death":
            yaw, scl, tgt = -70, 4.2, (0, -0.4, 0.9)
        paths = []
        for f in frames:
            sc.frame_set(f)
            paths.append(shoot(os.path.join(RENDER_DIR, "_a_%s_%d.png" % (name, f)), yaw, 12, tgt, scl, (420, 420)))
        sheet(paths, os.path.join(RENDER_DIR, "anim_%s.png" % name), 4)
        print("SHEET", name, frames)
