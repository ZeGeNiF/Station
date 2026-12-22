// Импорт «Сборщика» как Humanoid, настройка клипов, проверка аватара и ретаргета зомби-клипа, снимок рядом с роботом.
// Запуск: unity command script run --file ArtSource/Enemies/unity/SetupCollectorImport.cs --entry SetupCollectorImport.Run
// Снимок: ... --entry SetupCollectorImport.Shot  (рендер в отдельной превью-сцене, открытые сцены не трогаются)
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

public static class SetupCollectorImport
{
    const string Dir = "Assets/MyAssets/Enemies/Collector/";
    const string Model = Dir + "Collector.fbx";
    static readonly string[] Loops = { "Idle", "Walk", "GrabHold" };

    public static string Run()
    {
        var sb = new StringBuilder();
        AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        foreach (var f in Directory.GetFiles(Dir, "*.fbx")) AssetDatabase.ImportAsset(f.Replace('\\', '/'), ImportAssetOptions.ForceSynchronousImport);
        var mi = (ModelImporter)AssetImporter.GetAtPath(Model);
        mi.animationType = ModelImporterAnimationType.Human;
        mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
        mi.importAnimation = false;
        mi.importBlendShapes = false;
        mi.importCameras = false;
        mi.importLights = false;
        mi.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
        mi.SaveAndReimport();

        var avatar = AssetDatabase.LoadAllAssetsAtPath(Model).OfType<Avatar>().First();
        sb.AppendLine($"avatar {avatar.name}: valid={avatar.isValid} human={avatar.isHuman}");
        sb.AppendLine("mapped: " + string.Join(", ", mi.humanDescription.human.Select(h => h.humanName + "=" + h.boneName)));

        foreach (var path in Directory.GetFiles(Dir, "Collector@*.fbx"))
        {
            var p = path.Replace('\\', '/');
            var clipName = Path.GetFileNameWithoutExtension(p).Split('@')[1];
            var ci = (ModelImporter)AssetImporter.GetAtPath(p);
            ci.animationType = ModelImporterAnimationType.Generic;   // сброс: заново строит описание скелета
            ci.clipAnimations = new ModelImporterClipAnimation[0];
            ci.SaveAndReimport();
            ci.animationType = ModelImporterAnimationType.Human;
            // в клипах нет меша, поэтому корень FBX = Armature, а не Collector: аватар копировать нельзя,
            // строим свой из той же T-позы (те же кости и рест-поза — мышечные кривые совместимы)
            ci.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            ci.importAnimation = true;
            ci.materialImportMode = ModelImporterMaterialImportMode.None;
            var def = ci.defaultClipAnimations[0];
            def.name = clipName;
            def.loopTime = Loops.Contains(clipName);
            def.loopPose = false;
            def.lockRootRotation = true;            // Root Transform Rotation: Bake Into Pose (Original)
            def.keepOriginalOrientation = true;
            def.lockRootHeightY = true;             // Position Y: Bake Into Pose (Original) — таз опускается в самом клипе
            def.keepOriginalPositionY = true;
            def.lockRootPositionXZ = true;          // Position XZ: Bake Into Pose — корень на месте
            def.keepOriginalPositionXZ = true;
            ci.clipAnimations = new[] { def };
            ci.SaveAndReimport();
            var clip = AssetDatabase.LoadAllAssetsAtPath(p).OfType<AnimationClip>().First(c => !c.name.StartsWith("__preview"));
            sb.AppendLine($"clip {clip.name}: {clip.length:F3}s loop={clip.isLooping} human={clip.humanMotion}");
        }

        // ретаргет: зомби-ходьба на аватаре Сборщика
        var go = (GameObject)Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(Model));
        try
        {
            var an = go.GetComponent<Animator>() ?? go.AddComponent<Animator>();
            an.avatar = avatar;
            foreach (var zp in new[] { "Assets/Animation/Zombie/Zombie Walk.fbx", "Assets/Animation/Zombie/Zombie Idle.fbx",
                                       Dir + "Collector@Overhead.fbx" })
            {
                var zc = AssetDatabase.LoadAllAssetsAtPath(zp).OfType<AnimationClip>().First(c => !c.name.StartsWith("__preview"));
                foreach (var t in new[] { 0f, 0.5f })
                {
                    zc.SampleAnimation(go, zc.length * t);
                    var head = an.GetBoneTransform(HumanBodyBones.Head).position;
                    var hips = an.GetBoneTransform(HumanBodyBones.Hips).position;
                    var lf = an.GetBoneTransform(HumanBodyBones.LeftFoot).position;
                    var rf = an.GetBoneTransform(HumanBodyBones.RightFoot).position;
                    var rh = an.GetBoneTransform(HumanBodyBones.RightHand).position;
                    sb.AppendLine($"{Path.GetFileName(zp)} t={t:F1}: head {head} hips {hips} feet {lf} {rf} rHand {rh}");
                }
            }
        }
        finally { Object.DestroyImmediate(go); }

