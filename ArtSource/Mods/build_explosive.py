# Модификация «Взрывная»: конечность целиком из сегментированных железных пластин
# (как металлическая рука Зимнего солдата). Заменяет ВСЮ конечность, поэтому разбита на части по костям.
# Запуск: blender -b --factory-startup --python build_explosive.py
#
# Геометрия строится в мировых координатах робота StationRobotV2 (T-поза, Blender: Z вверх,
# робот смотрит в -Y, его левая сторона = +X) поверх ЛЕВЫХ конечностей, затем каждая часть
# переводится в локальное пространство своей кости В UNITY:
#   Explosive_Arm: Upper -> LeftArm (плечо), Lower -> LeftForeArm (локоть), End -> LeftHand (запястье)
#   Explosive_Leg: Upper -> LeftUpLeg (бедро), Lower -> LeftLeg (колено), End -> LeftFoot (лодыжка)
# Части делаются дочерними к кости с localPosition = 0, localRotation = identity, localScale = 1.
# Правая сторона (RightArm/RightForeArm/... ) — та же модель с localScale = (-1, 1, 1): у правых костей
# ось X направлена зеркально, поэтому отражение по X даёт точную зеркальную копию.
#
# Оси костей взяты из импортированного StationRobotV2.fbx (Unity, пространство модели: X влево
# робота = -X Blender, Y вверх, Z вперёд робота). Перевод: Unity (a, b, c) -> Blender (-a, -c, b).
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "Mods")
RENDER_DIR = os.path.join(HERE, "renders")
ROBOT_BLEND = os.path.join(PROJECT, "ArtSource", "StationRobotV2", "StationRobotV2.blend")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(RENDER_DIR, exist_ok=True)

# ---------------------------------------------------------------- кости (Unity)
def u2b(v):
    return Vector((-v[0], -v[2], v[1]))


ARM_AXES = ((0, 0, -1), (-1, 0, 0))                      # LeftArm / LeftForeArm / LeftHand: X, Y
BONES = {
    # имя части: (кость, сустав в мире Blender, ось X кости (Unity), ось Y кости (Unity))
    "Arm.Upper": ("LeftArm", (0.232, 0.0, 1.478)) + ARM_AXES,
    "Arm.Lower": ("LeftForeArm", (0.532, 0.0, 1.478)) + ARM_AXES,
    "Arm.End": ("LeftHand", (0.802, 0.0, 1.478)) + ARM_AXES,
    "Leg.Upper": ("LeftUpLeg", (0.10, 0.0, 1.02), (1, 0, 0), (0, -1, 0.0087)),
    "Leg.Lower": ("LeftLeg", (0.10, -0.004, 0.56), (1, 0, 0), (0, -1, -0.0091)),
    "Leg.End": ("LeftFoot", (0.10, 0.0, 0.12), (1, 0, 0), (0, -0.616, 0.788)),
}


# Ось Z кости в Unity (из fbx): руки (0,1,0); UpLeg (0,-0.009,-1); Leg (0,0.009,-1); Foot (0,-0.788,-0.616)
UNITY_Z = {"Arm": (0, 1, 0), "Leg.Upper": (0, -0.0087, -1), "Leg.Lower": (0, 0.0091, -1), "Leg.End": (0, -0.788, -0.616)}


def export_matrix(key):
    """Мир Blender -> координаты вершин, которые после экспорта FBX станут локальными координатами кости в Unity."""
    _, j, xu, yu = BONES[key]
    zu = UNITY_Z["Arm" if key.startswith("Arm") else key]
    xb, yb, zb = u2b(xu).normalized(), u2b(yu).normalized(), u2b(zu).normalized()
    # строки — оси кости в мире Blender (рамка левая из-за смены хиральности, поэтому без кватернионов)
    xb = (xb - yb * xb.dot(yb)).normalized()
    zb = (zb - yb * zb.dot(yb) - xb * zb.dot(xb)).normalized()
    A = Matrix((xb, yb, zb))
    C = Matrix(((-1, 0, 0), (0, 0, -1), (0, 1, 0)))
    return (C @ A).to_4x4() @ Matrix.Translation(-Vector(j))


# ---------------------------------------------------------------- сцена / материалы
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, metal, rough):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    return m


MAT_ORDER = ["EX_Metal", "EX_Dark", "EX_Vents"]


