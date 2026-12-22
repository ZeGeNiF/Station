# Модификация «Пила»: циркулярная пила вместо кисти (рука) и ряд лезвий по голени и стопе (нога).
# Запуск: blender -b --factory-startup --python build_saw.py
# Оси (Blender, Z вверх) — те же, что у молота (build_hammer.py):
#   рука — начало координат в запястье, пила продолжается вдоль +Z (по оси предплечья);
#          X — в сторону большого пальца, Y — нормаль ладони.
#          Диск — отдельный объект SawBlade (дочерний к Saw_Arm), его origin в оси вращения,
#          плоскость диска = плоскость ладони, ось вращения = локальная Y в Blender
#          (= локальная Z в Unity после импорта FBX).
#   нога — начало координат в лодыжке, пол на -0.12, носок вперёд (-Y).
#          Накладка: лезвия по передней стороне голени от колена до носка, стопа робота остаётся видна.
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "Mods")
RENDER_DIR = os.path.join(HERE, "renders")
ROBOT_BLEND = os.path.join(PROJECT, "ArtSource", "StationRobotV2", "StationRobotV2.blend")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(RENDER_DIR, exist_ok=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, metal, rough, emit=None, strength=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        key = "Emission Color" if "Emission Color" in b.inputs else "Emission"
        b.inputs[key].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


def materials():
    # Металл светлее молота: пила хрупкая и острая.
    return {
        "frame": mat("SW_Frame", (0.22, 0.23, 0.245), 0.9, 0.38),     # стержень, обоймы
        "steel": mat("SW_Steel", (0.5, 0.52, 0.55), 0.95, 0.3),       # корпусные детали
        "blade": mat("SW_Blade", (0.78, 0.8, 0.83), 1.0, 0.16),       # режущая сталь
        "dark": mat("SW_Dark", (0.06, 0.062, 0.068), 0.8, 0.45),      # ступица, прорези
        "glow": mat("SW_Glow", (0.35, 0.8, 1.0), 0.0, 0.4, (0.35, 0.8, 1.0), 3.0),  # холодный индикатор
    }


parts = []


def keep(o, m):
    o.data.materials.clear()
    o.data.materials.append(m)
    parts.append(o)
    return o


def box(size, loc, m, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0:
        mod = o.modifiers.new("B", "BEVEL")
        mod.width = bevel
        mod.segments = 1
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return keep(o, m)


def cyl(r, depth, loc, m, rot=(0, 0, 0), verts=12):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    return keep(bpy.context.active_object, m)


def from_bm(bm, m, name="part"):
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return keep(o, m)


def join(name):
    for o in bpy.data.objects:
        o.select_set(o in parts)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = name
    o.data.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)   # origin в (0,0,0)
    for p in o.data.polygons:
        p.use_smooth = False
    print("TRIS", name, sum(len(p.vertices) - 2 for p in o.data.polygons))
    parts.clear()
    return o


def export(objs, filename):
    for ob in bpy.data.objects:
        ob.select_set(ob in objs)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=os.path.join(OUT_DIR, filename),
        use_selection=True, object_types={"MESH"},
        apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z", axis_up="Y", bake_space_transform=True,
        mesh_smooth_type="OFF", path_mode="AUTO")


def saw_disc(r, tooth, n, thick, m):
    """Диск с зубьями в плоскости XZ (ось вращения — Y), центр в начале координат."""
    bm = bmesh.new()
    pts = []
    step = 2 * math.pi / n
    for i in range(n):
        a = i * step
        pts.append((math.cos(a) * r, math.sin(a) * r))
        b = a + step * 0.72                      # вершина зуба смещена — зубья «загребают»
        pts.append((math.cos(b) * (r + tooth), math.sin(b) * (r + tooth)))
    sides = []
    for y in (thick / 2, -thick / 2):
        c = bm.verts.new((0, y, 0))
        ring = [bm.verts.new((x, y, z)) for x, z in pts]
        for k in range(len(ring)):
            bm.faces.new((c, ring[k], ring[(k + 1) % len(ring)]))
        sides.append(ring)
    a, b = sides
    for k in range(len(a)):
        bm.faces.new((a[k], b[k], b[(k + 1) % len(a)], a[(k + 1) % len(a)]))
    return from_bm(bm, m, "disc")


