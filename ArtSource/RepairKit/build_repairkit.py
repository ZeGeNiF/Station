# Ремонтный набор: инженерный ящик со сварочной горелкой на крышке.
# Запуск: blender -b --factory-startup --python build_repairkit.py
# Делает RepairKit.blend, экспортирует FBX в Assets/MyAssets/RepairKit и рендерит превью.
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "RepairKit")
RENDER_DIR = os.path.join(HERE, "renders")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(RENDER_DIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = "METRIC"


def mat(name, color, metal=0.0, rough=0.5, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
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


M_PAINT = mat("RK_Paint", (0.78, 0.33, 0.05), 0.2, 0.55)       # оранжевая краска корпуса
M_LID = mat("RK_PaintDark", (0.55, 0.22, 0.04), 0.2, 0.6)      # крышка темнее
M_METAL = mat("RK_Metal", (0.16, 0.17, 0.18), 0.85, 0.4)       # тёмный металл: ручка, защёлки, ножки
M_STEEL = mat("RK_Steel", (0.62, 0.64, 0.66), 0.9, 0.3)        # светлая сталь: эмблема, сопло
M_TANK = mat("RK_Tank", (0.12, 0.28, 0.42), 0.4, 0.45)         # баллончик горелки
M_EMBLEM = mat("RK_Emblem", (0.85, 0.86, 0.88), 0.1, 0.35)    # светлая эмблема
M_GLOW = mat("RK_Glow", (0.2, 0.9, 1.0), 0.0, 0.3, (0.2, 0.9, 1.0), 4.0)  # индикатор

parts = []


def add(obj, material):
    obj.data.materials.clear()
    obj.data.materials.append(material)
    parts.append(obj)
    return obj


def box(name, size, loc, material, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0:
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 1
        mod.limit_method = "ANGLE"
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return add(o, material)


def cyl(name, r, depth, loc, material, rot=(0, 0, 0), verts=10, r2=None):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r2, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    return add(o, material)


W, D, H = 0.44, 0.24, 0.17   # корпус: ширина (X), глубина (Y), высота (Z)
LID = 0.055

# корпус и крышка с щелью между ними
box("Body", (W, D, H), (0, 0, H / 2 + 0.012), M_PAINT, bevel=0.018)
box("Lid", (W + 0.008, D + 0.008, LID), (0, 0, H + 0.012 + 0.004 + LID / 2), M_LID, bevel=0.016)
top = H + 0.012 + 0.004 + LID

# ножки-полозья снизу
for x in (-W / 2 + 0.05, W / 2 - 0.05):
    box("Foot", (0.06, D + 0.01, 0.014), (x, 0, 0.007), M_METAL, bevel=0.004)

# рёбра жёсткости по бокам
for x in (-W / 2 - 0.004, W / 2 + 0.004):
    box("Rib", (0.012, D * 0.7, H * 0.7), (x, 0, H * 0.5 + 0.012), M_METAL, bevel=0.003)

# защёлки спереди (-Y — лицевая сторона)
for x in (-0.15, 0.15):
    box("Latch", (0.05, 0.016, 0.05), (x, -D / 2 - 0.007, H + 0.012), M_METAL, bevel=0.005)

# ручка на крышке: две стойки и перекладина
for x in (-0.09, 0.09):
    box("HandlePost", (0.022, 0.03, 0.045), (x, 0, top + 0.022), M_METAL, bevel=0.004)
box("HandleBar", (0.21, 0.032, 0.022), (0, 0, top + 0.05), M_METAL, bevel=0.007)

# эмблема спереди: пластина и гаечный ключ
box("Plate", (0.15, 0.008, 0.1), (0, -D / 2 - 0.004, H * 0.5 + 0.01), M_METAL, bevel=0.004)


def wrench(loc, angle, scale):
    """Плоский гаечный ключ: ручка и рожок с вырезом."""
    me = bpy.data.meshes.new("Wrench")
    bm = bmesh.new()
    # контур в плоскости XZ, ключ лежит по оси X
    L, w = 0.05, 0.012
    head_r = 0.02
    outline = [(-L, -w / 2), (L - 0.008, -w / 2)]
    # рожок: кольцо с вырезом справа
    steps = 9
    for i in range(steps + 1):
        a = math.radians(-140 + 280 * i / steps)
        outline.append((L + head_r * math.cos(a) * -1 + 0.012, head_r * math.sin(a)))
    outline += [(L - 0.008, w / 2), (-L, w / 2)]
    # хвост ручки скруглён
    verts = [bm.verts.new((x, 0, z)) for x, z in outline]
    face = bm.faces.new(verts)
    bmesh.ops.reverse_faces(bm, faces=[face])
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    shift = [v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=shift, vec=(0, -0.006, 0))
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("Wrench", me)
    sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (0, angle, 0)
    o.scale = (scale, scale, scale)
    return add(o, M_EMBLEM)


wrench((-0.005, -D / 2 - 0.008, H * 0.5 + 0.01), math.radians(-35), 1.05)

# индикатор заряда
box("Glow", (0.03, 0.006, 0.012), (0.115, -D / 2 - 0.005, H * 0.5 + 0.05), M_GLOW)

# сварочная горелка, пристёгнутая к крышке сбоку от ручки
ty = 0.075
cyl("TorchTank", 0.024, 0.16, (-0.02, ty, top + 0.026), M_TANK, rot=(0, math.radians(90), 0), verts=10)
cyl("TorchCap", 0.024, 0.02, (0.07, ty, top + 0.026), M_METAL, rot=(0, math.radians(90), 0), verts=10, r2=0.014)
cyl("TorchNeck", 0.008, 0.07, (0.11, ty, top + 0.026), M_STEEL, rot=(0, math.radians(90), 0), verts=8)
cyl("TorchNozzle", 0.011, 0.03, (0.155, ty, top + 0.026), M_STEEL, rot=(0, math.radians(90), 0), verts=8, r2=0.006)
for x in (-0.07, 0.03):
    box("Strap", (0.014, 0.06, 0.054), (x, ty, top + 0.024), M_METAL, bevel=0.003)

# объединить в один меш, начало координат — в центре дна
for o in bpy.data.objects:
    o.select_set(o in parts)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
kit = bpy.context.active_object
kit.name = "RepairKit"
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

me = kit.data
for p in me.polygons:
    p.use_smooth = False
tris = sum(len(p.vertices) - 2 for p in me.polygons)
print("TRIS", tris)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "RepairKit.blend"))

# экспорт: лицевая сторона (-Y в Blender) станет -Z... поворачиваем так,
# чтобы в Unity эмблема смотрела вдоль +Z (к камере по умолчанию у пикапа не важно)
bpy.ops.export_scene.fbx(
    filepath=os.path.join(OUT_DIR, "RepairKit.fbx"),
    use_selection=True,
    object_types={"MESH"},
    apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_UNITS",
    axis_forward="-Z",
    axis_up="Y",
    bake_space_transform=True,
    mesh_smooth_type="OFF",
    path_mode="AUTO",
)
print("EXPORTED")

# ---------- превью ----------
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
sc.render.resolution_x = sc.render.resolution_y = 700
sc.render.image_settings.file_format = "PNG"
try:
    sc.view_settings.view_transform = "Standard"
except TypeError:
    pass
world = bpy.data.worlds.new("W")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.05, 0.055, 0.06, 1)
sc.world = world

