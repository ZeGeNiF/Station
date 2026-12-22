# Удары робота V2 (правая сторона; левая — зеркало при импорте в Unity).
# Выполняется из build_anims.py через exec: там уже есть rig, reset, rot, set_dir, body_rot, leg_ik, fingers, FPS.
#
# Каждый удар — набор ключевых поз (spec) по кадрам; между ключами параметры плавно интерполируются,
# поза собирается каждый кадр (ноги через IK — опорная стопа не скользит), ключи снимаются на каждый кадр.
# Все удары начинаются и заканчиваются в боевой стойке (CombatIdle, кадр 0); если есть шаг —
# конечная стойка сдвинута вперёд на STEP (это уходит в root motion).
#
# Фазы (кадры при 30 fps) — для Animation Events:
#   windup_peak — пик замаха (сюда взрывная модификация вставит паузу-зарядку),
#   hit         — момент попадания (урон),
#   recover     — начало завершения (окно продолжения комбо открывается здесь и длится до конца клипа).
import math
from mathutils import Vector

BASE = dict(
    hx=0.0, hy=0.0, hz=-0.085, hyaw=-20.0, hroll=0.0, hpitch=0.0,
    syaw=6.0, spitch=8.0, cyaw=4.0, cpitch=5.0, nyaw=5.0, npitch=-3.0, hdpitch=5.0,
    LU=(0.16, -0.42, -0.89), LF=(-0.30, -0.70, 0.65), RU=(-0.20, -0.30, -0.93), RF=(0.38, -0.42, 0.82),
    Lcurl=80.0, Rcurl=80.0,
    LA=(0.12, -0.20, 0.12), LAy=-8.0, LAp=0.0,
    RA=(-0.16, 0.22, 0.12), RAy=-32.0, RAp=0.0,
)
BASE_YAW = BASE["hyaw"] + BASE["syaw"] + BASE["cyaw"] + BASE["nyaw"]


def S(**kw):
    return kw


def shifted(d):
    """Боевая стойка, сдвинутая вперёд на d (конец удара с шагом)."""
    return dict(hy=-d, LA=(0.12, -0.20 - d, 0.12), RA=(-0.16, 0.22 - d, 0.12))


def lerp(a, b, t):
    if isinstance(a, tuple):
        return tuple(x + (y - x) * t for x, y in zip(a, b))
    return a + (b - a) * t


EASE = {
    "smooth": lambda t: t * t * (3 - 2 * t),
    "in": lambda t: t * t,                       # разгон — удар «влетает» в цель
    "out": lambda t: 1 - (1 - t) * (1 - t),      # торможение после попадания
    "lin": lambda t: t,
}


def eval_spec(keys, f):
    """keys: [(frame, overrides, ease)], значения накапливаются от BASE."""
    full, acc = [], dict(BASE)
    for fr, ov, ease in keys:
        acc = dict(acc)
        acc.update(ov)
        full.append((fr, acc, ease))
    if f <= full[0][0]:
        return full[0][1]
    for (f0, a, _), (f1, b, ease) in zip(full[:-1], full[1:]):
        if f <= f1:
            t = EASE[ease]((f - f0) / (f1 - f0))
            return {k: lerp(a[k], b[k], t) for k in a}
    return full[-1][1]


def pose_spec(p):
    reset()
    hips = rig.pose.bones["Hips"]
    rot("Hips", "Z", p["hyaw"])
    rot("Hips", "Y", p["hroll"])
    rot("Hips", "X", p["hpitch"])
    hips.matrix = Matrix.Translation((p["hx"], p["hy"], p["hz"])) @ hips.matrix
    bpy.context.view_layer.update()
    rot("Spine", "Z", p["syaw"])
    rot("Spine", "X", p["spitch"])
    rot("Chest", "Z", p["cyaw"])
    rot("Chest", "X", p["cpitch"])
    rot("Neck", "Z", p["nyaw"])
    rot("Neck", "X", p["npitch"])
    # голова держит взгляд на цели: гасит разворот корпуса
    total = p["hyaw"] + p["syaw"] + p["cyaw"] + p["nyaw"]
    rot("Head", "Z", 4 - 0.8 * (total - BASE_YAW))
    rot("Head", "X", p["hdpitch"] - 0.5 * (p["hpitch"] + p["spitch"] + p["cpitch"] - 13))
    leg_ik("Left", p["LA"], p["LAy"], p["LAp"])
    leg_ik("Right", p["RA"], p["RAy"], p["RAp"])
    R = body_rot("Chest")
    set_dir("LeftArm", R @ Vector(p["LU"]))
    set_dir("LeftForeArm", R @ Vector(p["LF"]))
    set_dir("RightArm", R @ Vector(p["RU"]))
    set_dir("RightForeArm", R @ Vector(p["RF"]))
    fingers("Left", 1, p["Lcurl"], 40)
    fingers("Right", -1, p["Rcurl"], 40)


