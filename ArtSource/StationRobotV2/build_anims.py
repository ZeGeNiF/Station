# Анимации робота V2: спокойная стойка (Idle) и боевая стойка (CombatIdle).
# Запуск: blender -b StationRobotV2.blend --python build_anims.py [-- norender] [-- noexport]
# Позы задаются поворотами костей вокруг мировых осей (как в render_views.py), затем
# снимаются ключи с локальных поворотов. Циклы бесшовные: последний кадр = первый.
import bpy, math, os, sys
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
ANIM_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "StationRobotV2", "Animations")
RENDER_DIR = os.path.join(HERE, "renders")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FPS = 30

sc = bpy.context.scene
sc.render.fps = FPS
rig = bpy.data.objects["Armature"]
for pb in rig.pose.bones:
    pb.rotation_mode = "QUATERNION"


def reset():
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def rot(name, axis, deg):
    if abs(deg) < 1e-6:
        return
    pb = rig.pose.bones[name]
    M = pb.matrix.copy()
    piv = M.translation.copy()
    pb.matrix = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-piv) @ M
    bpy.context.view_layer.update()


def fingers(S, s, curl, thumb):
    """Сгиб пальцев к ладони: ось сгиба = мировая Y T-позы, повёрнутая вместе с кистью."""
    hb = rig.pose.bones[S + "Hand"]
    axis = (hb.matrix.to_3x3() @ hb.bone.matrix_local.to_3x3().inverted()) @ Vector((0, 1, 0))
    for f in ("Index", "Middle", "Ring"):
        for i, k in ((1, 1.0), (2, 1.1), (3, 0.8)):
            rot("%sHand%s%d" % (S, f, i), axis, curl * k * s)
    for i in (1, 2, 3):
        rot("%sHandThumb%d" % (S, i), axis, thumb * s)


def ground():
    """Опустить таз так, чтобы нижняя точка стоп была на полу."""
    dg = bpy.context.evaluated_depsgraph_get()
    mz = min((o.matrix_world @ v.co).z for o in bpy.data.objects if o.name.startswith("Part_LowerLeg")
             for v in o.evaluated_get(dg).data.vertices)
    pb = rig.pose.bones["Hips"]
    pb.matrix = Matrix.Translation((0, 0, -mz)) @ pb.matrix
    bpy.context.view_layer.update()


# ---------------------------------------------------------------- позы (b = фаза дыхания 0..1)
def pose_idle(b):
    reset()
    rot("Spine", "X", 2.0 - 0.6 * b)
    rot("Chest", "X", 1.0 - 1.4 * b)          # вдох: грудь чуть раскрывается
    rot("Neck", "X", 1.5)
    rot("Head", "X", 2.0 + 0.8 * b)
    rot("Head", "Z", 1.0 * math.sin(b * math.pi))
    for S, s in (("Left", 1), ("Right", -1)):
        rot(S + "Shoulder", "Y", -1.2 * b * s)  # плечи слегка поднимаются на вдохе
        rot(S + "Arm", "Y", (78 - 1.0 * b) * s)
        rot(S + "Arm", "X", -3)
        rot(S + "Arm", "Z", -6 * s)            # кисти чуть развёрнуты к бедру
        rot(S + "ForeArm", "X", -12 - 2 * b)
        rot(S + "Hand", "Y", 4 * s)
        fingers(S, s, 16 + 3 * b, 8)
        rot(S + "UpLeg", "Y", 2.5 * s)
        rot(S + "UpLeg", "X", -4)
        rot(S + "Leg", "X", 8)
        rot(S + "Foot", "X", -4)
        rot(S + "Foot", "Y", -2.5 * s)
    ground()


def set_dir(name, d):
    """Повернуть кость (вокруг её начала) так, чтобы она смотрела вдоль d (мир)."""
    pb = rig.pose.bones[name]
    M = pb.matrix.copy()
    cur = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
    q = cur.rotation_difference(Vector(d).normalized())
    piv = M.translation.copy()
    pb.matrix = Matrix.Translation(piv) @ q.to_matrix().to_4x4() @ Matrix.Translation(-piv) @ M
    bpy.context.view_layer.update()


def body_rot(bone="Chest"):
    pb = rig.pose.bones[bone]
    return pb.matrix.to_3x3() @ pb.bone.matrix_local.to_3x3().inverted()


