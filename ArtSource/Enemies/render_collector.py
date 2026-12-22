# Превью-рендеры Сборщика (exec из build_collector.py или collector_anims.py; нужны rig, RENDER_DIR).
import bpy, math, os
import numpy as np
from mathutils import Vector, Matrix

sc = bpy.context.scene


def setup_stage():
    if bpy.data.objects.get("_Cam"):
        return
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            pass
    sc.render.image_settings.file_format = "PNG"
    try:
        sc.view_settings.view_transform = "Standard"
    except TypeError:
        pass
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.05, 0.05, 0.055, 1)
    sc.world = world
    fme = bpy.data.meshes.new("_Floor")
    fme.from_pydata([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [], [(0, 1, 2, 3)])
    fl = bpy.data.objects.new("_Floor", fme)
    fm = bpy.data.materials.new("_FloorMat")
    fm.use_nodes = True
    fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.04, 0.04, 0.045, 1)
    fme.materials.append(fm)
    sc.collection.objects.link(fl)
    for name, e, rot in (("_Key", 3.4, (50, 0, -35)), ("_Fill", 1.0, (60, 0, 150)), ("_Rim", 2.0, (65, 0, 200)),
                         ("_Top", 0.6, (5, 0, 0))):
        ld = bpy.data.lights.new(name, "SUN")
        ld.energy = e
        lo = bpy.data.objects.new(name, ld)
        lo.rotation_euler = [math.radians(a) for a in rot]
        sc.collection.objects.link(lo)
    cd = bpy.data.cameras.new("_Cam")
    cd.type = "ORTHO"
    cd.clip_end = 50
    cam = bpy.data.objects.new("_Cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam


def shoot(path, yaw, elev, target, scale, res=(600, 800)):
    cam = bpy.data.objects["_Cam"]
    sc.render.resolution_x, sc.render.resolution_y = res
    cam.data.ortho_scale = scale
    d = Vector((math.sin(math.radians(yaw)) * math.cos(math.radians(elev)),
                -math.cos(math.radians(yaw)) * math.cos(math.radians(elev)), math.sin(math.radians(elev))))
    cam.location = Vector(target) + d * 8
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def load_px(p):
    img = bpy.data.images.load(p)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)


def sheet(paths, out_path, cols=None):
    imgs = [load_px(p) for p in paths]
    cols = cols or len(imgs)
    rows = [np.concatenate(imgs[i:i + cols] + [np.zeros_like(imgs[0])] * (cols - len(imgs[i:i + cols])), axis=1)
            for i in range(0, len(imgs), cols)]
    a = np.concatenate(rows[::-1], axis=0)
    h, w = a.shape[:2]
    out = bpy.data.images.new("sheet", w, h)
    out.pixels.foreach_set(a.ravel())
    out.filepath_raw = out_path
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    for p in paths:
        os.remove(p)


def rest_relaxed():
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    for S, s in (("Left", 1), ("Right", -1)):
        pb = rig.pose.bones[S + "Arm"]
        M = pb.matrix.copy()
        piv = M.translation.copy()
        pb.matrix = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(62 * s), 4, "Y") @ Matrix.Translation(-piv) @ M
        bpy.context.view_layer.update()


if __name__ != "__collector_anims__":
    setup_stage()
    tmp = []
    for pose in ("T", "A"):
        if pose == "A":
            rest_relaxed()
        for nm, yaw, el in (("front", 0, 4), ("side", 90, 4), ("back", 180, 4), ("34", -38, 15)):
            tmp.append(shoot(os.path.join(RENDER_DIR, "_v_%s_%s.png" % (pose, nm)), yaw, el, (0, 0, 1.0),
                             2.6 if pose == "T" else 2.15))
    sheet(tmp[:4], os.path.join(RENDER_DIR, "views_tpose.png"))
    sheet(tmp[4:], os.path.join(RENDER_DIR, "views_relaxed.png"))
    det = [shoot(os.path.join(RENDER_DIR, "_d_head.png"), -30, 8, (0, -0.15, 1.68), 0.55, (600, 600)),
           shoot(os.path.join(RENDER_DIR, "_d_head2.png"), 70, 5, (0, -0.15, 1.68), 0.55, (600, 600)),
           shoot(os.path.join(RENDER_DIR, "_d_arm.png"), -40, 20, (-0.55, -0.1, 1.25), 0.9, (600, 600)),
           shoot(os.path.join(RENDER_DIR, "_d_back.png"), 150, 20, (-0.1, 0.1, 1.35), 0.9, (600, 600))]
    sheet(det, os.path.join(RENDER_DIR, "details.png"))
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    print("RENDER DONE")