def materials():
    return [mat("EX_Metal", (0.66, 0.67, 0.69), 1.0, 0.32),   # светлое чистое железо (код тонирует нагревом)
            mat("EX_Dark", (0.05, 0.05, 0.056), 0.85, 0.45),   # шарниры, подошва, сердечник кисти
            mat("EX_Vents", (0.02, 0.018, 0.017), 0.2, 0.8)]   # щели между пластинами (код зажигает жар)


# ---------------------------------------------------------------- накопитель геометрии части
class Acc:
    def __init__(self):
        self.bm = bmesh.new()

    def add(self, piece, m):
        mi = MAT_ORDER.index(m)
        bmesh.ops.recalc_face_normals(piece, faces=piece.faces)
        for f in piece.faces:
            f.material_index = mi
        me = bpy.data.meshes.new("_tmp")
        piece.to_mesh(me)
        piece.free()
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)

    def build(self, name, key, mats):
        bm = self.bm
        bmesh.ops.transform(bm, matrix=export_matrix(key), verts=bm.verts)
        for f in bm.faces:
            f.smooth = True
        for e in bm.edges:
            e.smooth = e.is_manifold and e.calc_face_angle(0) < math.radians(32)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        used = sorted({p.material_index for p in me.polygons})
        remap = {o: n for n, o in enumerate(used)}
        for o in used:
            me.materials.append(mats[o])
        mi = [0] * len(me.polygons)
        me.polygons.foreach_get("material_index", mi)
        me.polygons.foreach_set("material_index", [remap[i] for i in mi])
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob["bone"] = BONES[key][0]
        tris = sum(len(p.vertices) - 2 for p in me.polygons)
        print("TRIS", key, name, BONES[key][0], tris)
        return ob, tris


# ---------------------------------------------------------------- примитивы
class Frame:
    """Ось конечности: p0 + ax*t; сечение: a — вдоль wd (угол 0), b — вдоль dd (угол 90°)."""
    def __init__(self, p0, ax, wd, dd):
        self.p0, self.ax, self.wd, self.dd = Vector(p0), Vector(ax).normalized(), Vector(wd).normalized(), Vector(dd).normalized()

    def P(self, t, a, b):
        return self.p0 + self.ax * t + self.wd * a + self.dd * b


def sec(th, hw, hd, n):
    c, s = math.cos(th), math.sin(th)
    return (hw * math.copysign(abs(c) ** (2 / n), c), hd * math.copysign(abs(s) ** (2 / n), s))


def plate(acc, F, t0, t1, s0, s1, a0, a1, m="EX_Metal", thick=0.006, flare=0.004, ch=0.003,
          bulge=0.002, n=3.2, gap=0.0045, steps=4.0):
    """Изогнутая пластина-сегмент: от t0 до t1, сечения s=(hw, hd, oa, ob), угловой сектор a0..a1 (градусы).
    Дальний край (t1) расширен на flare и скошен — пластины ложатся «чешуёй»."""
    a0, a1 = math.radians(a0), math.radians(a1)
    r = (s0[0] + s0[1] + s1[0] + s1[1]) / 4
    da = gap / r / 2
    a0, a1 = a0 + da, a1 - da
    k = max(2, math.ceil((a1 - a0) * steps))
    angs = [a0 + (a1 - a0) * i / k for i in range(k + 1)]
    sm = tuple((x + y) / 2 for x, y in zip(s0, s1))
    rows_o = [(t0, s0, 0.0), ((t0 + t1) / 2, sm, bulge), (t1 - ch, s1, flare), (t1, s1, flare - ch)]
    rows_i = [(t0, s0, -thick), (t1, s1, flare - ch - thick + 0.001)]
    bm = bmesh.new()

    def ring(t, s, d):
        hw, hd, oa, ob = s
        out = []
        for th in angs:
            a, b = sec(th, hw + d, hd + d, n)
            out.append(bm.verts.new(F.P(t, a + oa, b + ob)))
        return out

    O = [ring(*rw) for rw in rows_o]
    I = [ring(*rw) for rw in rows_i]
    for ra, rb in zip(O[:-1], O[1:]):
        for j in range(k):
            bm.faces.new((ra[j], ra[j + 1], rb[j + 1], rb[j]))
    for j in range(k):
        bm.faces.new((I[0][j + 1], I[0][j], I[1][j], I[1][j + 1]))
        bm.faces.new((O[0][j], I[0][j], I[0][j + 1], O[0][j + 1]))          # торец t0
        bm.faces.new((O[-1][j + 1], I[1][j + 1], I[1][j], O[-1][j]))        # торец t1
    for j in (0, k):
        col = [row[j] for row in O] + [I[1][j], I[0][j]]
        bm.faces.new(col if j == 0 else list(reversed(col)))
    acc.add(bm, m)