# ---------------- рука ----------------
reset()
M = materials()
CENTER_Z = 0.175     # центр диска (ось вращения) от запястья
DISC_R = 0.088       # радиус по впадинам зубьев
TOOTH = 0.011

# диск: всё, что крутится, — в отдельном объекте SawBlade
saw_disc(DISC_R, TOOTH, 30, 0.004, M["blade"])
cyl(DISC_R - 0.014, 0.0046, (0, 0, 0), M["steel"], rot=(math.radians(90), 0, 0), verts=30)   # притупленный центр
cyl(0.026, 0.012, (0, 0, 0), M["dark"], rot=(math.radians(90), 0, 0), verts=12)              # ступица
for k in range(3):                                       # прорези — по ним видно вращение
    a = math.radians(90 + k * 120)
    box((0.032, 0.0056, 0.007), (math.cos(a) * 0.052, 0, math.sin(a) * 0.052), M["dark"],
        rot=(0, -a, 0))
blade = join("SawBlade")
blade.location = (0, 0, CENTER_Z)

# неподвижная часть
cyl(0.046, 0.045, (0, 0, 0.018), M["frame"], verts=10)            # переходник от запястья
cyl(0.054, 0.016, (0, 0, 0.045), M["steel"], verts=10)
ROD_Y = 0.022                                                   # стержень сбоку от диска
cyl(0.011, CENTER_Z - 0.03, (0, ROD_Y, (CENTER_Z + 0.03) / 2), M["frame"], verts=8)
box((0.012, 0.012, 0.05), (0, ROD_Y - 0.004, 0.07), M["steel"], bevel=0.003)  # косынка у основания
cyl(0.016, 0.03, (0, ROD_Y + 0.004, CENTER_Z), M["steel"], rot=(math.radians(90), 0, 0), verts=10)  # ось
cyl(0.01, 0.026, (0, -0.012, CENTER_Z), M["frame"], rot=(math.radians(90), 0, 0), verts=8)          # гайка с той стороны
box((0.004, 0.004, 0.06), (0, ROD_Y + 0.011, 0.11), M["glow"])                                     # индикатор на стержне
# лёгкий кожух над задней четвертью диска (со стороны запястья, на стержне)
bm = bmesh.new()
segs = 8
outer, inner = DISC_R + TOOTH + 0.01, DISC_R + TOOTH + 0.004
rows = []
for i in range(segs + 1):
    a = math.radians(200 + 140 * i / segs)               # дуга снизу диска (к запястью)
    row = []
    for rr in (inner, outer):
        for y in (0.006, 0.016):
            row.append(bm.verts.new((math.cos(a) * rr, y, CENTER_Z + math.sin(a) * rr)))
    rows.append(row)
for a_, b_ in zip(rows[:-1], rows[1:]):
    for i0, i1 in ((0, 1), (1, 3), (3, 2), (2, 0)):
        bm.faces.new((a_[i0], a_[i1], b_[i1], b_[i0]))
bm.faces.new((rows[0][0], rows[0][1], rows[0][3], rows[0][2]))
bm.faces.new((rows[-1][0], rows[-1][2], rows[-1][3], rows[-1][1]))
from_bm(bm, M["steel"], "guard")
body = join("Saw_Arm")
blade.parent = body
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Saw_Arm.blend"))
export([body, blade], "Saw_Arm.fbx")