def leg_ik(S, ankle, foot_yaw, pitch=0.0):
    """Двухзвенный IK: бедро+голень до точки голеностопа, колено вперёд; стопа ровно, с разворотом."""
    up, lo = rig.pose.bones[S + "UpLeg"], rig.pose.bones[S + "Leg"]
    L1, L2 = up.bone.length, lo.bone.length
    H = rig.matrix_world @ up.head
    A = Vector(ankle)
    d = min((A - H).length, (L1 + L2) * 0.999)
    u = (A - H).normalized()
    fwd = Matrix.Rotation(math.radians(foot_yaw), 3, "Z") @ Vector((0, -1, 0))
    n = (fwd - fwd.dot(u) * u).normalized()
    a = (L1 * L1 - L2 * L2 + d * d) / (2 * d)
    h = math.sqrt(max(L1 * L1 - a * a, 0))
    K = H + u * a + n * h
    set_dir(S + "UpLeg", K - H)
    set_dir(S + "Leg", A - K)
    rest = rig.pose.bones[S + "Foot"].bone
    rest_dir = (rest.tail_local - rest.head_local)
    set_dir(S + "Foot", Matrix.Rotation(math.radians(foot_yaw), 3, "Z") @ Matrix.Rotation(math.radians(pitch), 3, "X") @ rest_dir)


def pose_combat(b):
    """Левая нога впереди, корпус развёрнут вправо, кулаки у подбородка, колени согнуты."""
    reset()
    hips = rig.pose.bones["Hips"]
    rot("Hips", "Z", -20)
    hips.matrix = Matrix.Translation((0, 0, -0.085 - 0.012 * b)) @ hips.matrix
    bpy.context.view_layer.update()
    rot("Spine", "Z", 6)
    rot("Spine", "X", 8 + 1.0 * b)
    rot("Chest", "Z", 4)
    rot("Chest", "X", 5 - 1.5 * b)
    rot("Neck", "Z", 5)
    rot("Neck", "X", -3)
    rot("Head", "Z", 4)
    rot("Head", "X", 5)
    ax = 0.12                                        # голеностоп над полом (как в покое)
    leg_ik("Left", (0.12, -0.20, ax), -8)
    leg_ik("Right", (-0.16, 0.22, ax), -32)
    # руки в системе груди: x — влево от робота, -y — вперёд, z — вверх
    R = body_rot("Chest")
    rot("LeftShoulder", "Y", -2 * b)
    rot("RightShoulder", "Y", 2 * b)
    set_dir("LeftArm", R @ Vector((0.16, -0.42, -0.89 + 0.02 * b)))
    set_dir("LeftForeArm", R @ Vector((-0.30, -0.70, 0.65)))
    set_dir("RightArm", R @ Vector((-0.20, -0.30, -0.93 + 0.02 * b)))
    set_dir("RightForeArm", R @ Vector((0.38, -0.42, 0.82)))
    for S, s in (("Left", 1), ("Right", -1)):
        fingers(S, s, 80, 40)


# ---------------------------------------------------------------- бег
RUN_FRAMES = 18          # 0.6 с на полный цикл (два шага), рассчитан на 5 м/с (Movement.speed)
STANCE = 0.30            # доля цикла на опоре: 0.18 с * 5 м/с = 0.9 м хода стопы
FRONT, BACK = -0.40, 0.50  # где стопа касается земли / отрывается (Y относительно таза; -Y = вперёд)
ANKLE = 0.12


def smooth(x):
    return x * x * (3 - 2 * x)


def foot_track(p):
    """Траектория голеностопа и наклон стопы для фазы ноги p (0 = касание пяткой впереди)."""
    p %= 1.0
    if p < STANCE:
        s = p / STANCE
        y = FRONT + (BACK - FRONT) * s
        pitch = -8 + 8 * smooth(min(s / 0.25, 1)) + 34 * smooth(max(0, (s - 0.6) / 0.4))  # пятка -> плоско -> носок
        z = ANKLE + max(0.0, 0.14 * math.sin(math.radians(pitch)))                        # пятка отрывается на толчке
    else:
        s = (p - STANCE) / (1 - STANCE)
        y = BACK + (FRONT - BACK) * smooth(s)
        z = ANKLE + 0.34 * math.sin(math.pi * s ** 0.75)   # подъём раньше середины — пятка уходит назад-вверх
        pitch = 26 * (1 - smooth(s)) - 8 * smooth(s)
    return y, z, pitch