def band(acc, F, t0, t1, s0, s1, seams, **kw):
    """Кольцо пластин; seams — углы швов (градусы)."""
    seams = sorted(seams)
    for i, a in enumerate(seams):
        b = seams[(i + 1) % len(seams)]
        if b <= a:
            b += 360
        plate(acc, F, t0, t1, s0, s1, a, b, **kw)


def core(acc, F, rows, m="EX_Vents", n=3.2, segs=16):
    """Сплошной сердечник под пластинами (виден в щелях). rows: [(t, hw, hd, oa, ob)]."""
    bm = bmesh.new()
    rings = []
    for t, hw, hd, oa, ob in rows:
        rr = []
        for i in range(segs):
            a, b = sec(2 * math.pi * i / segs, hw, hd, n)
            rr.append(bm.verts.new(F.P(t, a + oa, b + ob)))
        rings.append(rr)
    for ra, rb in zip(rings[:-1], rings[1:]):
        for i in range(segs):
            bm.faces.new((ra[i], ra[(i + 1) % segs], rb[(i + 1) % segs], rb[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    acc.add(bm, m)


def sphere(acc, c, r, m="EX_Dark", u=14, v=8):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r, matrix=Matrix.Translation(c))
    acc.add(bm, m)


def frame_mat(c, x, y, z):
    M = Matrix((x, y, z)).transposed().to_4x4()
    M.translation = c
    return M


def cyl(acc, c, axis, r, length, m="EX_Dark", segs=10):
    axis = Vector(axis).normalized()
    rot = Vector((0, 0, 1)).rotation_difference(axis).to_matrix().to_4x4()
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r,
                          depth=length, matrix=Matrix.Translation(c) @ rot)
    acc.add(bm, m)


def block(acc, p, q, side, sx, sz, m="EX_Metal", bev=0.002):
    """Брусок от p до q; side — направление ширины sx, sz — толщина (по side x dir)."""
    p, q = Vector(p), Vector(q)
    d = (q - p)
    L = d.length
    y = d.normalized()
    x = (Vector(side) - y * Vector(side).dot(y)).normalized()
    z = x.cross(y)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, L, sz), verts=bm.verts)
    if bev:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bev, segments=1, affect="EDGES", clamp_overlap=True)
    bmesh.ops.transform(bm, matrix=frame_mat((p + q) / 2, x, y, z), verts=bm.verts)
    acc.add(bm, m)


def bands_along(acc, F, specs, thick=0.006, n=3.2, core_m="EX_Vents", core_inset=0.0015, **kw):
    """specs: [(t0, t1, hw0, hd0, hw1, hd1)] с чередованием швов «кирпичом»; + сердечник."""
    rows = []
    oa, ob = kw.pop("oa", 0.0), kw.pop("ob", 0.0)
    for i, (t0, t1, hw0, hd0, hw1, hd1) in enumerate(specs):
        seams = (45, 135, 225, 315) if i % 2 == 0 else (0, 90, 180, 270)
        band(acc, F, t0, t1, (hw0, hd0, oa, ob), (hw1, hd1, oa, ob), seams, thick=thick, n=n, **kw)
        ci = thick + core_inset
        rows += [(t0 - 0.002, hw0 - ci, hd0 - ci, oa, ob), (t1 + 0.002, hw1 - ci, hd1 - ci, oa, ob)]
    core(acc, F, rows, core_m, n=n)


