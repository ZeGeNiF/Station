# Превью стоек (выполняется из build_anims.py через exec; rig, made, RENDER_DIR уже определены)
import bpy, math, os
import numpy as np
from mathutils import Vector

sc = bpy.context.scene
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
sc.view_settings.view_transform = "Standard"
sc.render.image_settings.file_format = "PNG"
world = bpy.data.worlds.new("W")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.035, 0.036, 0.04, 1)
sc.world = world
fme = bpy.data.meshes.new("Floor")
fme.from_pydata([(-5, -5, 0), (5, -5, 0), (5, 5, 0), (-5, 5, 0)], [], [(0, 1, 2, 3)])
fm = bpy.data.materials.new("_FloorMat")
fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.03, 0.03, 0.033, 1)
fme.materials.append(fm)
sc.collection.objects.link(bpy.data.objects.new("_Floor", fme))
for nm, en, r in (("_Key", 3.2, (50, 0, -35)), ("_Fill", 0.9, (60, 0, 150)), ("_Rim", 1.6, (65, 0, 200)), ("_Top", 0.6, (5, 0, 0))):
    ld = bpy.data.lights.new(nm, "SUN")
    ld.energy = en
    lo = bpy.data.objects.new(nm, ld)
    lo.rotation_euler = [math.radians(a) for a in r]
    sc.collection.objects.link(lo)
cd = bpy.data.cameras.new("Cam")
cd.type = "ORTHO"
cd.clip_end = 50
cam = bpy.data.objects.new("_Cam", cd)
sc.collection.objects.link(cam)
sc.camera = cam


def shoot(path, yaw, elev, target, scale, res=(640, 900)):
    sc.render.resolution_x, sc.render.resolution_y = res
    cd.ortho_scale = scale
    d = Vector((math.sin(math.radians(yaw)) * math.cos(math.radians(elev)),
                -math.cos(math.radians(yaw)) * math.cos(math.radians(elev)),
                math.sin(math.radians(elev))))
    cam.location = Vector(target) + d * 8
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


rows = []
for name, act, last in made:
    if name == "Run" or "Attack" in name:
        continue
    rig.animation_data.action = act
    sc.frame_set(0)
    imgs = [shoot(os.path.join(RENDER_DIR, "p_%s_%d.png" % (name, i)), yaw, el, (0, 0, 0.88), 2.0)
            for i, (yaw, el) in enumerate(((0, 4), (90, 4), (-38, 18), (-45, 35)))]
    rows.append(np.concatenate(imgs, axis=1))
if rows:
    sheet = np.concatenate(rows[::-1], axis=0)  # в pixels строки снизу вверх: первая поза сверху
    h, w = sheet.shape[:2]
    out = bpy.data.images.new("poses", w, h)
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = os.path.join(RENDER_DIR, "sheet_poses.png")
    out.file_format = "PNG"
    out.save()

# --- раскадровка бега: 6 фаз сбоку и с игровой камеры
for name, act, last in made:
    if name != "Run":
        continue
    rig.animation_data.action = act
    rows = []
    for yaw, el, tag in ((90, 3, "side"), (-45, 35, "iso")):
        imgs = []
        for i in range(6):
            sc.frame_set(round(i * last / 6))
            imgs.append(shoot(os.path.join(RENDER_DIR, "r_%s_%d.png" % (tag, i)), yaw, el, (0, -0.02, 0.86), 2.0, (420, 820)))
        rows.append(np.concatenate(imgs, axis=1))
    sheet = np.concatenate(rows[::-1], axis=0)
    h, w = sheet.shape[:2]
    o = bpy.data.images.new("run", w, h)
    o.pixels.foreach_set(sheet.ravel())
    o.filepath_raw = os.path.join(RENDER_DIR, "sheet_run.png")
    o.file_format = "PNG"
    o.save()

# --- раскадровка ударов: 6 фаз с игровой камеры (начало, замах, перед попаданием, попадание, завершение, конец)
for group in ("Arm", "Leg"):
    rows = []
    for name, act, last in made:
        if not name.startswith(group + "Attack"):
            continue
        a = ATTACKS[name]
        rig.animation_data.action = act
        fr = [0, a["windup_peak"], (a["windup_peak"] + a["hit"]) // 2, a["hit"], (a["recover"] + a["frames"]) // 2, a["frames"]]
        imgs = []
        for i, f in enumerate(fr):
            sc.frame_set(f)
            imgs.append(shoot(os.path.join(RENDER_DIR, "a_%s_%d.png" % (name, i)), -45, 35,
                              (0, -a["step"] / 2 - 0.15, 0.85), 2.3, (400, 560)))
        rows.append(np.concatenate(imgs, axis=1))
    if rows:
        sheet = np.concatenate(rows[::-1], axis=0)
        h, w = sheet.shape[:2]
        o = bpy.data.images.new("atk" + group, w, h)
        o.pixels.foreach_set(sheet.ravel())
        o.filepath_raw = os.path.join(RENDER_DIR, "sheet_%sAttacks.png" % group)
        o.file_format = "PNG"
        o.save()
print("POSES DONE")