# ---------------- нога ----------------
reset()
M = materials()
ANKLE = 0.12
# профиль передней поверхности голени и верха стопы робота (Y, Z от лодыжки), от колена к носку;
# снят лучами по StationRobotV2.blend (по оси ноги, X = 0.10)
SURF = [(-0.081, 0.425), (-0.076, 0.390), (-0.080, 0.340), (-0.076, 0.290), (-0.072, 0.240),
        (-0.067, 0.190), (-0.058, 0.150), (-0.050, 0.115), (-0.044, 0.075), (-0.050, 0.035),
        (-0.064, 0.004), (-0.085, -0.020), (-0.105, -0.031), (-0.130, -0.046), (-0.160, -0.055),
        (-0.180, -0.064), (-0.196, -0.072)]
LIFT = 0.004       # зазор над бронёй
RAIL_IN, RAIL_OUT = 0.012, 0.006   # рейка наполовину утоплена в ногу


def catmull(pts, sub=8):
    out = []
    P = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = (Vector(P[j]) for j in (i - 1, i, i + 1, i + 2))
        for s in range(sub):
            t = s / sub
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(Vector(pts[-1]))
    return out


def resample(poly, spacing):
    d = [0.0]
    for a, b in zip(poly[:-1], poly[1:]):
        d.append(d[-1] + (b - a).length)
    total = d[-1]
    n = int(total / spacing)
    res = []
    j = 0
    for k in range(n + 1):
        s = min(k * spacing + (total - n * spacing) / 2, total)
        while j < len(poly) - 2 and d[j + 1] < s:
            j += 1
        t = (s - d[j]) / max(d[j + 1] - d[j], 1e-9)
        p = poly[j].lerp(poly[j + 1], t)
        tan = (poly[j + 1] - poly[j]).normalized()
        res.append((p, tan))
    return res, total


smooth = catmull(SURF)
SPACING = 0.019
samples, length = resample(smooth, SPACING)
print("LEG PATH", round(length, 3), "blades", len(samples))


def P3(p2, n2, off, x=0.0):
    q = p2 + n2 * off
    return Vector((x, q.x, q.y))


# рейка
rail, rail_step = resample(smooth, 0.01)
bm = bmesh.new()
RW = 0.022
rings = []
for p, t in rail:
    n = Vector((t.y, -t.x))
    rings.append([bm.verts.new(P3(p, n, LIFT + o, x)) for (x, o) in
                  ((-RW / 2, -RAIL_IN), (RW / 2, -RAIL_IN), (RW / 2, RAIL_OUT), (-RW / 2, RAIL_OUT))])
for a, b in zip(rings[:-1], rings[1:]):
    for k in range(4):
        bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
bm.faces.new(rings[0])
bm.faces.new(list(reversed(rings[-1])))
from_bm(bm, M["frame"], "rail")

# лезвия вплотную друг к другу
bm = bmesh.new()
H, L = 0.02, SPACING * 0.96
for i, (p, t) in enumerate(samples):
    n = Vector((t.y, -t.x))
    h = H * (0.75 if i in (0, len(samples) - 1) else 1.0)
    base = LIFT + RAIL_OUT - 0.001
    b0, b1 = p - t * (L / 2), p + t * (L / 2)
    tip = p + t * (L * 0.45)                       # остриё наклонено к носку
    w0, w1 = 0.0035, 0.0006                        # у основания толще, к кромке тоньше
    v = [bm.verts.new(P3(b0, n, base, -w0)), bm.verts.new(P3(b1, n, base, -w0)),
         bm.verts.new(P3(tip, n, base + h, -w1)),
         bm.verts.new(P3(b0, n, base, w0)), bm.verts.new(P3(b1, n, base, w0)),
         bm.verts.new(P3(tip, n, base + h, w1))]
    bm.faces.new((v[0], v[1], v[2]))
    bm.faces.new((v[3], v[5], v[4]))
    bm.faces.new((v[0], v[3], v[4], v[1]))
    bm.faces.new((v[1], v[4], v[5], v[2]))
    bm.faces.new((v[2], v[5], v[3], v[0]))
from_bm(bm, M["blade"], "blades")

