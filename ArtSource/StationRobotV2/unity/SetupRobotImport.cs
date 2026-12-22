// Настройка импорта StationRobotV2.fbx как Humanoid и проверка аватара.
// Запуск: unity command script run --file ArtSource/StationRobotV2/unity/SetupRobotImport.cs --entry SetupRobotImport.Run
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;

public static class SetupRobotImport
{
    const string Path = "Assets/MyAssets/StationRobotV2/StationRobotV2.fbx";

    public static string Run()
    {
        AssetDatabase.ImportAsset(Path, ImportAssetOptions.ForceSynchronousImport);
        var mi = (ModelImporter)AssetImporter.GetAtPath(Path);
        // сброс старого описания скелета: Generic -> Human заново строит автосопоставление костей
        mi.animationType = ModelImporterAnimationType.Generic;
        mi.SaveAndReimport();
        mi.animationType = ModelImporterAnimationType.Human;
        mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
        mi.importAnimation = false;
        mi.importBlendShapes = false;
        mi.importCameras = false;
        mi.importLights = false;
        mi.SaveAndReimport();

        var sb = new StringBuilder();
        var avatar = AssetDatabase.LoadAllAssetsAtPath(Path).OfType<Avatar>().FirstOrDefault();
        sb.AppendLine($"avatar: {(avatar ? avatar.name : "NONE")} valid={avatar && avatar.isValid} human={avatar && avatar.isHuman}");
        var hd = mi.humanDescription;
        sb.AppendLine($"mapped bones: {hd.human.Length}");
        sb.AppendLine(string.Join(", ", hd.human.Select(h => h.humanName + "=" + h.boneName)));

        var go = AssetDatabase.LoadAssetAtPath<GameObject>(Path);
        var t = go.transform;
        System.Func<string, Transform> find = n => t.GetComponentsInChildren<Transform>(true).First(x => x.name == n);
        var head = find("Head");
        sb.AppendLine($"root scale {t.localScale}, HeadBone {find("Head").position}, LeftHand {find("LeftHand").position}, LeftFoot {find("LeftFoot").position}");
        sb.AppendLine($"Mount_Hand_L {find("Mount_Hand_L").position}, Mount_Foot_L {find("Mount_Foot_L").position} (parent {find("Mount_Foot_L").parent.name})");
        foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            sb.AppendLine($"  {r.name}: bones={r.bones.Length} tris={r.sharedMesh.triangles.Length / 3} mats={string.Join("/", r.sharedMaterials.Select(m => m ? m.name : "null"))} bounds={r.bounds}");
        return sb.ToString();
    }
}

public static class CheckRobotAvatar
{
    public static string Run()
    {
        const string p = "Assets/MyAssets/StationRobotV2/StationRobotV2.fbx";
        var av = AssetDatabase.LoadAllAssetsAtPath(p).OfType<Avatar>().FirstOrDefault();
        var go = AssetDatabase.LoadAssetAtPath<GameObject>(p);
        var names = go.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).Where(g => g.Count() > 1).Select(g => g.Key);
        return $"avatar valid={av.isValid} human={av.isHuman}; duplicate names: [{string.Join(",", names)}]";
    }
}

public static class CheckRobotEye
{
    public static string Run()
    {
        var mats = AssetDatabase.LoadAllAssetsAtPath("Assets/MyAssets/StationRobotV2/StationRobotV2.fbx").OfType<Material>();
        return string.Join("\n", mats.Select(m => $"{m.name}: shader={m.shader.name} color={(m.HasProperty("_BaseColor") ? m.GetColor("_BaseColor").ToString() : "-")} emission={(m.HasProperty("_EmissionColor") ? m.GetColor("_EmissionColor").ToString() : "-")} kw={string.Join(",", m.shaderKeywords)}"));
    }
}