floor_me = bpy.data.meshes.new("Floor")
floor_me.from_pydata([(-3, -3, 0), (3, -3, 0), (3, 3, 0), (-3, 3, 0)], [], [(0, 1, 2, 3)])
floor = bpy.data.objects.new("_Floor", floor_me)
floor_me.materials.append(mat("_FloorMat", (0.08, 0.085, 0.09), 0.2, 0.7))
sc.collection.objects.link(floor)

for name, energy, rot in (("Key", 4.0, (50, 0, -35)), ("Fill", 1.2, (60, 0, 140)), ("Rim", 2.0, (70, 0, 80))):
    ld = bpy.data.lights.new(name, "SUN")
    ld.energy = energy
    lo = bpy.data.objects.new(name, ld)
    lo.rotation_euler = [math.radians(a) for a in rot]
    sc.collection.objects.link(lo)

cam_d = bpy.data.cameras.new("Cam")
cam_d.lens = 70
cam = bpy.data.objects.new("Cam", cam_d)
sc.collection.objects.link(cam)
sc.camera = cam
target = Vector((0, 0, 0.13))

for tag, az, el, dist in (("front", -30, 22, 1.5), ("top", 35, 50, 1.6), ("iso", -135, 35, 1.6)):
    a, e = math.radians(az), math.radians(el)
    direction = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = target + direction * dist
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(RENDER_DIR, "repairkit_%s.png" % tag)
    bpy.ops.render.render(write_still=True)
print("RENDERED")