GUARD_L = dict(LU=(0.18, -0.25, -0.95), LF=(-0.22, -0.50, 0.84))   # левый кулак плотно у подбородка

ATTACKS = {
    # 1. Прямой удар задней (правой) рукой с подшагом.
    "ArmAttack1": dict(frames=16, step=0.12, windup_peak=5, hit=8, recover=10, keys=[
        (0, {}, "lin"),
        (5, S(hyaw=-26, syaw=2, cyaw=0, hz=-0.095, RU=(-0.25, -0.10, -0.96), RF=(0.35, -0.30, 0.88), **GUARD_L), "smooth"),
        (8, S(hyaw=0, syaw=14, cyaw=14, cpitch=9, hy=-0.12, hz=-0.10,
              RU=(0.05, -0.98, -0.18), RF=(0.08, -0.99, -0.05),
              LA=(0.12, -0.32, 0.12), RA=(-0.16, 0.16, 0.15), RAy=-10, RAp=28), "in"),
        (10, S(RF=(0.10, -0.97, -0.10), cyaw=15), "out"),
        (16, dict(BASE, **shifted(0.12)), "smooth"),
    ]),
    # 2. Боковой (хук) правой: широкая горизонтальная дуга — хорошо читается сверху.
    "ArmAttack2": dict(frames=22, step=0.08, windup_peak=7, hit=11, recover=13, keys=[
        (0, {}, "lin"),
        (7, S(hyaw=-34, syaw=0, cyaw=-4, hz=-0.10, RU=(-0.75, -0.20, -0.63), RF=(0.10, -0.75, 0.65),
              RAp=10, **GUARD_L), "smooth"),
        (11, S(hyaw=12, syaw=16, cyaw=18, hy=-0.08, RU=(-0.90, -0.35, -0.10), RF=(0.55, -0.83, 0.0),
               LA=(0.12, -0.28, 0.12), RA=(-0.16, 0.17, 0.15), RAy=20, RAp=25), "in"),
        (13, S(hyaw=16, syaw=20, cyaw=22, RU=(-0.80, -0.55, -0.10), RF=(0.70, -0.70, -0.05)), "out"),
        (22, dict(BASE, **shifted(0.08)), "smooth"),
    ]),
    # 3. Добивающий удар сверху (молот-кулак) с большим шагом вперёд — основа для молота.
    "ArmAttack3": dict(frames=32, step=0.45, windup_peak=12, hit=17, recover=20, keys=[
        (0, {}, "lin"),
        (12, S(hyaw=-28, hz=-0.07, hpitch=-4, spitch=0, cpitch=-6,
               RU=(-0.25, 0.35, 0.90), RF=(-0.05, 0.70, -0.70),
               LU=(0.25, -0.75, -0.60), LF=(0.0, -0.90, 0.40), LA=(0.12, -0.22, 0.16)), "smooth"),
        (17, S(hyaw=-5, hy=-0.36, hz=-0.16, hpitch=6, spitch=12, cpitch=10,
               RU=(-0.10, -0.97, -0.05), RF=(-0.05, -0.88, -0.45),
               LU=(0.30, -0.10, -0.95), LF=(0.10, 0.30, -0.95),
               LA=(0.12, -0.62, 0.12), RA=(-0.16, 0.20, 0.16), RAp=35), "in"),
        (20, S(hz=-0.18), "out"),
        (26, S(hy=-0.42, hz=-0.12, hpitch=3, spitch=12, cpitch=8, RA=(-0.16, -0.02, 0.24), RAp=10,
               **GUARD_L), "smooth"),
        (32, dict(BASE, **shifted(0.45)), "smooth"),
    ]),
    # 4. Прямой толчковый удар задней (правой) ногой.
    "LegAttack1": dict(frames=22, step=0.10, windup_peak=7, hit=10, recover=12, keys=[
        (0, {}, "lin"),
        (7, S(hz=-0.06, hyaw=-10, hpitch=-6, RA=(-0.12, -0.12, 0.50), RAy=0, RAp=-20, **GUARD_L), "smooth"),
        (10, S(hyaw=-5, hpitch=-14, spitch=2, cpitch=0, hy=-0.04,
               RA=(-0.10, -0.78, 0.60), RAp=-55), "in"),
        (12, S(RA=(-0.10, -0.76, 0.58)), "out"),
        (17, S(RA=(-0.14, -0.20, 0.40), RAp=-10, hpitch=-6), "smooth"),
        (22, dict(BASE, **shifted(0.10)), "smooth"),
    ]),
    # 5. Круговой удар правой ногой: разворот на опорной ноге, горизонтальная дуга.
    "LegAttack2": dict(frames=26, step=0.06, windup_peak=9, hit=13, recover=15, keys=[
        (0, {}, "lin"),
        (9, S(hyaw=10, hroll=-6, LAy=40, RA=(-0.25, -0.08, 0.50), RAy=-35, RAp=-30, **GUARD_L), "smooth"),
        (13, S(hyaw=45, hroll=-12, cyaw=-10, cpitch=-8, spitch=-4,
               RA=(0.15, -0.85, 0.85), RAy=-60, RAp=-20,
               RU=(-0.35, 0.45, -0.82), RF=(-0.20, 0.20, -0.95)), "in"),
        (15, S(hyaw=52, RA=(0.25, -0.75, 0.75)), "out"),
        (20, S(hyaw=10, hroll=-4, cyaw=0, cpitch=2, spitch=4, RA=(-0.25, 0.05, 0.40), RAy=-70, RAp=-10,
               RU=BASE["RU"], RF=BASE["RF"]), "smooth"),
        (26, dict(BASE, **shifted(0.06)), "smooth"),
    ]),
    # 6. Тяжёлый топчущий удар правой ногой с прыжком-шагом вперёд — основа для «взрывной» ноги.
    "LegAttack3": dict(frames=34, step=0.50, windup_peak=14, hit=18, recover=21, keys=[
        (0, {}, "lin"),
        (14, S(hz=-0.03, hpitch=-8, cpitch=-4, hyaw=-10, RA=(-0.12, -0.10, 0.62), RAy=-15, RAp=5,
               RU=(-0.35, -0.45, -0.30), RF=(0.30, -0.40, 0.86), LU=(0.35, -0.45, -0.30), LF=(-0.30, -0.40, 0.86)), "smooth"),
        (18, S(hy=-0.30, hz=-0.19, hpitch=10, spitch=14, cpitch=12, hyaw=-12,
               RA=(-0.12, -0.52, 0.12), RAp=0,
               RU=(-0.20, -0.40, -0.90), RF=(0.0, -0.50, -0.86), LU=(0.25, -0.30, -0.92), LF=(0.0, -0.50, -0.86),
               LA=(0.12, -0.20, 0.15), LAp=25), "in"),
        (21, S(hz=-0.20), "out"),
        (28, S(hy=-0.42, hz=-0.11, hpitch=2, spitch=10, cpitch=7, LA=(0.12, -0.52, 0.26), LAp=0,
               RA=(-0.16, -0.40, 0.18), RAy=-30, **GUARD_L,
               RU=BASE["RU"], RF=BASE["RF"]), "smooth"),
        (34, dict(BASE, **shifted(0.50)), "smooth"),
    ]),
}


