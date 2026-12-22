# Анимации «Клеща». Запуск: blender -b Tick.blend --python tick_anims.py [-- norender] [-- noexport] [-- only A,B]
# Поза = параметры (смещение/поворот корпуса Body, изгибы позвоночника, шеи, головы, хвоста, жвал) + цели лап:
# передние — двухзвенный IK до запястья, задние — IK до скакательного сустава с заданным направлением плюсны.
# Цель лапы — точка в мире или ("rel", точка в рест-пространстве), которая едет вместе с корпусом (прыжок, падение).
# Корень (Root) всегда в нуле: перемещает существо код. Бег и стрейф — «на месте» (лапы скользят по земле).
# Соглашения: существо смотрит в -Y, его левая сторона +X. pitch>0 — нос вверх, yaw>0 — нос влево, roll>0 — левым боком вниз.
import bpy, math, os, sys
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "Enemies", "Tick")
RENDER_DIR = os.path.join(HERE, "renders_tick")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FPS = 30

sc = bpy.context.scene
sc.render.fps = FPS
rig = bpy.data.objects["Armature"]
body = bpy.data.objects["Tick"]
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
SH0 = {S: H("FUpper" + S) for S, _ in SIDES}
EL0 = {S: H("FLower" + S) for S, _ in SIDES}
W0 = {S: H("FHand" + S) for S, _ in SIDES}
HD0 = {S: (T_("FHand" + S) - H("FHand" + S)).normalized() for S, _ in SIDES}
HIP0 = {S: H("Thigh" + S) for S, _ in SIDES}
KN0 = {S: H("Shin" + S) for S, _ in SIDES}
HK0 = {S: H("Meta" + S) for S, _ in SIDES}
B0 = {S: H("Toe" + S) for S, _ in SIDES}
MD0 = {S: (B0[S] - HK0[S]).normalized() for S, _ in SIDES}
TD0 = {S: (T_("Toe" + S) - H("Toe" + S)).normalized() for S, _ in SIDES}
FPOLE0 = {S: EL0[S] - (SH0[S] + W0[S]) / 2 for S, _ in SIDES}
HPOLE0 = {S: KN0[S] - (HIP0[S] + HK0[S]) / 2 for S, _ in SIDES}
L_FU = {S: (EL0[S] - SH0[S]).length for S, _ in SIDES}
L_FL = {S: (W0[S] - EL0[S]).length for S, _ in SIDES}
L_TH = {S: (KN0[S] - HIP0[S]).length for S, _ in SIDES}
L_SH = {S: (HK0[S] - KN0[S]).length for S, _ in SIDES}
L_MT = {S: (B0[S] - HK0[S]).length for S, _ in SIDES}
GROUND_W = W0["L"].z          # высота запястья, когда когти стоят на полу
GROUND_B = B0["L"].z          # высота «подушки» задней лапы на полу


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
ROT_KEYS = ("pelvis", "spine", "chest", "neck", "head", "t1", "t2", "t3", "scL", "scR")
BONE_OF = {"pelvis": "Pelvis", "spine": "Spine", "chest": "Chest", "neck": "Neck", "head": "Head",
           "t1": "Tail1", "t2": "Tail2", "t3": "Tail3", "scL": "ScapL", "scR": "ScapR"}


def base():
    st = {"off": V((0, 0, 0)), "rot": V((0, 0, 0)), "jaw": 0.0, "mand": 0.0, "floor": None}
    for k in ROT_KEYS:
        st[k] = V((0, 0, 0))
    for S, _ in SIDES:
        st["f" + S] = W0[S].copy()
        st["h" + S] = B0[S].copy()
    return st


def resolve(t, Mb):
    if isinstance(t, tuple) and t[0] == "rel":
        return Mb @ V(t[1]), True
    return V(t), False


def apply(st):
    reset()
    Mb = bodyM(st["off"], st["rot"])
    PB["Body"].matrix = Mb @ PB["Body"].bone.matrix_local
    upd()
    for k in ROT_KEYS:
        lrot(BONE_OF[k], st[k])
    lrot("Jaw", (-st["jaw"], 0, 0))
    lrot("MandL", (0, st["mand"], 0))
    lrot("MandR", (0, -st["mand"], 0))
    upd()
    Rb = Mb.to_3x3()
    Rc, Rp = rot_of("Chest"), rot_of("Pelvis")
    for S, sx in SIDES:
        # передняя: плечо -> локоть -> запястье, кисть
        W, rel = resolve(st["f" + S], Mb)
        Sh = PB["FUpper" + S].head.copy()
        pole = st.get("fp" + S, Rc @ FPOLE0[S])
        E, W = two_bone(Sh, L_FU[S], L_FL[S], W, pole)
        pv = E - (Sh + W) / 2
        if pv.length < 1e-4:
            pv = V(pole)
        orient("FUpper" + S, E - Sh, pv, EL0[S] - SH0[S], FPOLE0[S])
        orient("FLower" + S, W - E, pv, W0[S] - EL0[S], FPOLE0[S])
        hd = st.get("fd" + S, (Rb @ HD0[S]) if rel else HD0[S])
        orient("FHand" + S, hd, (Rb if rel else Matrix.Identity(3)) @ V((0, 0, 1)) + V((0, 0, 0.001)), HD0[S], V((0, 0, 1)))
        # задняя: бедро -> голень -> скакательный сустав, плюсна до «подушки», пальцы
        Bt, rel = resolve(st["h" + S], Mb)
        md = st.get("md" + S, (Rb @ MD0[S]) if rel else MD0[S]).normalized()
        Hk = Bt - md * L_MT[S]
        Hp = PB["Thigh" + S].head.copy()
        pole = st.get("hp" + S, Rp @ HPOLE0[S])
        K, Hk = two_bone(Hp, L_TH[S], L_SH[S], Hk, pole)
        pv = K - (Hp + Hk) / 2
        if pv.length < 1e-4:
            pv = V(pole)
        orient("Thigh" + S, K - Hp, pv, KN0[S] - HIP0[S], HPOLE0[S])
        orient("Shin" + S, Hk - K, pv, HK0[S] - KN0[S], HPOLE0[S])
        orient("Meta" + S, md, pv, MD0[S], HPOLE0[S])
        td = st.get("td" + S, (Rb @ TD0[S]) if rel else TD0[S])
        orient("Toe" + S, td, (Rb if rel else Matrix.Identity(3)) @ V((0, 0, 1)), TD0[S], V((0, 0, 1)))


