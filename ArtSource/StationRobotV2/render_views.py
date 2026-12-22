# Рендеры для согласования (выполняется из build_robot.py через exec; rig, RENDER_DIR уже определены)
import bpy, math, os
import numpy as np
from mathutils import Vector, Matrix

sc = bpy.context.scene


def rot_bone(name, axis, deg):
    pb = rig.pose.bones[name]
    M = pb.matrix.copy()
    piv = M.translation.copy()
    pb.matrix = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-piv) @ M
    bpy.context.view_layer.update()


def pose_relaxed():
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    rot_bone("Spine", "X", 4)
    rot_bone("Chest", "X", 4)
    rot_bone("Neck", "X", 3)
    rot_bone("Head", "X", 6)
    for S, s in (("Left", 1), ("Right", -1)):
        rot_bone(S + "Arm", "Y", 72 * s)
        rot_bone(S + "Arm", "X", -6)
        rot_bone(S + "ForeArm", "X", -22)
        for f in ("Index", "Middle", "Ring"):
            for i in (1, 2, 3):
                rot_bone("%sHand%s%d" % (S, f, i), "Y", 32 * s)
        rot_bone(S + "UpLeg", "Y", 4 * s)
        rot_bone(S + "UpLeg", "X", -12)
        rot_bone(S + "Leg", "X", 22)
        rot_bone(S + "Foot", "X", -10)
        rot_bone(S + "Foot", "Y", -4 * s)
    # опустить таз так, чтобы стопы стояли на полу
    dg = bpy.context.evaluated_depsgraph_get()
    mz = min((o.matrix_world @ v.co).z for o in bpy.data.objects if o.name.startswith("Part_LowerLeg")
             for v in o.evaluated_get(dg).data.vertices)
    pb = rig.pose.bones["Hips"]
    pb.matrix = Matrix.Translation((0, 0, -mz)) @ pb.matrix
    bpy.context.view_layer.update()


pose_relaxed()

# --- сцена
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
sc.render.resolution_x, sc.render.resolution_y = 720, 960
sc.render.image_settings.file_format = "PNG"
try:
    sc.view_settings.view_transform = "Standard"
except TypeError:
    pass
world = bpy.data.worlds.new("W")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.035, 0.036, 0.04, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
sc.world = world

floor_me = bpy.data.meshes.new("Floor")
floor_me.from_pydata([(-5, -5, 0), (5, -5, 0), (5, 5, 0), (-5, 5, 0)], [], [(0, 1, 2, 3)])
floor = bpy.data.objects.new("_Floor", floor_me)
fm = bpy.data.materials.new("_FloorMat")
fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.03, 0.03, 0.033, 1)
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
floor_me.materials.append(fm)
sc.collection.objects.link(floor)


def light(name, kind, energy, rot, loc=(0, 0, 3), size=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    if size is not None and kind == "SUN":
        ld.angle = size
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc
    lo.rotation_euler = [math.radians(a) for a in rot]
    sc.collection.objects.link(lo)
    return lo


light("_Key", "SUN", 3.2, (50, 0, -35), size=0.15)
light("_Fill", "SUN", 0.9, (60, 0, 150))
light("_Rim", "SUN", 1.6, (65, 0, 200))
light("_Top", "SUN", 0.6, (5, 0, 0))

cam_d = bpy.data.cameras.new("Cam")
cam_d.type = "ORTHO"
cam = bpy.data.objects.new("_Cam", cam_d)
sc.collection.objects.link(cam)
sc.camera = cam
cam_d.clip_end = 50


def shoot(fname, yaw, elev, target, scale, res=(720, 960)):
    sc.render.resolution_x, sc.render.resolution_y = res
    cam_d.ortho_scale = scale
    d = Vector((math.sin(math.radians(yaw)) * math.cos(math.radians(elev)),
                -math.cos(math.radians(yaw)) * math.cos(math.radians(elev)),
                math.sin(math.radians(elev))))
    cam.location = Vector(target) + d * 8
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    path = os.path.join(RENDER_DIR, fname)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


views = [
    shoot("v_front.png", 0, 4, (0, 0, 0.92), 2.05),
    shoot("v_side.png", 90, 4, (0, 0, 0.92), 2.05),
    shoot("v_back.png", 180, 4, (0, 0, 0.92), 2.05),
    shoot("v_34.png", -38, 18, (0, 0, 0.92), 2.05),
]
hand = rig.matrix_world @ rig.pose.bones["LeftHand"].head
shoot("v_head.png", -25, 8, (0, 0, 1.6), 0.62, (720, 720))
shoot("v_hand.png", 55, 5, (hand.x, hand.y, hand.z - 0.06), 0.42, (720, 720))
shoot("v_iso.png", -45, 35, (0, 0, 0.9), 2.4, (720, 720))
sh = rig.matrix_world @ rig.pose.bones["RightArm"].head
shoot("v_shoulder.png", 30, -8, (sh.x, sh.y, sh.z - 0.03), 0.4, (720, 720))


def load(p):
    img = bpy.data.images.load(p)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


sheet = np.concatenate([load(p) for p in views], axis=1)
h, w = sheet.shape[:2]
out = bpy.data.images.new("sheet", w, h)
out.pixels.foreach_set(sheet.ravel())
out.filepath_raw = os.path.join(RENDER_DIR, "sheet_views.png")
out.file_format = "PNG"
out.save()

detail = np.concatenate([load(os.path.join(RENDER_DIR, n)) for n in ("v_head.png", "v_shoulder.png", "v_hand.png", "v_iso.png")], axis=1)
h, w = detail.shape[:2]
out2 = bpy.data.images.new("detail", w, h)
out2.pixels.foreach_set(detail.ravel())
out2.filepath_raw = os.path.join(RENDER_DIR, "sheet_details.png")
out2.file_format = "PNG"
out2.save()
print("RENDER DONE")