# ================================================================ РУКА
def build_arm(mats):
    S = Vector((0.232, 0, 1.478))
    F = Frame(S, (1, 0, 0), (0, 0, 1), (0, 1, 0))       # угол 0 — вверх, 90 — назад, 270 — вперёд
    out = []

    # --- Upper (LeftArm): шаровой плечевой шарнир, наплечник из трёх чешуй, четыре кольца, локтевой шар
    up = Acc()
    sphere(up, S, 0.05)
    for t0, t1, s0, s1 in ((-0.075, -0.032, (0.050, 0.054), (0.074, 0.075)),
                           (-0.040, 0.030, (0.077, 0.077), (0.083, 0.081)),
                           (0.024, 0.092, (0.083, 0.081), (0.068, 0.069))):
        # три пластины на сектор -125..125 (верх и бока), снизу наплечник открыт как у робота
        for a, b in ((-125, -42), (-42, 42), (42, 125)):
            plate(up, F, t0, t1, (s0[0], s0[1], 0.012, 0), (s1[0], s1[1], 0.012, 0), a, b, thick=0.0065)
    bands_along(up, F, [(0.090, 0.140, 0.050, 0.052, 0.050, 0.052),
                        (0.144, 0.194, 0.050, 0.052, 0.048, 0.050),
                        (0.198, 0.246, 0.048, 0.050, 0.045, 0.047),
                        (0.250, 0.282, 0.045, 0.047, 0.042, 0.044)])
    core(up, F, [(0.01, 0.040, 0.042, 0, 0), (0.095, 0.040, 0.042, 0, 0)], "EX_Dark")   # шейка под наплечником
    sphere(up, S + Vector((0.30, 0, 0)), 0.047)                                         # локоть
    out.append(up.build("Upper", "Arm.Upper", mats))

    # --- Lower (LeftForeArm): налокотник сзади-сверху, четыре кольца предплечья, шар запястья
    lo = Acc()
    for t0, t1, s0, s1 in ((0.300, 0.330, (0.046, 0.050), (0.052, 0.055)),):
        plate(lo, F, t0, t1, (s0[0], s0[1], 0, 0), (s1[0], s1[1], 0, 0), -10, 190, thick=0.005)   # налокотник (тыл)
    bands_along(lo, F, [(0.334, 0.386, 0.051, 0.052, 0.060, 0.060),
                        (0.390, 0.444, 0.060, 0.060, 0.058, 0.058),
                        (0.448, 0.502, 0.057, 0.057, 0.051, 0.052),
                        (0.506, 0.552, 0.049, 0.050, 0.042, 0.043)])
    sphere(lo, S + Vector((0.57, 0, 0)), 0.030, u=12, v=8)
    out.append(lo.build("Lower", "Arm.Lower", mats))

    # --- End (LeftHand): металлическая кисть. Ладонь вниз (-Z), тыльная сторона вверх, большой палец вперёд (-Y)
    W = Vector((0.802, 0, 1.478))
    H = Frame(W, (1, 0, 0), (0, 0, 1), (0, 1, 0))
    en = Acc()
    core(en, H, [(0.010, 0.016, 0.040, 0, 0), (0.094, 0.016, 0.042, 0, 0)], "EX_Dark", n=6)
    for t0, t1, s0, s1 in ((0.010, 0.042, (0.022, 0.044), (0.023, 0.046)),
                           (0.040, 0.070, (0.023, 0.046), (0.023, 0.047)),
                           (0.068, 0.096, (0.023, 0.047), (0.022, 0.047))):
        plate(en, H, t0, t1, (*s0, 0, 0), (*s1, 0, 0), -82, 82, n=6, thick=0.005, flare=0.002, gap=0.004)   # тыл
    plate(en, H, 0.012, 0.094, (0.022, 0.044, 0, 0), (0.022, 0.046, 0, 0), 98, 262, n=6, thick=0.005,
          flare=0.001, gap=0.004)                                                                        # ладонь
    cyl(en, W + Vector((0.098, 0, 0)), (0, 1, 0), 0.0125, 0.092, segs=10)                               # костяшки
    fingers = (((0.899, -0.028, 1.476), 0.0235, (0.033, 0.027, 0.023)),
               ((0.903, 0.000, 1.476), 0.0245, (0.035, 0.028, 0.024)),
               ((0.897, 0.028, 1.476), 0.0230, (0.032, 0.026, 0.022)))
    curl = (8, 22, 38)
    for base, w, segs in fingers:
        p = Vector(base)
        for i, L in enumerate(segs):
            a = math.radians(curl[i])
            d = Vector((math.cos(a), 0, -math.sin(a)))
            q = p + d * L
            block(en, p + d * 0.003, q - d * 0.002, (0, 1, 0), w * (0.93 if i == 2 else 1), w * 1.04)
            if i < 2:
                cyl(en, q, (0, 1, 0), 0.0075, w * 0.86, segs=8)
            p = q
    # большой палец
    p = Vector((0.832, -0.036, 1.466))
    sphere(en, p, 0.0135, u=10, v=6)                                     # шарнир большого пальца
    d0 = Vector((0.78, -0.55, -0.30)).normalized()
    for i, L in enumerate((0.030, 0.024, 0.020)):
        d = (d0 + Vector((0.12 * i, 0.10 * i, -0.10 * i))).normalized()
        q = p + d * L
        block(en, p + d * 0.003, q - d * 0.002, (0, 0, 1), 0.022, 0.021)
        if i < 2:
            cyl(en, q, (0, 0, 1), 0.0075, 0.018, segs=8)
        p = q
    out.append(en.build("End", "Arm.End", mats))
    return out


