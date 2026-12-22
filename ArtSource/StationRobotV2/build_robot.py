# Station — робот-герой V2. Генерация модели в Blender (запуск: blender -b --python build_robot.py)
# Система координат Blender: Z вверх, персонаж смотрит в -Y, его левая сторона = +X.
# Модель строится в T-позе (рука вдоль +X), детали рук описываются "в висячем" положении
# относительно плечевого шарнира и затем поворачиваются в T-позу матрицей.
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
RENDER_DIR = os.path.join(HERE, "renders")
os.makedirs(RENDER_DIR, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DO_RENDER = "norender" not in ARGS

bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------------- материалы
MAT_NAMES = ["SR2_Armor", "SR2_Frame", "SR2_Joint", "SR2_Visor", "SR2_Eye"]
MI = {"Armor": 0, "Frame": 1, "Joint": 2, "Visor": 3, "Eye": 4}


def make_mat(name, color, metal, rough, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


MATS = [
    make_mat("SR2_Armor", (0.42, 0.43, 0.45), 0.25, 0.42),
    make_mat("SR2_Frame", (0.018, 0.018, 0.02), 0.5, 0.5),
    make_mat("SR2_Joint", (0.035, 0.036, 0.04), 0.9, 0.3),
    make_mat("SR2_Visor", (0.008, 0.008, 0.01), 0.3, 0.12),
    make_mat("SR2_Eye", (1.0, 0.04, 0.02), 0.0, 0.3, (1.0, 0.03, 0.02), 4.0),
]

# ---------------------------------------------------------------- примитивы (bmesh)


def R(z, w, d, c=0.01, rf=0.0, rb=0.0, cx=0.0, cy=0.0):
    """Сечение лофта: высота z, ширина w (X), глубина d (Y), фаска c, выступ спереди rf / сзади rb."""
    return (z, w, d, c, rf, rb, cx, cy)


def ring_pts(w, d, c, rf, rb, cx, cy):
    c = max(0.0015, min(c, w * 0.45, d * 0.45))
    pts = [(0, -d / 2 - rf), (w / 2 - c, -d / 2), (w / 2, -d / 2 + c), (w / 2, d / 2 - c),
           (w / 2 - c, d / 2), (0, d / 2 + rb), (-w / 2 + c, d / 2), (-w / 2, d / 2 - c),
           (-w / 2, -d / 2 + c), (-w / 2 + c, -d / 2)]
    return [(x + cx, y + cy) for x, y in pts]


def loft(specs, cap0=True, cap1=True):
    bm = bmesh.new()
    rings = []
    for (z, w, d, c, rf, rb, cx, cy) in specs:
        rings.append([bm.verts.new((x, y, z)) for x, y in ring_pts(w, d, c, rf, rb, cx, cy)])
    n = len(rings[0])
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if cap0:
        bm.faces.new(list(reversed(rings[0])))
    if cap1:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def loft_y(specs):
    """Лофт вдоль оси -Y (для стоп): в R() z -> координата Y, d -> высота, cy -> -высота центра."""
    bm = loft(specs)
    bmesh.ops.transform(bm, matrix=Matrix.Rotation(math.radians(-90), 4, "X"), verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def box(cx, cy, cz, sx, sy, sz, c=0.004):
    return loft([R(cz - sz / 2, sx, sy, c, cx=cx, cy=cy), R(cz + sz / 2, sx, sy, c, cx=cx, cy=cy)])


AXIS_ROT = {"X": Matrix.Rotation(math.radians(90), 4, "Y"),
            "Y": Matrix.Rotation(math.radians(90), 4, "X"),
            "Z": Matrix.Identity(4)}


def cyl(center, r, length, axis="X", segs=16, r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r,
                          radius2=r if r2 is None else r2, depth=length,
                          matrix=Matrix.Translation(center) @ AXIS_ROT[axis])
    return bm


def cyl_between(p1, p2, r, segs=8):
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r,
                          depth=d.length, matrix=Matrix.Translation((p1 + p2) / 2) @ rot)
    return bm


def box_between(p1, p2, sx, sy, c=0.003):
    """Брусок от p1 до p2 (ось бруска = отрезок), сечение sx * sy."""
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    bm = loft([R(0, sx, sy, c), R(d.length, sx, sy, c)])
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(p1) @ rot, verts=bm.verts)
    return bm


def sphere(center, r, u=12, v=8):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r, matrix=Matrix.Translation(center))
    return bm