        foreach (var r in AssetDatabase.LoadAssetAtPath<GameObject>(Model).GetComponentsInChildren<SkinnedMeshRenderer>(true))
            sb.AppendLine($"renderer {r.name}: tris={r.sharedMesh.triangles.Length / 3} bones={r.bones.Length} mats={string.Join("/", r.sharedMaterials.Select(m => m ? m.name : "null"))} bounds={r.sharedMesh.bounds.size}");
        return sb.ToString();
    }

    // Снимок для масштаба: Сборщик (поза Idle и кадр Overhead) рядом с роботом, в изолированной превью-сцене.
    public static string Shot()
    {
        var scene = EditorSceneManager.NewPreviewScene();
        try
        {
            GameObject Spawn(string path, Vector3 pos, float yaw)
            {
                var g = (GameObject)Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(path));
                SceneManager_Move(g, scene);
                g.transform.SetPositionAndRotation(pos, Quaternion.Euler(0, yaw, 0));
                return g;
            }
            var robot = Spawn("Assets/MyAssets/StationRobotV2/StationRobotV2.fbx", new Vector3(-1.1f, 0, 0), 160);
            var robotIdle = AssetDatabase.LoadAllAssetsAtPath("Assets/MyAssets/StationRobotV2/Animations/StationRobotV2@Idle.fbx")
                .OfType<AnimationClip>().FirstOrDefault(c => !c.name.StartsWith("__preview"));
            if (robotIdle) robotIdle.SampleAnimation(robot, 0);
            robot.transform.SetPositionAndRotation(new Vector3(-1.0f, 0, 0), Quaternion.Euler(0, 165, 0));
            var col = Spawn(Model, new Vector3(0.2f, 0, 0), 200);
            Clip("Idle").SampleAnimation(col, 0.5f);
            col.transform.SetPositionAndRotation(new Vector3(0.25f, 0, 0), Quaternion.Euler(0, 195, 0));
            var col2 = Spawn(Model, new Vector3(1.7f, 0, 0.3f), 235);
            Clip("Overhead").SampleAnimation(col2, 0.85f);
            col2.transform.SetPositionAndRotation(new Vector3(1.8f, 0, 0.4f), Quaternion.Euler(0, 230, 0));

            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            SceneManager_Move(floor, scene);
            floor.transform.localScale = Vector3.one * 2;
            var fm = new Material(Shader.Find("Universal Render Pipeline/Lit")) { color = new Color(0.18f, 0.18f, 0.19f) };
            floor.GetComponent<Renderer>().sharedMaterial = fm;

            var lg = new GameObject("Sun"); SceneManager_Move(lg, scene);
            var l = lg.AddComponent<Light>(); l.type = LightType.Directional; l.intensity = 1.6f;
            lg.transform.rotation = Quaternion.Euler(40, 150, 0);
            var lg2 = new GameObject("Fill"); SceneManager_Move(lg2, scene);
            var l2 = lg2.AddComponent<Light>(); l2.type = LightType.Directional; l2.intensity = 0.5f;
            lg2.transform.rotation = Quaternion.Euler(20, -40, 0);

            var cg = new GameObject("Cam"); SceneManager_Move(cg, scene);
            var cam = cg.AddComponent<Camera>();
            cam.scene = scene;
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.1f, 0.1f, 0.11f);
            cam.fieldOfView = 32;
            cg.transform.position = new Vector3(0.25f, 1.35f, -5.6f);
            cg.transform.LookAt(new Vector3(0.25f, 0.95f, 0));
            var rt = new RenderTexture(1600, 900, 24);
            cam.targetTexture = rt;
            cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(1600, 900, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, 1600, 900), 0, 0);
            tex.Apply();
            RenderTexture.active = null;
            var outp = Path.GetFullPath("ArtSource/Enemies/renders/unity_scale.png");
            File.WriteAllBytes(outp, tex.EncodeToPNG());
            var colH = col.GetComponent<Animator>().GetBoneTransform(HumanBodyBones.Head).position.y;
            return $"saved {outp}; collector head bone y={colH:F2}";
        }
        finally { EditorSceneManager.ClosePreviewScene(scene); }
    }

    static void SceneManager_Move(GameObject g, UnityEngine.SceneManagement.Scene s) =>
        UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(g, s);

    static AnimationClip Clip(string n) =>
        AssetDatabase.LoadAllAssetsAtPath(Dir + "Collector@" + n + ".fbx").OfType<AnimationClip>().First(c => !c.name.StartsWith("__preview"));
}