# ================================================================ НОГА
def build_leg(mats):
    HIP = Vector((0.10, 0, 1.02))
    KNEE = Vector((0.10, -0.004, 0.56))
    ANK = Vector((0.10, 0, 0.12))
    out = []
    # угол 0 — наружу (+X), 90 — назад (+Y), 270 — вперёд
    FU = Frame(HIP, KNEE - HIP, (1, 0, 0), (0, 1, 0))
    up = Acc()
    sphere(up, HIP, 0.056)
    bands_along(up, FU, [(0.050, 0.120, 0.060, 0.062, 0.062, 0.064),
                         (0.124, 0.192, 0.062, 0.064, 0.060, 0.062),
                         (0.196, 0.264, 0.060, 0.062, 0.057, 0.059),
                         (0.268, 0.336, 0.057, 0.059, 0.052, 0.054),
                         (0.340, 0.408, 0.052, 0.054, 0.047, 0.049)])
    # наружная бедренная пластина (как набедренник) — чуть поверх верхних колец
    plate(up, FU, 0.030, 0.150, (0.066, 0.068, 0, 0), (0.068, 0.070, 0, 0), -38, 38, thick=0.006)
    sphere(up, KNEE, 0.053)
    out.append(up.build("Upper", "Leg.Upper", mats))

    FL = Frame(KNEE, ANK - KNEE, (1, 0, 0), (0, 1, 0))
    lo = Acc()
    # наколенник — две чешуи спереди (на голени, едет вместе с ней, как у робота)
    # колпак облегает коленный шар спереди: сужается кверху, без открытого «совка»
    plate(lo, FL, -0.040, 0.004, (0.034, 0.046, 0, -0.012), (0.052, 0.062, 0, -0.010), 212, 328, thick=0.010,
          flare=0.003)
    plate(lo, FL, -0.002, 0.062, (0.054, 0.064, 0, -0.010), (0.058, 0.066, 0, -0.008), 205, 335, thick=0.008)
    bands_along(lo, FL, [(0.066, 0.132, 0.058, 0.060, 0.064, 0.066),
                         (0.136, 0.202, 0.064, 0.066, 0.062, 0.064),
                         (0.206, 0.272, 0.062, 0.064, 0.057, 0.059),
                         (0.276, 0.342, 0.056, 0.058, 0.048, 0.050),
                         (0.346, 0.404, 0.046, 0.048, 0.040, 0.042)], ob=-0.004)
    sphere(lo, ANK, 0.043)
    out.append(lo.build("Lower", "Leg.Lower", mats))

    # --- End (LeftFoot): подошва (тёмная), чешуйчатый верх стопы, носок; носок жёстко на кости стопы
    FF = Frame((ANK.x, 0, 0), (0, -1, 0), (1, 0, 0), (0, 0, 1))   # t вдоль -Y (вперёд), угол 90 — вверх
    en = Acc()
    block(en, (ANK.x, 0.088, 0.013), (ANK.x, -0.208, 0.013), (1, 0, 0), 0.100, 0.026, "EX_Dark", bev=0.004)
    core(en, FF, [(-0.075, 0.040, 0.038, 0, 0.052), (0.0, 0.044, 0.054, 0, 0.066),
                  (0.10, 0.044, 0.036, 0, 0.048), (0.19, 0.036, 0.016, 0, 0.032)], "EX_Dark", n=4)   # не ниже подошвы
    seg = (-25, 205)
    for t0, t1, s0, s1 in ((-0.086, -0.036, (0.046, 0.040, 0, 0.060), (0.050, 0.052, 0, 0.066)),   # пятка
                           (-0.042, 0.036, (0.052, 0.058, 0, 0.068), (0.054, 0.058, 0, 0.070)),    # подъём
                           (0.030, 0.100, (0.054, 0.056, 0, 0.066), (0.052, 0.040, 0, 0.056)),     # плюсна
                           (0.094, 0.150, (0.052, 0.038, 0, 0.054), (0.050, 0.030, 0, 0.044)),     # носок 1
                           (0.144, 0.198, (0.050, 0.029, 0, 0.044), (0.042, 0.018, 0, 0.034))):    # носок 2
        for a, b in ((seg[0], 62), (62, 118), (118, seg[1])):
            plate(en, FF, t0, t1, s0, s1, a, b, thick=0.006, flare=0.003)
    # задник пятки
    plate(en, FF, -0.092, -0.060, (0.044, 0.050, 0, 0.060), (0.046, 0.052, 0, 0.062), 0, 180, thick=0.006,
          flare=0.0, ch=0.002)
    out.append(en.build("End", "Leg.End", mats))
    return out