def boolean_cut(bm, cutter_bm, op="DIFFERENCE"):
    """Вычесть cutter из bm (через модификатор Boolean), вернуть новый bmesh."""
    objs = []
    for nm, b in (("_bool_a", bm), ("_bool_b", cutter_bm)):
        me = bpy.data.meshes.new(nm)
        b.to_mesh(me)
        b.free()
        ob = bpy.data.objects.new(nm, me)
        bpy.context.scene.collection.objects.link(ob)
        objs.append(ob)
    a, c = objs
    mod = a.modifiers.new("cut", "BOOLEAN")
    mod.operation = op
    mod.object = c
    mod.solver = "EXACT"
    dg = bpy.context.evaluated_depsgraph_get()
    ev = a.evaluated_get(dg)
    out = bmesh.new()
    out.from_mesh(ev.to_mesh())
    ev.to_mesh_clear()
    for ob in objs:
        me = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
    return out


def bevel(bm, width, segs=1, angle=35):
    if width <= 0:
        return
    edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0) > math.radians(angle)]
    if edges:
        bmesh.ops.bevel(bm, geom=edges, offset=width, segments=segs, profile=0.5,
                        affect="EDGES", clamp_overlap=True)


BEVEL = {"Armor": 0.008, "Frame": 0.005, "Joint": 0.003, "Visor": 0.004, "Eye": 0.0}

# ---------------------------------------------------------------- части-меши


