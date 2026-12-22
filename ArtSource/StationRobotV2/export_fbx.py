# Экспорт робота V2 в FBX для Unity (запуск: blender -b StationRobotV2.blend --python export_fbx.py)
import bpy, os

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "Assets", "MyAssets", "StationRobotV2")
os.makedirs(OUT_DIR, exist_ok=True)
OUT = os.path.join(OUT_DIR, "StationRobotV2.fbx")

rig = bpy.data.objects["Armature"]
for pb in rig.pose.bones:                      # экспорт в покое (T-поза)
    pb.matrix_basis.identity()
rig.data.pose_position = "REST"
rig.data.pose_position = "POSE"

keep = {rig} | {o for o in bpy.data.objects if o.parent == rig}
for o in bpy.data.objects:
    o.select_set(o in keep)
bpy.context.view_layer.objects.active = rig

bpy.ops.export_scene.fbx(
    filepath=OUT,
    use_selection=True,
    object_types={"ARMATURE", "MESH", "EMPTY"},
    apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_UNITS",
    axis_forward="-Z",
    axis_up="Y",
    use_space_transform=True,
    bake_space_transform=False,
    mesh_smooth_type="OFF",
    use_mesh_modifiers=False,
    add_leaf_bones=False,
    primary_bone_axis="Y",
    secondary_bone_axis="X",
    use_armature_deform_only=False,
    armature_nodetype="NULL",
    bake_anim=False,
    path_mode="AUTO",
)
print("EXPORTED", OUT, [o.name for o in keep])