# ---------------------------------------------------------------- экспорт
def export(objs, filename):
    for ob in bpy.data.objects:
        ob.select_set(ob in objs)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=os.path.join(OUT_DIR, filename),
        use_selection=True, object_types={"MESH"},
        apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z", axis_up="Y", bake_space_transform=True,
        mesh_smooth_type="FACE", path_mode="AUTO")


stats = {}
for limb, fn in (("Arm", build_arm), ("Leg", build_leg)):
    reset()
    M = materials()
    objs = [o for o, _ in fn(M)]
    for (o, t) in [(o, sum(len(p.vertices) - 2 for p in o.data.polygons)) for o in objs]:
        stats["%s.%s" % (limb, o.name)] = t
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Explosive_%s.blend" % limb))
    export(objs, "Explosive_%s.fbx" % limb)
print("STATS", stats)


# ================================================================ превью
def setup_scene(res=(900, 700)):
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            pass
    sc.render.resolution_x, sc.render.resolution_y = res
    try:
        sc.view_settings.view_transform = "Standard"
    except TypeError:
        pass
    w = bpy.data.worlds.new("W")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.2, 0.21, 0.23, 1)
    sc.world = w
    for name, energy, rot in (("Key", 4.0, (50, 0, -35)), ("Fill", 1.5, (60, 0, 140)), ("Rim", 2.5, (70, 0, 80))):
        ld = bpy.data.lights.new(name, "SUN")
        ld.energy = energy
        lo = bpy.data.objects.new(name, ld)
        lo.rotation_euler = [math.radians(v) for v in rot]
        sc.collection.objects.link(lo)
    cd = bpy.data.cameras.new("C")
    cd.lens = 60
    cam = bpy.data.objects.new("C", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam


def shoot(sc, cam, target, az, el, dist, path):
    ar, er = math.radians(az), math.radians(el)
    cam.location = target + Vector((math.sin(ar) * math.cos(er), -math.cos(ar) * math.cos(er), math.sin(er))) * dist
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def append_parts(limb):
    blend = os.path.join(HERE, "Explosive_%s.blend" % limb)
    with bpy.data.libraries.load(blend) as (src, dst):
        dst.objects = list(src.objects)
    res = {}
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
        res[o.name] = o
    return res


def load_robot():
    with bpy.data.libraries.load(ROBOT_BLEND) as (src, dst):
        dst.objects = list(src.objects)
    rig = None
    for o in dst.objects:
        if o is None:
            continue
        bpy.context.scene.collection.objects.link(o)
        if o.type == "ARMATURE":
            rig = o
    return rig


def attach(rig, part, key):
    """Сделать часть дочерней к кости, поставив её как в Unity (origin в суставе, оси кости)."""
    bone = BONES[key][0]
    part.parent = rig
    part.parent_type = "BONE"
    part.parent_bone = bone
    bpy.context.view_layer.update()
    part.matrix_world = export_matrix(key).inverted()


def pose(rig, rots):
    """rots: {кость: (ось в мире покоя, градусы)}."""
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
    for name, (axis, deg) in rots.items():
        pb = rig.pose.bones[name]
        R = pb.bone.matrix_local.to_3x3()
        q_world = Matrix.Rotation(math.radians(deg), 3, Vector(axis))
        pb.rotation_quaternion = (R.inverted() @ q_world @ R).to_quaternion()
    bpy.context.view_layer.update()


# 1) части отдельно
reset()
arm = append_parts("Arm")
leg = append_parts("Leg")
for nm, o in arm.items():
    o.matrix_world = Matrix.Translation((-0.85, 0, -0.5)) @ export_matrix("Arm." + nm.split(".")[0]).inverted()
for nm, o in leg.items():
    o.matrix_world = Matrix.Translation((0.25, 0, 0)) @ export_matrix("Leg." + nm.split(".")[0]).inverted()
sc, cam = setup_scene((1000, 700))
shoot(sc, cam, Vector((-0.15, 0, 0.6)), -30, 18, 3.1, os.path.join(RENDER_DIR, "explosive_a.png"))
shoot(sc, cam, Vector((-0.15, 0, 0.6)), 150, 22, 3.1, os.path.join(RENDER_DIR, "explosive_b.png"))
# нагрев (только превью: так будет выглядеть стадия «красная» — код тонирует EX_Metal и зажигает EX_Vents)
for m in bpy.data.materials:
    b = m.node_tree.nodes["Principled BSDF"]
    if m.name.startswith("EX_Metal"):
        b.inputs["Base Color"].default_value = (0.75, 0.16, 0.06, 1)
    elif m.name.startswith("EX_Vents"):
        b.inputs["Emission Color"].default_value = (1.0, 0.35, 0.05, 1)
        b.inputs["Emission Strength"].default_value = 6.0
shoot(sc, cam, Vector((-0.15, 0, 0.6)), -30, 18, 3.1, os.path.join(RENDER_DIR, "explosive_heat.png"))

# 2) примерка на роботе: левая рука и левая нога, родные меши спрятаны
for tag, rots in (("rest", {}),
                  ("bend", {"LeftArm": ((0, 1, 0), 55), "LeftForeArm": ((0, 0, 1), -105),
                            "LeftHand": ((0, 1, 0), 25),
                            "LeftUpLeg": ((1, 0, 0), -65), "LeftLeg": ((1, 0, 0), 105),
                            "LeftFoot": ((1, 0, 0), -25)})):
    reset()
    rig = load_robot()
    for n in ("Part_UpperArm_L", "Part_LowerArm_L", "Part_UpperLeg_L", "Part_LowerLeg_L"):
        bpy.data.objects[n].hide_render = True
    for limb, parts in (("Arm", append_parts("Arm")), ("Leg", append_parts("Leg"))):
        for nm, o in parts.items():
            attach(rig, o, "%s.%s" % (limb, nm.split(".")[0]))
    pose(rig, rots)
    sc, cam = setup_scene((900, 800))
    shoot(sc, cam, Vector((0.15, 0, 0.92)), -40, 12, 3.9, os.path.join(RENDER_DIR, "explosive_fit_%s.png" % tag))
    if tag == "rest":
        shoot(sc, cam, Vector((0.86, -0.01, 1.47)), -35, 35, 0.55, os.path.join(RENDER_DIR, "explosive_fit_hand.png"))
        shoot(sc, cam, Vector((0.10, -0.03, 0.12)), -50, 20, 0.8, os.path.join(RENDER_DIR, "explosive_fit_foot.png"))
    if tag == "bend":
        elbow = rig.matrix_world @ rig.pose.bones["LeftForeArm"].head
        knee = rig.matrix_world @ rig.pose.bones["LeftLeg"].head
        shoot(sc, cam, elbow, -60, 25, 0.85, os.path.join(RENDER_DIR, "explosive_fit_elbow.png"))
        shoot(sc, cam, elbow, 120, 10, 0.85, os.path.join(RENDER_DIR, "explosive_fit_elbow2.png"))
        shoot(sc, cam, knee, 75, 5, 1.0, os.path.join(RENDER_DIR, "explosive_fit_knee.png"))
        shoot(sc, cam, knee, -110, 5, 1.0, os.path.join(RENDER_DIR, "explosive_fit_knee2.png"))
print("DONE")