def make_attack_fn(a):
    def fn(t):
        pose_spec(eval_spec(a["keys"], t * a["frames"]))
    fn.takes_phase = True
    return fn


ATTACK_CLIPS = [(n, make_attack_fn(a), a["frames"] / FPS, [i / a["frames"] for i in range(a["frames"] + 1)])
                for n, a in ATTACKS.items()]


def write_timings(path):
    lines = ["# Тайминги ударов StationRobotV2 (30 fps). Генерируется build_anims.py из attacks.py — не править руками.",
             "# Клипы *_R — правая сторона (как в файле), *_L — зеркало (Mirror при импорте Humanoid).",
             "# windup_peak — пик замаха (пауза-зарядка для взрывной модификации); hit — попадание (урон);",
             "# recover — начало завершения (окно продолжения комбо до конца клипа); step — смещение root motion вперёд, м.",
             "",
             "| клип | кадров | длина, с | windup_peak (кадр / с) | hit (кадр / с) | recover (кадр / с) | step, м |",
             "|---|---|---|---|---|---|---|"]
    for n, a in ATTACKS.items():
        f = a["frames"]
        lines.append("| %s | %d | %.3f | %d / %.3f | %d / %.3f | %d / %.3f | %.2f |" % (
            n, f, f / FPS, a["windup_peak"], a["windup_peak"] / FPS, a["hit"], a["hit"] / FPS,
            a["recover"], a["recover"] / FPS, a["step"]))
    lines += ["", "Нормированное время (для AnimationEvent.time в долях клипа: время_с / длина_с) считается из таблицы."]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