class Part:
    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.dl = self.bm.verts.layers.deform.verify()
        self.groups = []

    def add(self, piece, mat, bone, matrix=None, bev=None, mirror=False):
        bevel(piece, BEVEL[mat] if bev is None else bev)
        if matrix is not None:
            bmesh.ops.transform(piece, matrix=matrix, verts=piece.verts)
        if mirror:
            bmesh.ops.transform(piece, matrix=Matrix.Scale(-1, 4, (1, 0, 0)), verts=piece.verts)
            bmesh.ops.reverse_faces(piece, faces=piece.faces)
            bone = mirror_name(bone)
        for f in piece.faces:
            f.material_index = MI[mat]
        me = bpy.data.meshes.new("_tmp")
        piece.to_mesh(me)
        piece.free()
        n0 = len(self.bm.verts)
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        if bone not in self.groups:
            self.groups.append(bone)
        gi = self.groups.index(bone)
        self.bm.verts.ensure_lookup_table()
        for v in self.bm.verts[n0:]:
            v[self.dl][gi] = 1.0

    def add_sym(self, builder, mat, bone, matrix=None, bev=None):
        """Левая деталь + зеркальная правая (для торса)."""
        self.add(builder(), mat, bone, matrix, bev)
        self.add(builder(), mat, bone, matrix, bev, mirror=True)

    def mirrored(self, name):
        p = Part(name)
        p.bm.free()
        p.bm = self.bm.copy()
        p.dl = p.bm.verts.layers.deform.verify()
        bmesh.ops.transform(p.bm, matrix=Matrix.Scale(-1, 4, (1, 0, 0)), verts=p.bm.verts)
        bmesh.ops.reverse_faces(p.bm, faces=p.bm.faces)
        p.groups = [mirror_name(g) for g in self.groups]
        return p

    def build(self):
        bm = self.bm
        for f in bm.faces:
            f.smooth = True
        for e in bm.edges:
            e.smooth = e.is_manifold and e.calc_face_angle(0) < math.radians(28)
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        used = sorted({p.material_index for p in me.polygons})
        remap = {old: new for new, old in enumerate(used)}
        for old in used:
            me.materials.append(MATS[old])
        mi = [0] * len(me.polygons)
        me.polygons.foreach_get("material_index", mi)
        me.polygons.foreach_set("material_index", [remap[i] for i in mi])
        # меши частей: Part_* (имя "Head" занято костью Humanoid); разъёмы остаются Socket_*
        ob = bpy.data.objects.new(self.name if self.name.startswith("Socket_") else "Part_" + self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        for g in self.groups:
            ob.vertex_groups.new(name=g)
        return ob


def mirror_name(n):
    if n.startswith("Left"):
        return "Right" + n[4:]
    if n.startswith("Right"):
        return "Left" + n[5:]
    return n


# ---------------------------------------------------------------- ключевые точки
SHOULDER = Vector((0.232, 0.0, 1.478))   # плечевой шарнир (левый)
UPPER_ARM = 0.30
FOREARM = 0.27
HIP = Vector((0.10, 0.0, 1.02))
KNEE_Z = 0.56
ANKLE_Z = 0.12
# Рука описывается "висящей" (вниз по -Z от плеча), в T-позу её поворачивает ARM_L.
ARM_L = Matrix.Translation(SHOULDER) @ Matrix.Rotation(math.radians(-90), 4, "Y")
ELB = -UPPER_ARM
WRI = -(UPPER_ARM + FOREARM)

# Пальцы (в висячей системе руки): основание, направление, длины фаланг
FINGERS = {
    "Index":  (Vector((-0.002, -0.027, WRI - 0.095)), 0.019),
    "Middle": (Vector((-0.002, 0.000, WRI - 0.099)), 0.020),
    "Ring":   (Vector((-0.002, 0.027, WRI - 0.093)), 0.018),
}
FINGER_SEG = [0.032, 0.026, 0.022]
THUMB_BASE = Vector((-0.010, -0.034, WRI - 0.030))
THUMB_DIR = Vector((-0.30, -0.55, -0.78)).normalized()
THUMB_SEG = [0.030, 0.024, 0.020]

# ---------------------------------------------------------------- ТОРС
torso = Part("Torso")
# таз
torso.add(loft([R(0.955, 0.15, 0.11, 0.035), R(1.11, 0.20, 0.14, 0.04)]), "Frame", "Hips")
torso.add(loft([R(0.975, 0.12, 0.14, 0.04, rf=0.006),
                R(1.02, 0.235, 0.18, 0.055, rf=0.014, rb=0.006),
                R(1.075, 0.255, 0.185, 0.06, rf=0.012, rb=0.006),
                R(1.105, 0.22, 0.16, 0.05)]), "Armor", "Hips")
# поясница — сплошной чёрный блок
torso.add(loft([R(1.10, 0.15, 0.11, 0.035), R(1.18, 0.13, 0.10, 0.032), R(1.27, 0.17, 0.12, 0.04)]), "Frame", "Spine")
torso.add(loft([R(1.14, 0.075, 0.035, 0.014, rf=0.004, cy=-0.07),
                R(1.20, 0.11, 0.04, 0.016, rf=0.008, cy=-0.074),
                R(1.25, 0.13, 0.04, 0.016, rf=0.008, cy=-0.078)]), "Armor", "Spine")
# грудь — широкая клиновидная
torso.add(loft([R(1.26, 0.25, 0.16, 0.05), R(1.50, 0.29, 0.17, 0.05)]), "Frame", "Chest")
torso.add(loft([R(1.245, 0.19, 0.15, 0.045, rf=0.008),
                R(1.31, 0.30, 0.20, 0.06, rf=0.028, rb=0.008, cy=-0.008),
                R(1.44, 0.33, 0.21, 0.065, rf=0.024, rb=0.01, cy=-0.01),
                R(1.505, 0.29, 0.185, 0.06, rf=0.01, cy=-0.004),
                R(1.535, 0.20, 0.14, 0.045)]), "Armor", "Chest")
torso.add(cyl(Vector((0, 0.0, 1.545)), 0.07, 0.05, "Z", 16), "Frame", "Chest")  # воротник
# ключицы (наплечник теперь на руке и отрывается вместе с ней)
torso.add_sym(lambda: box((0.10 + SHOULDER.x - 0.03) / 2, 0.0, SHOULDER.z, SHOULDER.x - 0.13, 0.08, 0.07, 0.022),
              "Frame", "LeftShoulder")
torso_ob = torso.build()

# ---------------------------------------------------------------- ГОЛОВА (+шея)
head = Part("Head")
head.add(cyl(Vector((0, 0.0, 1.575)), 0.036, 0.08, "Z", 12), "Frame", "Neck")


def head_shell():
    bm = loft([R(1.59, 0.09, 0.11, 0.03, cy=-0.02),
               R(1.63, 0.145, 0.18, 0.045, cy=-0.01),
               R(1.70, 0.165, 0.205, 0.055, rb=0.01),
               R(1.755, 0.15, 0.19, 0.055, rb=0.006),
               R(1.785, 0.095, 0.13, 0.035)])
    bevel(bm, BEVEL["Armor"])
    return bm


EYE = Vector((0, -0.10, 1.688))
# лицевая панель = поверхность того же шлема, раздутая на 3.5%, вырезанная по форме «щита» спереди:
# повторяет кривизну головы и лишь чуть выступает над ней
face = head_shell()
bmesh.ops.scale(face, vec=(1.035, 1.035, 1.035), space=Matrix.Translation((0, 0.01, -1.69)), verts=face.verts)
region = cyl(Vector((0, -0.115, 1.672)), 0.06, 0.17, "Y", 24)   # овальная лицевая панель
bmesh.ops.scale(region, vec=(1, 1, 1.22), space=Matrix.Translation((0, 0.115, -1.672)), verts=region.verts)
face = boolean_cut(face, region, "INTERSECT")
face = boolean_cut(face, cyl(Vector((0, -0.1475, EYE.z)), 0.019, 0.105, "Y", 20))      # гнездо глаза
shell = boolean_cut(head_shell(), cyl(Vector((0, -0.145, EYE.z)), 0.0205, 0.11, "Y", 20))
head.add(shell, "Armor", "Head", bev=0)
head.add(face, "Visor", "Head", bev=0)
eye = sphere(Vector((0, -0.093, EYE.z)), 0.0155, 14, 8)
bmesh.ops.scale(eye, vec=(1, 0.5, 1), space=Matrix.Translation((0, 0.093, -EYE.z)), verts=eye.verts)
head.add(eye, "Eye", "Head")
for s in (1, -1):
    head.add(cyl(Vector((s * 0.085, 0.006, 1.69)), 0.036, 0.022, "X", 16), "Armor", "Head")
    head.add(cyl(Vector((s * 0.098, 0.006, 1.69)), 0.022, 0.012, "X", 12), "Frame", "Head")
head_ob = head.build()

# ---------------------------------------------------------------- РУКА (левая; правая — зеркало)
ua = Part("UpperArm_L")
ua.add(cyl(Vector((0, 0, 0)), 0.052, 0.09, "X", 16), "Joint", "LeftArm", ARM_L)
# наплечник (на руке, отрывается вместе с ней): полый колпак, открытый к торсу и снизу,
# прикрывает чёрный плечевой шарнир сверху и снаружи
PAD = [(0.075, 0.09, 0.10, 0.03, 0, 0, 0.012),
       (0.048, 0.148, 0.145, 0.046, 0.008, 0.005, 0.016),
       (-0.025, 0.152, 0.148, 0.05, 0.01, 0.005, 0.019),
       (-0.085, 0.12, 0.122, 0.042, 0, 0, 0.022)]
pad = loft([R(z, w, d, c, rf=rf, rb=rb, cx=cx) for z, w, d, c, rf, rb, cx in PAD])
bevel(pad, BEVEL["Armor"])
k = 0.86
cut = [R(z * k - 0.02, w * k, d * k, c * k, cx=cx * k - 0.015) for z, w, d, c, rf, rb, cx in PAD]
cut.append(R(-0.25, PAD[-1][1] * k, PAD[-1][2] * k, PAD[-1][3] * k, cx=PAD[-1][6] * k - 0.015))
pad = boolean_cut(pad, loft(cut))
ua.add(pad, "Armor", "LeftArm", ARM_L, bev=0)
ua.add(loft([R(-0.03, 0.084, 0.088, 0.026), R(-0.16, 0.08, 0.084, 0.025), R(ELB + 0.02, 0.066, 0.07, 0.021)]), "Frame", "LeftArm", ARM_L)

la = Part("LowerArm_L")
la.add(cyl(Vector((0, 0, ELB)), 0.046, 0.082, "X", 16), "Joint", "LeftForeArm", ARM_L)
la.add(loft([R(ELB - 0.02, 0.062, 0.062, 0.018), R(WRI + 0.015, 0.052, 0.052, 0.015)]), "Frame", "LeftForeArm", ARM_L)
la.add(loft([R(ELB - 0.03, 0.08, 0.085, 0.026, cx=0.005),
             R(ELB - 0.09, 0.112, 0.108, 0.035, rf=0.01, rb=0.004, cx=0.008),
             R(ELB - 0.19, 0.098, 0.095, 0.03, rf=0.006, cx=0.006),
             R(ELB - 0.235, 0.075, 0.075, 0.022, cx=0.004)]), "Armor", "LeftForeArm", ARM_L)
la.add(cyl(Vector((0, 0, WRI)), 0.025, 0.056, "Y", 12), "Joint", "LeftHand", ARM_L)
# кисть: ладонь к телу (-X), тыльная сторона +X, большой палец вперёд (-Y)
la.add(loft([R(WRI - 0.014, 0.036, 0.072, 0.012), R(WRI - 0.09, 0.034, 0.084, 0.012)]), "Frame", "LeftHand", ARM_L)
la.add(loft([R(WRI - 0.02, 0.014, 0.066, 0.006, cx=0.022), R(WRI - 0.085, 0.014, 0.078, 0.006, cx=0.022)]),
       "Armor", "LeftHand", ARM_L, bev=0.003)
la.add(cyl(Vector((0, 0, WRI - 0.092)), 0.012, 0.086, "Y", 10), "Joint", "LeftHand", ARM_L)
for fname, (base, w) in FINGERS.items():
    p = base.copy()
    for i, L in enumerate(FINGER_SEG):
        q = p + Vector((0, 0, -L))
        bone = "LeftHand%s%d" % (fname, i + 1)
        la.add(box_between(p, q - Vector((0, 0, -0.002)), w, w * 1.05, 0.003),
               "Armor" if i == 2 else "Frame", bone, ARM_L, bev=0.002)
        p = q
p = THUMB_BASE.copy()
for i, L in enumerate(THUMB_SEG):
    q = p + THUMB_DIR * L
    la.add(box_between(p, q - THUMB_DIR * 0.002, 0.021, 0.021, 0.003),
           "Armor" if i == 2 else "Frame", "LeftHandThumb%d" % (i + 1), ARM_L, bev=0.002)
    p = q

# ---------------------------------------------------------------- НОГА (левая)
ul = Part("UpperLeg_L")
H = HIP
ul.add(cyl(H, 0.056, 0.09, "X", 16), "Joint", "LeftUpLeg")
ul.add(loft([R(H.z - 0.03, 0.104, 0.108, 0.032, cx=H.x), R(H.z - 0.16, 0.10, 0.104, 0.03, cx=H.x), R(KNEE_Z + 0.03, 0.078, 0.08, 0.024, cx=H.x)]),
       "Frame", "LeftUpLeg")

ll = Part("LowerLeg_L")
ll.add(cyl(Vector((H.x, 0, KNEE_Z)), 0.05, 0.094, "X", 16), "Joint", "LeftLeg")
# наколенник — на самом колене, едет вместе с голенью
ll.add(loft([R(KNEE_Z + 0.065, 0.075, 0.035, 0.014, cx=H.x, cy=-0.04),
             R(KNEE_Z + 0.01, 0.10, 0.05, 0.02, rf=0.012, cx=H.x, cy=-0.05),
             R(KNEE_Z - 0.05, 0.085, 0.045, 0.018, rf=0.008, cx=H.x, cy=-0.046)]), "Armor", "LeftLeg")
ll.add(loft([R(KNEE_Z - 0.02, 0.074, 0.074, 0.022, cx=H.x), R(ANKLE_Z + 0.02, 0.06, 0.06, 0.018, cx=H.x)]),
       "Frame", "LeftLeg")
ll.add(loft([R(KNEE_Z - 0.025, 0.09, 0.09, 0.028, rf=0.012, cx=H.x, cy=-0.014),
             R(KNEE_Z - 0.10, 0.118, 0.122, 0.036, rf=0.018, rb=0.006, cx=H.x, cy=-0.006),
             R(KNEE_Z - 0.25, 0.104, 0.11, 0.032, rf=0.012, rb=0.004, cx=H.x, cy=-0.004),
             R(KNEE_Z - 0.325, 0.076, 0.082, 0.022, rf=0.004, cx=H.x, cy=-0.008)]), "Armor", "LeftLeg")
ll.add(cyl(Vector((H.x, 0, ANKLE_Z)), 0.04, 0.09, "X", 16), "Joint", "LeftFoot")
# стопа
ll.add(loft_y([R(0.075, 0.088, 0.024, 0.006, cx=H.x, cy=-0.012),
               R(-0.19, 0.092, 0.024, 0.006, cx=H.x, cy=-0.012)]), "Frame", "LeftFoot")
ll.add(loft_y([R(0.07, 0.078, 0.06, 0.02, cx=H.x, cy=-0.058),
               R(0.025, 0.10, 0.10, 0.026, rf=0.004, cx=H.x, cy=-0.076),
               R(-0.05, 0.102, 0.086, 0.026, rf=0.006, cx=H.x, cy=-0.068),
               R(-0.105, 0.096, 0.062, 0.022, rf=0.004, cx=H.x, cy=-0.054)]), "Armor", "LeftFoot")
ll.add(loft_y([R(-0.118, 0.094, 0.05, 0.018, rf=0.004, cx=H.x, cy=-0.046),
               R(-0.165, 0.09, 0.04, 0.016, rf=0.004, cx=H.x, cy=-0.04),
               R(-0.198, 0.076, 0.022, 0.01, cx=H.x, cy=-0.032)]), "Armor", "LeftToeBase")



# правые части — зеркало левых (до build, т.к. build освобождает bmesh)
ua_r, la_r, ul_r, ll_r = (ua.mirrored("UpperArm_R"), la.mirrored("LowerArm_R"),
                          ul.mirrored("UpperLeg_R"), ll.mirrored("LowerLeg_R"))
limb_objs = [p.build() for p in (ua, la, ul, ll, ua_r, la_r, ul_r, ll_r)]

# ---------------------------------------------------------------- разъёмы (культи)
sockets = []
for side, sx in (("L", 1), ("R", -1)):
    s = Part("Socket_UpperArm_" + side)
    bone = "LeftShoulder" if side == "L" else "RightShoulder"
    s.add(cyl(Vector((sx * (SHOULDER.x - 0.046), 0, SHOULDER.z)), 0.044, 0.022, "X", 16), "Frame", bone)
    s.add(cyl(Vector((sx * (SHOULDER.x - 0.033), 0, SHOULDER.z)), 0.028, 0.012, "X", 12), "Joint", bone)
    sockets.append(s.build())
    s = Part("Socket_UpperLeg_" + side)
    s.add(cyl(Vector((sx * 0.138, 0, HIP.z)), 0.038, 0.02, "X", 16), "Frame", "Hips")
    s.add(cyl(Vector((sx * 0.15, 0, HIP.z)), 0.024, 0.012, "X", 12), "Joint", "Hips")
    sockets.append(s.build())

# ---------------------------------------------------------------- скелет
arm_data = bpy.data.armatures.new("StationRobotV2_Rig")
rig = bpy.data.objects.new("Armature", arm_data)
bpy.context.scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
EB = arm_data.edit_bones


def bone(name, head, tail, parent=None, connect=False):
    b = EB.new(name)
    b.head, b.tail = Vector(head), Vector(tail)
    if parent:
        b.parent = EB[parent]
        b.use_connect = connect
    return b


bone("Hips", (0, 0, 1.04), (0, 0, 1.13))
bone("Spine", (0, 0, 1.13), (0, 0, 1.27), "Hips", True)
bone("Chest", (0, 0, 1.27), (0, 0, 1.52), "Spine", True)
bone("Neck", (0, 0, 1.52), (0, 0, 1.63), "Chest", True)
bone("Head", (0, 0, 1.63), (0, 0, 1.80), "Neck", True)


def hang(p):  # точка из висячей системы руки -> мир (T-поза)
    return ARM_L @ Vector(p)


for S, sx in (("Left", 1), ("Right", -1)):
    m = lambda v: Vector((v[0] * sx, v[1], v[2]))
    bone(S + "Shoulder", m((0.04, 0, 1.47)), m(SHOULDER), "Chest")
    bone(S + "Arm", m(SHOULDER), m(hang((0, 0, ELB))), S + "Shoulder", True)
    bone(S + "ForeArm", m(hang((0, 0, ELB))), m(hang((0, 0, WRI))), S + "Arm", True)
    bone(S + "Hand", m(hang((0, 0, WRI))), m(hang((0, 0, WRI - 0.09))), S + "ForeArm", True)
    for fname, (base, w) in FINGERS.items():
        p, par = base.copy(), S + "Hand"
        for i, L in enumerate(FINGER_SEG):
            q = p + Vector((0, 0, -L))
            n = "%sHand%s%d" % (S, fname, i + 1)
            bone(n, m(hang(p)), m(hang(q)), par, i > 0)
            p, par = q, n
    p, par = THUMB_BASE.copy(), S + "Hand"
    for i, L in enumerate(THUMB_SEG):
        q = p + THUMB_DIR * L
        n = "%sHandThumb%d" % (S, i + 1)
        bone(n, m(hang(p)), m(hang(q)), par, i > 0)
        p, par = q, n
    bone(S + "UpLeg", m(HIP), m((HIP.x, -0.004, KNEE_Z)), "Hips")
    bone(S + "Leg", m((HIP.x, -0.004, KNEE_Z)), m((HIP.x, 0, ANKLE_Z)), S + "UpLeg", True)
    bone(S + "Foot", m((HIP.x, 0, ANKLE_Z)), m((HIP.x, -0.115, 0.03)), S + "Leg", True)
    bone(S + "ToeBase", m((HIP.x, -0.115, 0.03)), m((HIP.x, -0.195, 0.03)), S + "Foot", True)
bpy.ops.object.mode_set(mode="OBJECT")

for ob in [torso_ob, head_ob] + limb_objs + sockets:
    ob.parent = rig
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = rig

# ---------------------------------------------------------------- точки крепления модификаций
def mount(name, bone_name, world_pos):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "ARROWS"
    e.empty_display_size = 0.06
    bpy.context.scene.collection.objects.link(e)
    e.parent = rig
    e.parent_type = "BONE"
    e.parent_bone = bone_name
    bpy.context.view_layer.update()
    e.matrix_world = Matrix.Translation(world_pos)
    return e


for S, sx in (("Left", 1), ("Right", -1)):
    side = "L" if S == "Left" else "R"
    hp = hang((-0.002, 0, WRI - 0.05))
    mount("Mount_Hand_" + side, S + "Hand", Vector((hp.x * sx, hp.y, hp.z)))
    mount("Mount_Foot_" + side, S + "Foot", Vector((HIP.x * sx, -0.06, 0.06)))

# ---------------------------------------------------------------- статистика
tris = {}
for ob in [torso_ob, head_ob] + limb_objs + sockets:
    tris[ob.name] = sum(len(p.vertices) - 2 for p in ob.data.polygons)
print("TRIS", tris, "TOTAL", sum(tris.values()))
zs = [(ob.matrix_world @ v.co).z for ob in [torso_ob, head_ob] + limb_objs for v in ob.data.vertices]
print("HEIGHT", min(zs), max(zs))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "StationRobotV2.blend"))

# ---------------------------------------------------------------- рендеры
if DO_RENDER:
    exec(open(os.path.join(HERE, "render_views.py"), encoding="utf-8").read())