# крепление к голени: две тонкие обоймы (сечение голени по build_robot.py)
for zc, w, d, yc in ((0.31, 0.121, 0.142, -0.009), (0.15, 0.093, 0.104, -0.0075)):
    t, hgt = 0.006, 0.016
    box((t, d + 2 * t, hgt), (w / 2 + t / 2, yc, zc), M["steel"], bevel=0.002)
    box((t, d + 2 * t, hgt), (-w / 2 - t / 2, yc, zc), M["steel"], bevel=0.002)
    box((w + 2 * t, t, hgt), (0, yc + d / 2 + t / 2, zc), M["steel"], bevel=0.002)
    box((w + 2 * t, 0.012, hgt), (0, yc - d / 2 - 0.003, zc), M["steel"], bevel=0.002)
    for sx in (1, -1):
        box((0.002, 0.03, 0.004), (sx * (w / 2 + t + 0.001), yc - 0.01, zc), M["glow"])
# две опоры рейки над стопой
for idx in (int(len(rail) * 0.72), int(len(rail) * 0.9)):
    p, t = rail[idx]
    n = Vector((t.y, -t.x))
    q = P3(p, n, LIFT - 0.004)
    box((0.012, 0.012, 0.03), (0, q.y, q.z - 0.01), M["frame"], bevel=0.002)
leg = join("Saw_Leg")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Saw_Leg.blend"))
export([leg], "Saw_Leg.fbx")


# ---------------- превью ----------------
def append(blend, *names):
    with bpy.data.libraries.load(blend) as (src, dst):
        dst.objects = [n for n in src.objects if n in names]
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
    return bpy.data.objects[names[0]]


def setup_scene(res=(800, 560)):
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


# обе детали рядом
reset()
a = append(os.path.join(HERE, "Saw_Arm.blend"), "Saw_Arm", "SawBlade")
l =append(os.path.join(HERE, "Saw_Leg.blend"), "Saw_Leg")
a.location = (-0.17, 0, 0.1)
l.location = (0.17, 0, 0.12)
sc, cam = setup_scene()
for tag, az, el in (("a", -35, 20), ("b", 150, 25)):
    shoot(sc, cam, Vector((0, 0, 0.25)), az, el, 1.75, os.path.join(RENDER_DIR, "saw_%s.png" % tag))

# примерка на роботе (T-поза): пила на левой руке и левой ноге
reset()
with bpy.data.libraries.load(ROBOT_BLEND) as (src, dst):
    dst.objects = list(src.objects)
for o in dst.objects:
    if o is not None and o.type == "MESH":
        bpy.context.scene.collection.objects.link(o)
        for md in list(o.modifiers):
            o.modifiers.remove(md)
        o.parent = None
        if o.name == "Part_LowerArm_L":          # кисть игра прячет под пилой — убираем и здесь
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x > 0.812], context="VERTS")
            bm.to_mesh(o.data)
            bm.free()
a = append(os.path.join(HERE, "Saw_Arm.blend"), "Saw_Arm", "SawBlade")
l =append(os.path.join(HERE, "Saw_Leg.blend"), "Saw_Leg")
# рука: +Z модели -> вдоль руки (+X мира), Y модели (нормаль ладони) -> вверх (ладонь вниз в T-позе)
a.matrix_world = Matrix.Translation((0.802, 0, 1.478)) @ Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
l.location = (0.10, 0, 0.12)
sc, cam = setup_scene((900, 700))
shoot(sc, cam, Vector((0.10, -0.05, 0.3)), 90, 8, 1.3, os.path.join(RENDER_DIR, "saw_fit_leg.png"))
shoot(sc, cam, Vector((0.10, -0.05, 0.3)), 35, 15, 1.2, os.path.join(RENDER_DIR, "saw_fit_leg2.png"))
shoot(sc, cam, Vector((0.86, 0, 1.47)), -30, 35, 0.8, os.path.join(RENDER_DIR, "saw_fit_arm.png"))
print("DONE")