def pose_run(t):
    reset()
    w = 2 * math.pi * t
    hips = rig.pose.bones["Hips"]
    # таз: ниже всего в середине опоры (t≈0.2/0.7), выше всего в полёте; качание к опорной ноге
    bob = -0.11 + 0.03 * math.cos(2 * w - 2 * math.pi * 0.45 * 2)
    sway = 0.012 * math.cos(w - 2 * math.pi * 0.2)
    rot("Hips", "Z", 8 * math.cos(w))            # таз доворачивается к выносимой ноге
    rot("Hips", "Y", -2.5 * math.sin(w))          # лёгкий крен
    rot("Hips", "X", 16)                          # общий наклон вперёд
    hips.matrix = Matrix.Translation((sway, -0.03, bob)) @ hips.matrix
    bpy.context.view_layer.update()
    rot("Spine", "Z", -5 * math.cos(w))           # грудь — в противофазе тазу
    rot("Spine", "X", 4)
    rot("Chest", "Z", -5 * math.cos(w))
    rot("Chest", "X", 2 + 1.5 * math.cos(2 * w))  # небольшая «посадка» груди на ударе
    rot("Neck", "Z", 4 * math.cos(w))
    rot("Neck", "X", -9)
    rot("Head", "Z", 2 * math.cos(w))
    rot("Head", "X", -2)
    # ноги: левая касается земли при t=0, правая при t=0.5
    for S, sx, ph in (("Left", 1, 0.0), ("Right", -1, 0.5)):
        y, z, pitch = foot_track(t - ph)
        leg_ik(S, (sx * 0.105, y, z), 0, pitch)
    # руки: сдержанная работа согнутыми руками, без размашистых махов
    R = body_rot("Chest")
    for S, sx, ph in (("Left", 1, 0.5), ("Right", -1, 0.0)):
        swing = math.cos(w - 2 * math.pi * ph)               # +1 = рука впереди
        th_u = math.radians(4 + 30 * swing)                    # плечо: вперёд/назад
        th_f = th_u + math.radians(80 + 10 * swing)          # локоть согнут ~90°
        up = Vector((sx * 0.14, -math.sin(th_u), -math.cos(th_u)))
        fo = Vector((-sx * (0.18 + 0.08 * max(swing, 0)), -math.sin(th_f), -math.cos(th_f)))
        set_dir(S + "Arm", R @ up)
        set_dir(S + "ForeArm", R @ fo)
        fingers(S, sx, 62, 30)


pose_run.takes_phase = True


# ---------------------------------------------------------------- снятие ключей
def make_action(name, pose_fn, seconds, keys):
    act = bpy.data.actions.new(name)
    if rig.animation_data is None:
        rig.animation_data_create()
    rig.animation_data.action = act
    last = int(round(seconds * FPS))
    for t in keys:                              # t: доля цикла 0..1
        b = t if getattr(pose_fn, "takes_phase", False) else 0.5 - 0.5 * math.cos(t * 2 * math.pi)
        pose_fn(b)
        f = int(round(t * last))
        for pb in rig.pose.bones:
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if pb.name == "Hips":
                pb.keyframe_insert("location", frame=f)
    act.use_fake_user = True
    return act, last


CLIPS = [("Idle", pose_idle, 3.2, [0, 0.25, 0.5, 0.75, 1.0]),
         ("CombatIdle", pose_combat, 1.6, [0, 0.25, 0.5, 0.75, 1.0]),
         ("Run", pose_run, RUN_FRAMES / FPS, [i / RUN_FRAMES for i in range(RUN_FRAMES + 1)])]
exec(open(os.path.join(HERE, "attacks.py"), encoding="utf-8").read())
CLIPS += ATTACK_CLIPS
write_timings(os.path.join(HERE, "attack_timings.md"))
if "only" in ARGS:   # -- only Name1,Name2 : собрать только эти клипы
    _only = ARGS[ARGS.index("only") + 1].split(",")
    CLIPS = [c for c in CLIPS if c[0] in _only]
made = []
for name, fn, sec, keys in CLIPS:
    act, last = make_action(name, fn, sec, keys)
    made.append((name, act, last))
    print("ACTION", name, "frames 0..%d" % last)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "StationRobotV2_Anims.blend"))

# ---------------------------------------------------------------- экспорт клипов
if "noexport" not in ARGS:
    os.makedirs(ANIM_DIR, exist_ok=True)
    for name, act, last in made:
        rig.animation_data.action = act
        sc.frame_start, sc.frame_end = 0, last
        for o in bpy.data.objects:
            o.select_set(o == rig)
        bpy.context.view_layer.objects.active = rig
        out = os.path.join(ANIM_DIR, "StationRobotV2@%s.fbx" % name)
        bpy.ops.export_scene.fbx(
            filepath=out, use_selection=True, object_types={"ARMATURE"},
            apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
            axis_forward="-Z", axis_up="Y", add_leaf_bones=False,
            primary_bone_axis="Y", secondary_bone_axis="X", armature_nodetype="NULL",
            bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
            bake_anim_step=1.0, bake_anim_simplify_factor=0.0)
        print("EXPORTED", out)

# ---------------------------------------------------------------- превью-рендеры поз
if "norender" not in ARGS:
    RIG_NAME = "Armature"
    exec(open(os.path.join(HERE, "render_poses.py"), encoding="utf-8").read())