def body_min_z():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    mz = min((body.matrix_world @ v.co).z for v in me.vertices)
    ev.to_mesh_clear()
    return mz


def pose(st):
    """apply + посадка на пол: floor='snap' — нижняя точка ровно на полу, 'raise' — только не проваливаться.
    Сдвиг по высоте получают корпус и мировые цели лап (цели 'rel' и так едут с корпусом)."""
    apply(st)
    if not st["floor"]:
        return
    for _ in range(3):
        mz = body_min_z()
        if not (st["floor"] == "snap" and abs(mz) > 0.002) and not mz < -0.002:
            break
        dz = V((0, 0, -mz))
        st["off"] = st["off"] + dz
        for k in ("fL", "fR", "hL", "hR"):
            if not isinstance(st[k], tuple):
                st[k] = V(st[k]) + dz
        apply(st)


def mouth_point():
    """Середина между остриями жвал (точка укуса)."""
    pts = [PB["Mand" + S].tail for S in ("L", "R")]
    return (pts[0] + pts[1]) / 2


# ================================================================ дорожки ключей
def sm(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


EASE = {"s": sm, "l": lambda t: min(max(t, 0.0), 1.0), "o": lambda t: 1 - (1 - min(max(t, 0.0), 1.0)) ** 2,
        "i": lambda t: min(max(t, 0.0), 1.0) ** 2}


def trk(keys, f):
    """keys: [(кадр, значение[, сглаживание отрезка до этого ключа])]."""
    if f <= keys[0][0]:
        return _cp(keys[0][1])
    for a, b in zip(keys[:-1], keys[1:]):
        if f <= b[0]:
            t = (f - a[0]) / max(b[0] - a[0], 1e-6)
            e = EASE[b[2] if len(b) > 2 else "s"](t)
            return _lerp(a[1], b[1], e)
    return _cp(keys[-1][1])


def _cp(v):
    return v.copy() if isinstance(v, Vector) else v


def _lerp(a, b, t):
    if isinstance(a, Vector):
        return a.lerp(b, t)
    return a + (b - a) * t


def spike(f, t0, up=2, down=5):
    """Резкий тик: быстро вверх за up кадров, спад за down."""
    x = f - t0
    if x < 0 or x > up + down:
        return 0.0
    return sm(x / up) if x < up else 1 - sm((x - up) / down)


def wave(f, n, k=1, ph=0.0):
    return math.sin(2 * math.pi * (k * f / n + ph))


def ev3(p=0.0, r=0.0, y=0.0):
    return V((p, r, y))


def e3(p=0.0, y=0.0, r=0.0):
    return V((p, y, r))


def mirror(st):
    """Зеркальная поза (лево <-> право) — для CircleRight."""
    m = {}
    flip = lambda v: V((-v.x, v.y, v.z))
    for k, v in st.items():
        if k in ("fL", "fR", "hL", "hR"):
            nk = k[0] + ("R" if k[1] == "L" else "L")
            m[nk] = ("rel", flip(v[1])) if isinstance(v, tuple) else flip(v)
        elif k in ("fdL", "fdR", "mdL", "mdR", "tdL", "tdR", "fpL", "fpR", "hpL", "hpR"):
            m[k[:2] + ("R" if k[2] == "L" else "L")] = flip(v)
        elif k == "off":
            m[k] = flip(v)
        elif k == "rot":
            m[k] = V((v[0], -v[1], -v[2]))
        elif k in ("scL", "scR"):
            m["sc" + ("R" if k[2] == "L" else "L")] = V((v[0], -v[1], -v[2]))
        elif k in ROT_KEYS:
            m[k] = V((v[0], -v[1], -v[2]))
        else:
            m[k] = v
    return m


# ================================================================ клипы
CLIPS, EVENTS, NOTES = [], {}, []


def clip(name, n, loop):
    def deco(fn):
        CLIPS.append((name, fn, n, loop))
        return fn
    return deco


# ---------------------------------------------------------------- Idle: дёрганое дыхание
IDLE_N = 72


def idle_state(f):
    st = base()
    br = wave(f, IDLE_N, 2)
    st["off"] = V((0, 0.0, -0.02 + 0.009 * br))
    st["chest"] = e3(1.5 * br)
    st["spine"] = e3(-1.0 * br)
    hy = 18 * spike(f, 9) - 11 * spike(f, 14, 1, 4) - 24 * spike(f, 41) + 9 * spike(f, 48, 1, 6)
    hp = 12 * spike(f, 27, 2, 7) - 6 * spike(f, 58, 1, 5)
    hr = 12 * spike(f, 44, 1, 6)
    st["neck"] = e3(-4 + 0.4 * hp, 0.4 * hy)
    st["head"] = e3(2 + 0.6 * hp + 1.5 * br, 0.6 * hy, hr)
    fl = 0.0
    for a, b in ((17, 27), (54, 64)):
        if a <= f <= b:
            fl = math.sin(math.pi * (f - a) / (b - a)) * (0.6 + 0.4 * abs(math.sin((f - a) * 1.9)))
    st["mand"] = 4 + 2 * br + 22 * fl
    st["jaw"] = 3 + 6 * fl
    tf = spike(f, 33, 2, 8)
    st["t1"] = e3(-8 + 2 * br, 22 * tf)
    st["t2"] = e3(-6, 12 * tf - 6 * spike(f, 36, 2, 6))
    st["t3"] = e3(-4, 8 * spike(f, 36, 2, 6))
    tap = spike(f, 61, 3, 5)
    st["fL"] = W0["L"] + V((0, -0.02 * tap, 0.07 * tap))
    st["scL"] = e3(4 * tap)
    return st


@clip("Idle", IDLE_N, True)
def c_idle(f):
    return idle_state(f)


# ---------------------------------------------------------------- Run: быстрый «прыжковый» бег
RUN_N, RUN_DUTY, RUN_SWEEP = 12, 0.32, 0.50
RUN_PH = {"hL": 0.0, "hR": 0.07, "fL": 0.47, "fR": 0.57}


def foot_cycle(p, duty, sweep, lift, axis=1):
    """Смещение лапы за цикл: опора — лапа едет назад (+Y) / вбок, перенос — подъём и возврат."""
    p %= 1.0
    if p < duty:
        s = -sweep / 2 + sweep * (p / duty)
        h = 0.0
    else:
        u = (p - duty) / (1 - duty)
        s = sweep / 2 - sweep * sm(u)
        h = lift * math.sin(math.pi * u) ** 0.8
    return s, h, (p >= duty)


def run_state(f):
    st = base()
    ph = f / RUN_N
    c = math.cos(2 * math.pi * ph)
    st["off"] = V((0, 0.02, -0.06 + 0.03 * math.sin(2 * math.pi * (ph - 0.15))))
    st["rot"] = ev3(-4 + 5 * math.sin(2 * math.pi * (ph + 0.1)))
    st["spine"] = e3(9 * c)
    st["chest"] = e3(4 * c)
    st["pelvis"] = e3(-9 * c)
    st["neck"] = e3(-10 - 4 * c)
    st["head"] = e3(6 - 3 * c)
    st["t1"] = e3(-4 + 8 * math.sin(2 * math.pi * (ph - 0.2)))
    st["t2"] = e3(-4 + 8 * math.sin(2 * math.pi * (ph - 0.3)))
    st["t3"] = e3(6 * math.sin(2 * math.pi * (ph - 0.4)))
    st["mand"] = 10 + 4 * c
    st["jaw"] = 6
    for k, p0 in RUN_PH.items():
        S = k[1]
        s, h, sw = foot_cycle(ph + p0, RUN_DUTY, RUN_SWEEP, 0.13 if k[0] == "f" else 0.15)
        if k[0] == "f":
            st[k] = V((W0[S].x * 0.9, W0[S].y - 0.07 + s, GROUND_W + 0.02 + h))
            if sw:
                st["fd" + S] = (HD0[S] + V((0, 0, -0.6 * math.sin(math.pi * ((ph + p0) % 1.0))))).normalized()
        else:
            st[k] = V((B0[S].x, B0[S].y + 0.02 + s, GROUND_B + 0.01 + h))
            if not sw:                       # отталкивание: пятка поднимается к концу опоры
                st["md" + S] = MD0[S].lerp(V((0, 0.5, -0.85)).normalized(), sm(((ph + p0) % 1.0) / RUN_DUTY)).normalized()
            if sw:
                u = ((ph + p0) % 1.0 - RUN_DUTY) / (1 - RUN_DUTY)
                st["md" + S] = (MD0[S] + V((0, 0.9 * math.sin(math.pi * u), 0.2))).normalized()
                st["td" + S] = (TD0[S] + V((0, 0.5, -0.8 * math.sin(math.pi * u)))).normalized()
    return st


@clip("Run", RUN_N, True)
def c_run(f):
    return run_state(f)


RUN_SPEED = RUN_SWEEP / (RUN_DUTY * RUN_N / FPS)

# ---------------------------------------------------------------- Circle: стрейф влево (+X Blender) и зеркальный
CIR_N, CIR_DUTY, CIR_SWEEP = 12, 0.45, 0.42
CIR_PH = {"fL": 0.0, "hR": 0.0, "fR": 0.5, "hL": 0.5}


def circle_state(f):
    st = base()
    ph = f / CIR_N
    st["off"] = V((0.015 * math.sin(2 * math.pi * ph), 0, -0.05 + 0.015 * math.cos(4 * math.pi * ph)))
    st["rot"] = ev3(0, 3.5 * math.sin(2 * math.pi * (ph + 0.25)), 4)
    st["spine"] = e3(0, 4 * math.sin(2 * math.pi * ph))
    st["chest"] = e3(0, -2 * math.sin(2 * math.pi * ph))
    st["neck"] = e3(-6, -4)
    st["head"] = e3(4, -3 - 3 * math.sin(2 * math.pi * ph), 5 * math.sin(2 * math.pi * (ph + 0.25)))
    st["t1"] = e3(-6, -12 + 6 * math.sin(2 * math.pi * ph))
    st["t2"] = e3(-4, -8 + 6 * math.sin(2 * math.pi * (ph - 0.15)))
    st["t3"] = e3(0, 6 * math.sin(2 * math.pi * (ph - 0.3)))
    st["mand"] = 8 + 4 * math.sin(4 * math.pi * ph)
    st["jaw"] = 4
    for k, p0 in CIR_PH.items():
        S = k[1]
        s, h, sw = foot_cycle(ph + p0, CIR_DUTY, CIR_SWEEP, 0.09 if k[0] == "f" else 0.08)
        if k[0] == "f":
            st[k] = V((W0[S].x * 1.05 - s, W0[S].y - 0.02, GROUND_W + h))
        else:
            st[k] = V((B0[S].x * 1.1 - s, B0[S].y, GROUND_B + h))
    return st


@clip("Circle", CIR_N, True)
def c_circle(f):
    return circle_state(f)


@clip("CircleRight", CIR_N, True)
def c_circle_r(f):
    return mirror(circle_state(f))


CIR_SPEED = CIR_SWEEP / (CIR_DUTY * CIR_N / FPS)

# ---------------------------------------------------------------- Crouch: сжаться перед прыжком
CR_N = 14


def crouch_end():
    st = base()
    st["off"] = V((0, 0.07, -0.19))
    st["rot"] = ev3(3)
    st["spine"] = e3(-7)
    st["chest"] = e3(-3)
    st["pelvis"] = e3(8)
    st["neck"] = e3(-12)
    st["head"] = e3(4)
    st["t1"] = e3(-20)
    st["t2"] = e3(-14)
    st["t3"] = e3(-6)
    st["mand"] = 22
    st["jaw"] = 10
    for S, sx in SIDES:
        st["f" + S] = W0[S] + V((sx * 0.03, 0.10, 0))
        st["h" + S] = B0[S] + V((sx * 0.02, -0.02, 0))
        st["sc" + S] = e3(6, sx * 4)
    return st


def blend(a, b, t):
    out = {}
    for k in set(a) | set(b):
        va, vb = a.get(k), b.get(k)
        if va is None or vb is None:
            out[k] = vb if va is None else va
        elif isinstance(va, tuple) or isinstance(vb, tuple):
            out[k] = vb if t >= 0.5 else va
        elif isinstance(va, (Vector, float, int)):
            out[k] = _lerp(va if isinstance(va, Vector) or not isinstance(vb, Vector) else va, vb, t)
        else:
            out[k] = vb if t >= 0.5 else va
    return out


@clip("Crouch", CR_N, False)
def c_crouch(f):
    t = EASE["o"](f / 10) if f <= 10 else 1.0
    st = blend(idle_state(0), crouch_end(), t)
    if f > 9:                                       # дрожь сжатой пружины
        st["off"] = st["off"] + V((0, 0, 0.004 * math.sin(f * 2.7)))
        st["mand"] += 3 * math.sin(f * 3.3)
    return st


EVENTS["Crouch"] = [("coiled", 10), ("ready", CR_N)]

# ---------------------------------------------------------------- Leap: поза полёта (петля)
LP_N = 12


def leap_state(f):
    st = base()
    w = wave(f, LP_N)
    st["off"] = V((0, -0.03, 0.0))
    st["rot"] = ev3(-4 + 1.5 * w)
    st["spine"] = e3(5)
    st["pelvis"] = e3(-6)
    st["neck"] = e3(-2)
    st["head"] = e3(-6 + 2 * w)
    st["t1"] = e3(4 + 4 * w)
    st["t2"] = e3(6 + 5 * wave(f, LP_N, 1, -0.15))
    st["t3"] = e3(6 + 6 * wave(f, LP_N, 1, -0.3))
    st["mand"] = 38 + 4 * wave(f, LP_N, 2)
    st["jaw"] = 24
    for S, sx in SIDES:
        st["f" + S] = ("rel", W0[S] + V((sx * (0.10 + 0.012 * w), -0.30 + 0.015 * w, 0.30 + 0.01 * w)))
        st["fd" + S] = R3(st["rot"]) @ V((sx * 0.15, -1, -0.5)).normalized()
        st["h" + S] = ("rel", B0[S] + V((sx * 0.04, 0.34 + 0.01 * w, 0.22)))
        st["md" + S] = R3(st["rot"]) @ V((0, 0.85, -0.5)).normalized()
        st["td" + S] = R3(st["rot"]) @ V((0, 0.9, -0.45)).normalized()
        st["sc" + S] = e3(8, sx * 6)
    return st


@clip("Leap", LP_N, True)
def c_leap(f):
    return leap_state(f)


# ---------------------------------------------------------------- Land: приземление
LD_N, LD_TOUCH, LD_LOW = 12, 2, 4


def world_targets(st):
    Mb = bodyM(st["off"], st["rot"])
    out = dict(st)
    for k in ("fL", "fR", "hL", "hR"):
        out[k] = resolve(st[k], Mb)[0]
    return out


@clip("Land", LD_N, False)
def c_land(f):
    a = world_targets(leap_state(0))
    g = idle_state(0)
    low = base()
    low["off"] = V((0, -0.02, -0.13))
    low["rot"] = ev3(-7)
    low["spine"] = e3(-6)
    low["pelvis"] = e3(5)
    low["neck"] = e3(-6)
    low["head"] = e3(8)
    low["mand"] = 16
    low["jaw"] = 8
    for S, sx in SIDES:
        low["f" + S] = W0[S] + V((sx * 0.05, -0.04, 0))
        low["h" + S] = B0[S] + V((sx * 0.03, 0.0, 0))
        low["sc" + S] = e3(-6, 0)
    if f <= LD_LOW:
        st = blend(a, low, EASE["i"](f / LD_LOW))
        for S, sx in SIDES:                  # лапы: передние касаются пола к LD_TOUCH, задние — к 3
            tf = min(1.0, f / LD_TOUCH)
            th = min(1.0, f / 3)
            st["f" + S] = a["f" + S].lerp(low["f" + S], EASE["i"](tf))
            st["h" + S] = a["h" + S].lerp(low["h" + S], EASE["i"](th))
            for k, kk in (("fd", tf), ("md", th), ("td", th)):
                st[k + S] = a[k + S].lerp(HD0[S] if k == "fd" else MD0[S] if k == "md" else TD0[S], EASE["i"](kk))
    else:
        st = blend(low, g, EASE["s"]((f - LD_LOW) / (LD_N - LD_LOW)))
    return st


EVENTS["Land"] = [("touchdown", LD_TOUCH), ("lowest", LD_LOW)]

# ---------------------------------------------------------------- LegGrab: вцепился в голень, кусает и трясёт
GR_N = 24
GR_BITES = (6, 18)
SHIN_R = 0.075                 # радиус голени жертвы, под который подогнан обхват


GRAB_PITCH = 55                # корпус круто вверх, брюхом к голени
GRAB_MOUTH_Z = 0.45            # высота укуса


def grab_core():
    st = base()
    st["off"] = V((0, 0.0, GRAB.get("dz", 0.0)))
    st["rot"] = ev3(GRAB_PITCH)
    st["spine"] = e3(-6)
    st["chest"] = e3(-15)
    st["neck"] = e3(-68)
    st["head"] = e3(-52)
    st["pelvis"] = e3(10)
    st["t1"] = e3(-60)
    st["t2"] = e3(-30)
    st["t3"] = e3(-20)
    return st


GRAB = {}


def grab_setup():
    """Опускаем корпус так, чтобы пасть оказалась на высоте GRAB_MOUTH_Z, и строим перед ней ось голени."""
    apply(grab_core())
    GRAB["dz"] = GRAB_MOUTH_Z - mouth_point().z
    apply(grab_core())
    m = mouth_point()
    GRAB["mouth"] = m.copy()
    GRAB["shin"] = V((0.0, m.y - SHIN_R + 0.025, 0.0))   # острия жвал заходят в голень на 2.5 см
    print("GRAB dz=%.3f mouth=%s shin_y=%.3f hip_z=%.3f" %
          (GRAB["dz"], tuple(round(x, 3) for x in m), GRAB["shin"].y, PB["ThighL"].head.z))
    reset()


def grab_state(f):
    st = grab_core()
    C = GRAB["shin"]
    sh = math.sin(2 * math.pi * 2 * f / GR_N)                  # тряска: 2 рывка за цикл
    st["rot"] = st["rot"] + ev3(2 * math.cos(4 * math.pi * f / GR_N), 7 * sh, 3 * sh)
    st["off"] = st["off"] + V((0.01 * sh, 0, 0.012 * math.cos(4 * math.pi * f / GR_N)))
    st["head"] = st["head"] + e3(0, -10 * sh, 9 * sh)
    st["neck"] = st["neck"] + e3(0, -5 * sh)
    op = 0.0                                   # раскрытие жвал: 4 кадра медленно открыть, за 1 кадр захлопнуть
    for b in GR_BITES:
        x = (f - b) % GR_N
        if x > GR_N / 2:
            x -= GR_N
        if -5 <= x <= -1:
            op = max(op, math.sin(0.5 * math.pi * (x + 5) / 4))
    st["mand"] = -3 + 30 * op
    st["jaw"] = 4 + 14 * op
    st["head"] = st["head"] + e3(4 * op)
    st["t1"] = st["t1"] + e3(0, 18 * math.sin(2 * math.pi * (f / GR_N - 0.1)))
    st["t2"] = st["t2"] + e3(0, 14 * math.sin(2 * math.pi * (f / GR_N - 0.2)))
    st["t3"] = st["t3"] + e3(0, 12 * math.sin(2 * math.pi * (f / GR_N - 0.3)))
    for S, sx in SIDES:
        # передние обхватывают голень выше пасти, когти заходят за неё
        st["f" + S] = C + V((sx * (SHIN_R + 0.025), -0.035 + 0.01 * sh * sx, 0.56 + 0.008 * sh))
        st["fd" + S] = V((-sx * 1.0, -0.45, -0.25)).normalized()
        st["fp" + S] = V((sx * 1.0, 0.4, 0.7))
        # задние держатся за голень снизу
        st["h" + S] = C + V((sx * (SHIN_R + 0.04), 0.04, 0.12))
        st["md" + S] = V((sx * 0.25, -0.35, -1)).normalized()
        st["td" + S] = V((-sx * 0.7, -0.7, 0.1)).normalized()
        st["hp" + S] = V((sx * 0.6, -0.6, 0.4))
        st["sc" + S] = e3(14, sx * 8)
    return st


@clip("LegGrab", GR_N, True)
def c_grab(f):
    return grab_state(f)


EVENTS["LegGrab"] = [("bite", GR_BITES[0]), ("bite", GR_BITES[1])]

# ---------------------------------------------------------------- Bite: быстрый укус на высоте голени
BT_N, BT_WIND, BT_HIT = 18, 4, 8


@clip("Bite", BT_N, False)
def c_bite(f):
    g = idle_state(0)
    wind = base()
    wind["off"] = V((0, 0.06, -0.03))
    wind["rot"] = ev3(7)
    wind["neck"] = e3(10)
    wind["head"] = e3(8)
    wind["mand"], wind["jaw"] = 40, 24
    wind["t1"] = e3(10, 6)
    hit = base()
    hit["off"] = V((0, -0.15, -0.06))
    hit["rot"] = ev3(-9)
    hit["spine"] = e3(-4)
    hit["neck"] = e3(-16)
    hit["head"] = e3(-12)
    hit["mand"], hit["jaw"] = -4, 2
    hit["t1"] = e3(-14)
    hit["t2"] = e3(-8)
    for S, sx in SIDES:
        wind["f" + S] = W0[S] + V((0, 0.02, 0))
        hit["f" + S] = W0[S] + V((sx * 0.02, -0.06, 0))
        hit["sc" + S] = e3(-10)
    if f <= BT_WIND:
        st = blend(g, wind, EASE["s"](f / BT_WIND))
    elif f <= BT_HIT:
        st = blend(wind, hit, EASE["i"]((f - BT_WIND) / (BT_HIT - BT_WIND)))
        st["mand"] = 40 if f < BT_HIT - 1 else (40 + (-4 - 40) * 0.7)
        st["jaw"] = 24 if f < BT_HIT - 1 else 8
        if f == BT_HIT:
            st["mand"], st["jaw"] = -4, 2
    elif f <= 11:
        st = blend(hit, hit, 0)
        s = math.sin(math.pi * (f - BT_HIT) / 1.5)
        st["head"] = st["head"] + e3(0, 12 * s, 8 * s)
    else:
        st = blend(hit, g, EASE["s"]((f - 11) / (BT_N - 11)))
    return st


EVENTS["Bite"] = [("windup", BT_WIND), ("bite", BT_HIT), ("recover", 11)]

# ---------------------------------------------------------------- Shaken: сбит с ноги, кувырок назад, встал
SK_N = 30


@clip("Shaken", SK_N, False)
def c_shaken(f):
    a = world_targets(grab_state(0))
    g = idle_state(0)
    st = base()
    if f <= 3:
        st = blend(a, a, 0)
        st["off"] = a["off"] + V((0, 0.05, 0.03)) * sm(f / 3)
        st["mand"] = 40 * sm(f / 3)
        st["jaw"] = 20 * sm(f / 3)
        return st
    if f <= 20:
        t = (f - 3) / 17
        pitch = GRAB_PITCH + (360 - GRAB_PITCH) * EASE["s"](t)
        z = GRAB["dz"] * (1 - t) + 0.42 * math.sin(math.pi * t) * 0.9
        st["off"] = V((0, 0.0 + 0.09 * math.sin(math.pi * t), z))
        st["rot"] = ev3(pitch, 25 * math.sin(math.pi * t), 15 * math.sin(math.pi * t))
        fl = math.sin(f * 1.7)
        st["spine"] = e3(-10 * math.sin(math.pi * t))
        st["pelvis"] = e3(12 * math.sin(math.pi * t))
        st["neck"] = e3(-20 + 10 * fl)
        st["head"] = e3(-10)
        st["mand"], st["jaw"] = 40, 20
        st["t1"] = e3(20 * fl, 20)
        st["t2"] = e3(-15 * fl)
        for S, sx in SIDES:
            k = 1 if S == "L" else -1
            st["f" + S] = ("rel", W0[S] + V((sx * 0.06, 0.12 + 0.05 * k * fl, 0.25 + 0.06 * fl * k)))
            st["h" + S] = ("rel", B0[S] + V((sx * 0.05, -0.12 - 0.05 * fl * k, 0.24)))
            st["fd" + S] = R3(st["rot"]) @ V((0, -0.4, -1)).normalized()
        st["floor"] = "raise"
        if f >= 17:                          # лапы выпрямляются к полу перед касанием
            u = (f - 17) / 3
            st = world_targets(st)
            for S, sx in SIDES:
                st["f" + S] = st["f" + S].lerp(W0[S] + V((sx * 0.06, 0.04, 0)), sm(u))
                st["h" + S] = st["h" + S].lerp(B0[S] + V((sx * 0.04, 0.03, 0)), sm(u))
                st["fd" + S] = st["fd" + S].lerp(HD0[S], sm(u))
                st["md" + S] = (R3(st["rot"]) @ MD0[S]).lerp(MD0[S], sm(u))
                st["td" + S] = (R3(st["rot"]) @ TD0[S]).lerp(TD0[S], sm(u))
        return st
    low = base()
    low["off"] = V((0, 0.03, -0.12))
    low["rot"] = ev3(-4, 6, 8)
    low["neck"] = e3(-8, 10)
    low["head"] = e3(6, 6)
    low["mand"], low["jaw"] = 30, 14
    for S, sx in SIDES:
        low["f" + S] = W0[S] + V((sx * 0.06, 0.04, 0))
        low["h" + S] = B0[S] + V((sx * 0.04, 0.03, 0))
    if f <= 22:
        st = blend(world_targets(c_shaken(20)), low, EASE["o"]((f - 20) / 2))
        st["floor"] = "raise"
        return st
    return blend(low, g, EASE["s"]((f - 22) / (SK_N - 22)))


EVENTS["Shaken"] = [("knocked_off", 2), ("lands", 20), ("recovered", SK_N)]

# ---------------------------------------------------------------- Hit
HT_N, HT_PEAK = 12, 2


@clip("Hit", HT_N, False)
def c_hit(f):
    g = idle_state(0)
    p = base()
    p["off"] = V((0.02, 0.07, 0.03))
    p["rot"] = ev3(9, -9, -6)
    p["spine"] = e3(6, 4)
    p["neck"] = e3(14, -10)
    p["head"] = e3(10, -12, 10)
    p["mand"], p["jaw"] = 34, 18
    p["t1"] = e3(18, 10)
    p["t2"] = e3(10, -8)
    for S, sx in SIDES:
        p["sc" + S] = e3(10, sx * 6)
    p["fL"] = W0["L"] + V((0.02, 0.03, 0.06))
    if f <= HT_PEAK:
        return blend(g, p, EASE["o"](f / HT_PEAK))
    return blend(p, g, EASE["s"]((f - HT_PEAK) / (HT_N - HT_PEAK)))


EVENTS["Hit"] = [("flinch_peak", HT_PEAK)]


# ---------------------------------------------------------------- Death / FakeDeath / Revive: лёжа на боку, лапы поджаты
def lie_state(tw=0.0):
    st = base()
    st["off"] = V((0.05, 0.02, -0.3))
    st["rot"] = ev3(-4, -98, 8)
    st["spine"] = e3(-14, 6)
    st["chest"] = e3(-8, 4)
    st["pelvis"] = e3(10, -6)
    st["neck"] = e3(-20, -12, 10)
    st["head"] = e3(-14, -8, 16)
    st["t1"] = e3(-24, 14)
    st["t2"] = e3(-24, 10)
    st["t3"] = e3(-20, 6)
    st["mand"], st["jaw"] = 18, 14
    for S, sx in SIDES:
        st["f" + S] = ("rel", W0[S] + V((-sx * 0.12, 0.25, 0.30 + 0.02 * tw)))
        st["h" + S] = ("rel", B0[S] + V((-sx * 0.05, -0.18, 0.26)))
        st["fd" + S] = R3(st["rot"]) @ V((-sx * 0.3, 0.6, -0.6)).normalized()
        st["md" + S] = R3(st["rot"]) @ V((0, -0.6, -0.8)).normalized()
        st["td" + S] = R3(st["rot"]) @ V((0, 0.3, 1)).normalized()
        st["sc" + S] = e3(-6, -sx * 10)
    st["floor"] = "snap"
    return st


def fall_clip(f, n_jerk, n_buckle, n_floor, n_final, twitch=None):
    g = idle_state(0)
    jerk = base()
    jerk["off"] = V((0, 0.05, 0.05))
    jerk["rot"] = ev3(16, 4)
    jerk["neck"] = e3(22, 6)
    jerk["head"] = e3(12, 10, -8)
    jerk["mand"], jerk["jaw"] = 42, 26
    jerk["t1"] = e3(24)
    for S, sx in SIDES:
        jerk["sc" + S] = e3(12, sx * 8)
    buck = base()
    buck["off"] = V((0.02, 0.03, -0.16))
    buck["rot"] = ev3(-6, -25, 4)
    buck["neck"] = e3(-16, -6)
    buck["head"] = e3(-8, -6, 8)
    buck["mand"], buck["jaw"] = 30, 18
    for S, sx in SIDES:
        buck["f" + S] = W0[S] + V((sx * 0.08 * (1 if S == "L" else 0.4), 0.03, 0))
        buck["h" + S] = B0[S] + V((sx * 0.05, 0.0, 0))
    lie = lie_state()
    if f <= n_jerk:
        return blend(g, jerk, EASE["o"](f / n_jerk))
    if f <= n_buckle:
        return blend(jerk, buck, EASE["i"]((f - n_jerk) / (n_buckle - n_jerk)))
    if f <= n_floor:
        # падение на бок: поза лёжа в мировых координатах, но без посадки (поднимаем, если провалились)
        t = EASE["i"]((f - n_buckle) / (n_floor - n_buckle))
        lw = lie_resolved()
        st = blend(buck, lw, t)
        for S, sx in SIDES:
            st["f" + S] = buck["f" + S].lerp(lw["f" + S], t)
            st["h" + S] = buck["h" + S].lerp(lw["h" + S], t)
            for k, d0 in (("fd", HD0[S]), ("md", MD0[S]), ("td", TD0[S])):
                st[k + S] = d0.lerp(lw[k + S], t)
        st["floor"] = "raise"
        return st
    t = EASE["s"]((f - n_floor) / max(n_final - n_floor, 1))
    lw = lie_resolved()
    st = blend(lw, lie, 0)
    st = dict(lw)
    # подпрыгивание после удара о пол и сжатие лап
    st["off"] = lw["off"] + V((0, 0, 0.025 * math.sin(math.pi * min(1.0, (f - n_floor) / 4.0))))
    st["floor"] = "raise"
    if twitch and twitch[0] <= f <= twitch[1]:
        s = math.sin(math.pi * (f - twitch[0]) / (twitch[1] - twitch[0]))
        st["fL"] = lw["fL"] + V((0.03, -0.06, 0.05)) * s * (1 + 0.4 * math.sin(f * 2.3))
        st["mand"] = lw["mand"] + 14 * s
    return st


LIE = {}


def lie_resolved():
    """Поза лёжа: один раз сажаем на пол и переводим цели лап в мир (чтобы падение и подъём шли из одной точки)."""
    if not LIE:
        st = lie_state()
        pose(st)
        st["floor"] = None
        LIE.update(world_targets(st))
        reset()
    return dict(LIE)


DT_N = 48


@clip("Death", DT_N, False)
def c_death(f):
    return fall_clip(f, 4, 11, 20, 30, twitch=(29, 38))


EVENTS["Death"] = [("hits_floor", 20), ("last_twitch", 33), ("still", 40)]

FD_N = 30


@clip("FakeDeath", FD_N, False)
def c_fake(f):
    return fall_clip(f, 3, 8, 16, 22)


EVENTS["FakeDeath"] = [("hits_floor", 16), ("still", 22)]

RV_N = 30


@clip("Revive", RV_N, False)
def c_revive(f):
    lw = lie_resolved()
    g = idle_state(0)
    if f <= 5:                                   # лапы дёргаются
        st = dict(lw)
        s = math.sin(math.pi * f / 5)
        st["fL"] = lw["fL"] + V((0.03, -0.08, 0.06)) * s
        st["hR"] = lw["hR"] + V((0.0, 0.06, -0.04)) * s
        st["mand"] = lw["mand"] + 12 * s
        st["floor"] = "raise"
        return st
    mid = base()
    mid["off"] = V((0.0, 0.03, -0.20))
    mid["rot"] = ev3(-6, -18, 4)
    mid["neck"] = e3(-12, -8)
    mid["head"] = e3(4, -6, 6)
    mid["mand"], mid["jaw"] = 26, 14
    for S, sx in SIDES:
        mid["f" + S] = W0[S] + V((sx * 0.07, 0.05, 0))
        mid["h" + S] = B0[S] + V((sx * 0.04, 0.02, 0))
    if f <= 15:                                  # рывком переворачивается на лапы
        t = EASE["o"]((f - 5) / 10)
        st = blend(lw, mid, t)
        for S, sx in SIDES:
            st["f" + S] = lw["f" + S].lerp(mid["f" + S], t)
            st["h" + S] = lw["h" + S].lerp(mid["h" + S], t)
            for k, d0 in (("fd", HD0[S]), ("md", MD0[S]), ("td", TD0[S])):
                st[k + S] = lw[k + S].lerp(d0, t)
        st["floor"] = "raise"
        return st
    hiss = base()
    hiss["off"] = V((0, 0.03, 0.02))
    hiss["rot"] = ev3(10)
    hiss["neck"] = e3(16)
    hiss["head"] = e3(6)
    hiss["mand"], hiss["jaw"] = 46, 28
    hiss["t1"] = e3(22)
    hiss["t2"] = e3(14)
    for S, sx in SIDES:
        hiss["sc" + S] = e3(10, sx * 10)
    if f <= 22:
        return blend(mid, hiss, EASE["s"]((f - 15) / 7))
    return blend(hiss, g, EASE["s"]((f - 22) / (RV_N - 22)))


EVENTS["Revive"] = [("on_feet", 15), ("hiss", 22), ("ready", RV_N)]

# ================================================================ снятие ключей
def bake(name, fn, n, loop):
    act = bpy.data.actions.new(name)
    if rig.animation_data is None:
        rig.animation_data_create()
    rig.animation_data.action = act
    worst = 9.0
    for f in range(n + 1):
        st = fn(f % n if loop else f)
        pose(st)
        mz = body_min_z()
        worst = min(worst, mz)
        if mz < -0.01:
            print("  below floor: %s f%d z=%.3f" % (name, f, mz))
        for pb in PB:
            pb.scale = (1, 1, 1)
            pb.rotation_quaternion = pb.rotation_quaternion.normalized()
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if pb.name == "Body":
                pb.keyframe_insert("location", frame=f)
    act.use_fake_user = True
    return act, worst


grab_setup()
ONLY = ARGS[ARGS.index("only") + 1].split(",") if "only" in ARGS else None
made, MEAS = [], {}
for name, fn, n, loop in CLIPS:
    if ONLY and name not in ONLY:
        continue
    act, worst = bake(name, fn, n, loop)
    made.append((name, act, n, loop))
    print("CLIP %-11s frames 0..%d (%.3f s) loop=%s  min_body_z=%.3f" % (name, n, n / FPS, loop, worst))

# замеры: пасть в LegGrab и Bite, высота корпуса в Leap
if rig.animation_data is None:
    rig.animation_data_create()


def measure(name, frames):
    act = bpy.data.actions.get(name)
    if not act:
        return None
    rig.animation_data.action = act
    out = []
    for f in frames:
        sc.frame_set(f)
        out.append((f, mouth_point().copy(), body_min_z()))
    return out


MEAS["LegGrab"] = measure("LegGrab", [0, GR_BITES[0], 12, GR_BITES[1]])
MEAS["Bite"] = measure("Bite", [BT_HIT])
MEAS["Leap"] = measure("Leap", [0, 6])
MEAS["Idle"] = measure("Idle", [0])
for k, v in MEAS.items():
    if v:
        for f, m, mz in v:
            print("MEAS %s f%d mouth=(%.3f, %.3f, %.3f) min_z=%.3f" % (k, f, m.x, m.y, m.z, mz))
if rig.animation_data:
    rig.animation_data.action = None
reset()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Tick_Anims.blend"))


# ================================================================ тайминги (Unity: вперёд = -Y Blender, влево = +X Blender = -X Unity)
def u(v):
    """Blender (x, y, z) -> Unity-локальные (x, y, z) модели: x_u = -x, y_u = z, z_u = -y."""
    return (-v.x, v.z, -v.y)


if not ONLY:
    with open(os.path.join(HERE, "tick_timings.md"), "w", encoding="utf-8") as fh:
        fh.write("# Тайминги клипов Клеща (30 fps). Генерируется tick_anims.py — не править руками.\n")
        fh.write("# Время события в долях клипа (для AnimationEvent / normalizedTime) = кадр / последний кадр.\n")
        fh.write("# Координаты — в локальных осях модели Unity: X вправо, Y вверх, Z вперёд; от корня (Root, в нуле).\n\n")
        fh.write("| клип | петля | кадров | длина, с | события (кадр / с / доля) |\n|---|---|---|---|---|\n")
        for name, fn, n, loop in CLIPS:
            ev = ", ".join("%s %d / %.3f / %.3f" % (k, f, f / FPS, f / n) for k, f in EVENTS.get(name, []))
            fh.write("| %s | %s | %d | %.3f | %s |\n" % (name, "да" if loop else "нет", n, n / FPS, ev or "—"))
        fh.write("\nRun: бег на месте, цикл %.3f с, лапа в опоре %.3f с проезжает %.2f м -> скорость земли ≈ %.1f м/с.\n"
                 % (RUN_N / FPS, RUN_DUTY * RUN_N / FPS, RUN_SWEEP, RUN_SPEED))
        fh.write("Circle: стрейф влево (к -X Unity), цикл %.3f с, боковой ход лапы %.2f м -> ≈ %.1f м/с. "
                 "CircleRight — зеркальный (к +X Unity).\n" % (CIR_N / FPS, CIR_SWEEP, CIR_SPEED))
        if MEAS.get("LegGrab"):
            m = MEAS["LegGrab"][0][1]
            mx = u(m)
            sh = u(GRAB["shin"])
            fh.write("LegGrab: пасть (середина остриёв жвал) в кадре 0 = (%.3f, %.3f, %.3f) м от корня; "
                     "ось голени жертвы — вертикаль через (%.3f, *, %.3f), радиус обхвата ≈ %.3f м. "
                     "Передние лапы обхватывают голень на высоте ≈ 0.55–0.6 м, задние — на ≈ 0.12–0.15 м. "
                     "Корень при этом стоит на полу (y=0) за голенью: смещение корня от оси голени = (%.3f, 0, %.3f).\n"
                     % (mx[0], mx[1], mx[2], sh[0], sh[2], SHIN_R, -sh[0], -sh[2]))
            for f, mm, mz in MEAS["LegGrab"]:
                q = u(mm)
                fh.write("  кадр %d: пасть (%.3f, %.3f, %.3f)\n" % (f, q[0], q[1], q[2]))
        if MEAS.get("Bite"):
            q = u(MEAS["Bite"][0][1])
            fh.write("Bite: в момент укуса пасть в (%.3f, %.3f, %.3f) м от корня (вперёд %.2f м, высота %.2f м).\n"
                     % (q[0], q[1], q[2], q[2], q[1]))
        if MEAS.get("Leap"):
            fh.write("Leap: корпус на штатной высоте; нижняя точка тела в полёте ≈ %.2f м над корнем "
                     "(код ведёт корень по дуге прыжка).\n" % min(mz for _, _, mz in MEAS["Leap"]))
        if MEAS.get("Idle"):
            q = u(MEAS["Idle"][0][1])
            fh.write("Idle: пасть в (%.3f, %.3f, %.3f) м от корня.\n" % q)

# ================================================================ экспорт
if "noexport" not in ARGS:
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, act, n, loop in made:
        rig.animation_data.action = act
        sc.frame_start, sc.frame_end = 0, n
        for o in bpy.data.objects:
            o.select_set(o == rig)
        bpy.context.view_layer.objects.active = rig
        out = os.path.join(OUT_DIR, "Tick@%s.fbx" % name)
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
    __name__ = "__tick_anims__"
    exec(open(os.path.join(HERE, "render_tick.py"), encoding="utf-8").read())
    setup_stage()
    for name, act, n, loop in made:
        rig.animation_data.action = act
        evs = [f for _, f in EVENTS.get(name, [])]
        frames = sorted(set([0, n // 4, n // 2, (3 * n) // 4, n] + evs))[:8]
        shin = None
        if name == "LegGrab":
            bpy.ops.mesh.primitive_cylinder_add(radius=SHIN_R, depth=0.9, location=(GRAB["shin"].x, GRAB["shin"].y, 0.45))
            shin = bpy.context.active_object
        paths = []
        for f in frames:
            sc.frame_set(f)
            paths.append(shoot(os.path.join(RENDER_DIR, "_a_%s_%d.png" % (name, f)), -60, 10, (0, -0.1, 0.4), 1.9,
                               (420, 400)))
        sheet(paths, os.path.join(RENDER_DIR, "anim_%s.png" % name), 4)
        if shin:
            bpy.data.objects.remove(shin)
        print("SHEET", name, frames)
