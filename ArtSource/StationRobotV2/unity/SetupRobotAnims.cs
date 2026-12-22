// Импорт клипов StationRobotV2@*.fbx как Humanoid с аватаром основной модели.
// Запуск: unity command script run --file ArtSource/StationRobotV2/unity/SetupRobotAnims.cs --entry SetupRobotAnims.Run
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;

public static class SetupRobotAnims
{
    const string Model = "Assets/MyAssets/StationRobotV2/StationRobotV2.fbx";
    const string Dir = "Assets/MyAssets/StationRobotV2/Animations";

    public static string Run()
    {
        AssetDatabase.Refresh();
        var avatar = AssetDatabase.LoadAllAssetsAtPath(Model).OfType<Avatar>().First();
        var sb = new StringBuilder();
        foreach (var guid in AssetDatabase.FindAssets("t:Model", new[] { Dir }))
        {
            var path = AssetDatabase.GUIDToAssetPath(guid);
            var name = System.IO.Path.GetFileNameWithoutExtension(path).Split('@').Last();
            var mi = (ModelImporter)AssetImporter.GetAtPath(path);
            mi.materialImportMode = ModelImporterMaterialImportMode.None;
            mi.preserveHierarchy = true;   // иначе единственный корень Armature схлопывается и иерархия не совпадает с аватаром
            mi.animationType = ModelImporterAnimationType.Human;
            mi.avatarSetup = ModelImporterAvatarSetup.CopyFromOther;
            mi.sourceAvatar = avatar;
            mi.importAnimation = true;
            mi.clipAnimations = new ModelImporterClipAnimation[0];
            mi.SaveAndReimport();   // сначала импорт с аватаром, потом берём клип по умолчанию
            bool attack = name.Contains("Attack");
            ModelImporterClipAnimation Make(string clipName, bool mirror)
            {
                var src = mi.defaultClipAnimations.First();
                src.name = clipName;
                src.mirror = mirror;
                src.loopTime = !attack;          // удары не зациклены
                src.loopPose = !attack;
                src.lockRootRotation = true; src.keepOriginalOrientation = true;
                src.lockRootHeightY = true; src.keepOriginalPositionY = true;
                // удары: шаг вперёд уходит в root motion (XZ не запекается); циклы — на месте
                src.lockRootPositionXZ = !attack; src.keepOriginalPositionXZ = true;
                return src;
            }
            // удары сделаны правой конечностью; _L — зеркальная копия (Mirror в Humanoid)
            mi.clipAnimations = attack ? new[] { Make(name + "_R", false), Make(name + "_L", true) } : new[] { Make(name, false) };
            mi.SaveAndReimport();
            foreach (var clip in AssetDatabase.LoadAllAssetsAtPath(path).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview")))
                sb.AppendLine($"{path}: clip={clip.name} len={clip.length:F3}s human={clip.humanMotion} loop={clip.isLooping} rootMove={clip.averageSpeed * clip.length}");
        }
        return sb.ToString();
    }
}

public static class CheckRobotAnims
{
    // Проигрывает клипы на модели в превью-сцене (игровые сцены не трогает) и печатает ключевые точки.
    public static string Run()
    {
        var sb = new StringBuilder();
        var scene = UnityEditor.SceneManagement.EditorSceneManager.NewPreviewScene();
        try
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/MyAssets/StationRobotV2/StationRobotV2.fbx");
            var go = (GameObject)Object.Instantiate(prefab);
            UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(go, scene);
            var anim = go.GetComponent<Animator>() ?? go.AddComponent<Animator>();
            anim.avatar = AssetDatabase.LoadAllAssetsAtPath("Assets/MyAssets/StationRobotV2/StationRobotV2.fbx").OfType<Avatar>().First();
            foreach (var n in new[] { "Idle", "CombatIdle", "Run" })
            {
                var clip = AssetDatabase.LoadAllAssetsAtPath($"Assets/MyAssets/StationRobotV2/Animations/StationRobotV2@{n}.fbx").OfType<AnimationClip>().First(c => !c.name.StartsWith("__preview"));
                foreach (var t in new[] { 0f, clip.length * 0.5f })
                {
                    clip.SampleAnimation(go, t);
                    var r = go.GetComponentsInChildren<SkinnedMeshRenderer>();
                    float minY = float.MaxValue, maxY = float.MinValue;
                    foreach (var smr in r)
                    {
                        var m = new Mesh(); smr.BakeMesh(m, true);
                        foreach (var v in m.vertices) { var w = smr.transform.TransformPoint(v); minY = Mathf.Min(minY, w.y); maxY = Mathf.Max(maxY, w.y); }
                        Object.DestroyImmediate(m);
                    }
                    var lh = anim.GetBoneTransform(HumanBodyBones.LeftHand).position;
                    var rh = anim.GetBoneTransform(HumanBodyBones.RightHand).position;
                    sb.AppendLine($"{n} t={t:F2}: meshY {minY:F3}..{maxY:F3}  LHand {lh}  RHand {rh}  LFoot {anim.GetBoneTransform(HumanBodyBones.LeftFoot).position}");
                }
            }
        }
        finally { UnityEditor.SceneManagement.EditorSceneManager.ClosePreviewScene(scene); }
        return sb.ToString();
    }
}
