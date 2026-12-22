# Модификация «Молот»: ударная часть вместо кисти (рука) и вместо стопы (нога).
# Запуск: blender -b --factory-startup --python build_hammer.py
# Оси (Blender, Z вверх):
#   рука — начало координат в запястье, молот продолжается вдоль +Z (по оси предплечья);
#   нога — начало координат в лодыжке, молот уходит вниз до пола (-Z), носок вперёд (-Y).
import bpy, math, os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "Mods")
RENDER_DIR = os.path.join(HERE, "renders")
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
    return {
        "dark": mat("HM_DarkMetal", (0.09, 0.095, 0.1), 0.9, 0.42),    # тёмный металл корпуса
        "face": mat("HM_Face", (0.32, 0.33, 0.35), 0.95, 0.28),       # ударная грань, светлее
        "band": mat("HM_Band", (0.16, 0.17, 0.18), 0.85, 0.5),        # обоймы и болты
        "glow": mat("HM_Glow", (1.0, 0.45, 0.1), 0.0, 0.4, (1.0, 0.45, 0.1), 3.0),  # тёплый индикатор
    }


parts = []


def keep(o, m):
    o.data.materials.clear()
    o.data.materials.append(m)
    parts.append(o)
    return o


def box(size, loc, m, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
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


def join(name):
    for o in bpy.data.objects:
        o.select_set(o in parts)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for p in o.data.polygons:
        p.use_smooth = False
    print("TRIS", name, sum(len(p.vertices) - 2 for p in o.data.polygons))
    parts.clear()
    return o


def export(o, filename):
    for ob in bpy.data.objects:
        ob.select_set(ob == o)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(
        filepath=os.path.join(OUT_DIR, filename),
        use_selection=True, object_types={"MESH"},
        apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z", axis_up="Y", bake_space_transform=True,
        mesh_smooth_type="OFF", path_mode="AUTO")


# ---------------- рука ----------------
reset()
M = materials()
# переходник от запястья
cyl(0.05, 0.05, (0, 0, 0.02), M["band"], verts=10)
cyl(0.062, 0.025, (0, 0, 0.055), M["dark"], verts=10)
# тело молота — массивный брусок вдоль оси руки
box((0.15, 0.15, 0.17), (0, 0, 0.15), M["dark"], bevel=0.018)
# обоймы по краям
for z in (0.085, 0.215):
    box((0.165, 0.165, 0.03), (0, 0, z), M["band"], bevel=0.008)
# ударная грань на конце
box((0.13, 0.13, 0.03), (0, 0, 0.245), M["face"], bevel=0.01)
# болты по бокам
for x, y in ((0.083, 0), (-0.083, 0), (0, 0.083), (0, -0.083)):
    rot = (0, math.radians(90), 0) if y == 0 else (math.radians(90), 0, 0)
    cyl(0.014, 0.012, (x, y, 0.15), M["band"], rot=rot, verts=6)
# индикатор
box((0.03, 0.006, 0.012), (0, -0.077, 0.12), M["glow"])
arm = join("Hammer_Arm")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Hammer_Arm.blend"))
export(arm, "Hammer_Arm.fbx")

# ---------------- нога ----------------
reset()
M = materials()
ANKLE = 0.12   # высота лодыжки над полом у робота
# крепление к голени
cyl(0.048, 0.05, (0, 0, -0.01), M["band"], verts=10)
# ударная часть-«ботинок»: плоский низ на уровне пола, вытянута вперёд (-Y)
box((0.15, 0.25, 0.1), (0, -0.03, -ANKLE + 0.05), M["dark"], bevel=0.016)
box((0.13, 0.13, 0.05), (0, 0.0, -0.035), M["dark"], bevel=0.012)
# обойма и подошва-ударник
box((0.16, 0.26, 0.022), (0, -0.03, -ANKLE + 0.09), M["band"], bevel=0.006)
box((0.14, 0.23, 0.018), (0, -0.03, -ANKLE + 0.009), M["face"], bevel=0.006)
# носок — ударная грань спереди
box((0.13, 0.02, 0.07), (0, -0.165, -ANKLE + 0.045), M["face"], bevel=0.006)
for x in (0.08, -0.08):
    cyl(0.013, 0.012, (x, -0.03, -ANKLE + 0.05), M["band"], rot=(0, math.radians(90), 0), verts=6)
box((0.03, 0.006, 0.012), (0, -0.157, -ANKLE + 0.085), M["glow"])
leg = join("Hammer_Leg")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "Hammer_Leg.blend"))
export(leg, "Hammer_Leg.fbx")

# ---------------- превью обоих ----------------
reset()
bpy.ops.wm.append(filepath=os.path.join(HERE, "Hammer_Arm.blend", "Object", "Hammer_Arm"),
                  directory=os.path.join(HERE, "Hammer_Arm.blend", "Object"), filename="Hammer_Arm")
bpy.ops.wm.append(filepath=os.path.join(HERE, "Hammer_Leg.blend", "Object", "Hammer_Leg"),
                  directory=os.path.join(HERE, "Hammer_Leg.blend", "Object"), filename="Hammer_Leg")
sc = bpy.context.scene
a = bpy.data.objects["Hammer_Arm"]
l = bpy.data.objects["Hammer_Leg"]
a.location = (-0.17, 0, 0.12)
l.location = (0.17, 0, 0.12)
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
sc.render.resolution_x, sc.render.resolution_y = 800, 560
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
target = Vector((0, 0, 0.12))
for tag, az, el in (("a", -35, 20), ("b", 150, 25)):
    ar, er = math.radians(az), math.radians(el)
    cam.location = target + Vector((math.sin(ar) * math.cos(er), -math.cos(ar) * math.cos(er), math.sin(er))) * 1.3
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(RENDER_DIR, "hammer_%s.png" % tag)
    bpy.ops.render.render(write_still=True)
print("DONE")
