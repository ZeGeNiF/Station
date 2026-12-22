// Импорт «Резака» как Generic: аватар строится из Cutter.fbx, все клипы Cutter@*.fbx копируют этот аватар (один Animator играет всё).
// Проверки: пути кривых каждого клипа есть в иерархии модели, клип реально двигает кости, разворот в TailSweep
// идёт без скачков (кватернионы/эйлеры не «перещёлкнулись»), остриё в Sweep в момент удара там же, где в Blender.
// Запуск: unity command script run --file ArtSource/Enemies/unity/SetupCutterImport.cs --entry SetupCutterImport.Run
// Снимок рядом с роботом: ... --entry SetupCutterImport.Shot  (отдельная превью-сцена, открытые сцены не трогаются)
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

public static class SetupCutterImport
{
    const string Dir = "Assets/MyAssets/Enemies/Cutter/";
    const string Model = Dir + "Cutter.fbx";
    static readonly string[] Loops = { "Idle", "Walk", "Run", "Dash" };

    public static string Run()
    {
        var sb = new StringBuilder();
        AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        var mi = (ModelImporter)AssetImporter.GetAtPath(Model);
        mi.animationType = ModelImporterAnimationType.Generic;
        mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
        mi.motionNodeName = "";
        mi.preserveHierarchy = true;
        mi.importAnimation = false;
        mi.importBlendShapes = false;
        mi.importCameras = false;
        mi.importLights = false;
        mi.optimizeGameObjects = false;
        mi.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
        mi.SaveAndReimport();
        var avatar = AssetDatabase.LoadAllAssetsAtPath(Model).OfType<Avatar>().First();
        sb.AppendLine($"avatar {avatar.name}: valid={avatar.isValid} human={avatar.isHuman}");

        var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(Model);
        var paths = new HashSet<string>(prefab.GetComponentsInChildren<Transform>(true)
            .Select(t => AnimationUtility.CalculateTransformPath(t, prefab.transform)));

        var go = (GameObject)Object.Instantiate(prefab);
        try
        {
            var anim = go.GetComponent<Animator>();
            sb.AppendLine($"model root children: {string.Join(", ", Enumerable.Range(0, go.transform.childCount).Select(i => go.transform.GetChild(i).name))}; animator={(anim ? anim.avatar.name : "none")}; transforms={paths.Count}");
            foreach (var path in Directory.GetFiles(Dir, "Cutter@*.fbx").OrderBy(p => p))
            {
                var p = path.Replace('\\', '/');
                var clipName = Path.GetFileNameWithoutExtension(p).Split('@')[1];
                var ci = (ModelImporter)AssetImporter.GetAtPath(p);
                ci.animationType = ModelImporterAnimationType.Generic;
                ci.avatarSetup = ModelImporterAvatarSetup.CopyFromOther;
                ci.sourceAvatar = avatar;
                ci.motionNodeName = "";
                ci.preserveHierarchy = true;   // в клипах один корень FBX (Armature) — без этого Unity его схлопнет и пути кривых не совпадут с моделью
                ci.importAnimation = true;
                ci.importBlendShapes = false;
                ci.importCameras = false;
                ci.importLights = false;
                ci.materialImportMode = ModelImporterMaterialImportMode.None;
                ci.animationCompression = ModelImporterAnimationCompression.Optimal;
                ci.resampleCurves = true;
                var def = ci.defaultClipAnimations[0];
                def.name = clipName;
                def.loopTime = Loops.Contains(clipName);
                def.loopPose = false;
                def.lockRootRotation = false;
                def.lockRootHeightY = false;
                def.lockRootPositionXZ = false;
                ci.clipAnimations = new[] { def };
                ci.SaveAndReimport();

                var clip = AssetDatabase.LoadAllAssetsAtPath(p).OfType<AnimationClip>().First(c => !c.name.StartsWith("__preview"));
                var binds = AnimationUtility.GetCurveBindings(clip);
                var missing = binds.Select(b => b.path).Distinct().Where(x => !paths.Contains(x)).ToList();
                var head = FindDeep(go.transform, "Head");
                var tip = FindDeep(go.transform, "BladeR");
                var tail = FindDeep(go.transform, "Tail6");
                clip.SampleAnimation(go, 0f);
                var h0 = head.position; var b0 = tip.position; var t0 = tail.position;
                float maxMove = 0f;
                for (int k = 1; k <= 8; k++)
                {
                    clip.SampleAnimation(go, clip.length * k / 8f);
                    maxMove = Mathf.Max(maxMove, (head.position - h0).magnitude, (tip.position - b0).magnitude, (tail.position - t0).magnitude);
                }
                sb.AppendLine($"clip {clip.name}: {clip.length:F3}s loop={clip.isLooping} curves={binds.Length} missingPaths={missing.Count}{(missing.Count > 0 ? " e.g. " + missing[0] : "")} maxBoneMove={maxMove:F3}m");
            }

            // TailSweep: поворот корпуса по кадрам 1/60 с — без скачков, суммарно ~360°
            var body = FindDeep(go.transform, "Body");
            var ts = Clip("TailSweep");
            float prevYaw = 0f, total = 0f, maxStep = 0f;
            for (int k = 0; k <= Mathf.RoundToInt(ts.length * 60f); k++)
            {
                ts.SampleAnimation(go, k / 60f);
                var yaw = Mathf.Atan2(FindDeep(go.transform, "Neck").position.x - body.position.x, FindDeep(go.transform, "Neck").position.z - body.position.z) * Mathf.Rad2Deg;
                if (k > 0)
                {
                    var d = Mathf.DeltaAngle(prevYaw, yaw);
                    total += d;
                    maxStep = Mathf.Max(maxStep, Mathf.Abs(d));
                }
                prevYaw = yaw;
            }
            sb.AppendLine($"TailSweep: суммарный поворот шеи вокруг корпуса {total:F0}°, макс. шаг за 1/60 с {maxStep:F1}°");

            // Sweep: остриё правого клинка в момент удара (кадр 17.3) — сверка с cutter_timings.md
            var sw = Clip("Sweep");
            sw.SampleAnimation(go, 17.3f / 30f);
            var bR = FindDeep(go.transform, "BladeR");
            var tipPos = bR.position + bR.up * 1.1943f;      // длина кости BladeR (от корня клинка до острия)
            sb.AppendLine($"Sweep f17.3: остриё BladeR в {tipPos.ToString("F2")} (в Blender-замере (0.24, 1.27, 1.83))");
        }
        finally { Object.DestroyImmediate(go); }

        foreach (var r in prefab.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            sb.AppendLine($"renderer {r.name}: tris={r.sharedMesh.triangles.Length / 3} verts={r.sharedMesh.vertexCount} bones={r.bones.Length} mats={string.Join("/", r.sharedMaterials.Select(m => m ? m.name : "null"))} bounds={r.sharedMesh.bounds.size}");
        return sb.ToString();
    }

    // Снимок для масштаба: робот, Резак в Idle рядом, Резак в момент удара Sweep, Резак в TailSweep (хвост метёт).
    public static string Shot()
    {
        var scene = EditorSceneManager.NewPreviewScene();
        var sb = new StringBuilder();
        try
        {
            GameObject Spawn(string path)
            {
                var g = (GameObject)Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(path));
                UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(g, scene);
                return g;
            }
            var robot = Spawn("Assets/MyAssets/StationRobotV2/StationRobotV2.fbx");
            var robotIdle = AssetDatabase.LoadAllAssetsAtPath("Assets/MyAssets/StationRobotV2/Animations/StationRobotV2@Idle.fbx")
                .OfType<AnimationClip>().FirstOrDefault(c => !c.name.StartsWith("__preview"));
            if (robotIdle) robotIdle.SampleAnimation(robot, 0);
            robot.transform.SetPositionAndRotation(Vector3.zero, Quaternion.Euler(0, 160, 0));
            var ra = robot.GetComponent<Animator>();
            var rhead = ra && ra.isHuman ? ra.GetBoneTransform(HumanBodyBones.Head) : null;
            var rb = robot.GetComponentsInChildren<Renderer>().Select(r => r.bounds).Aggregate((a, b) => { a.Encapsulate(b); return a; });
            sb.AppendLine($"robot: top y={rb.max.y:F2} head bone y={(rhead ? rhead.position.y : 0):F2}");

            var cIdle = Spawn(Model);
            Clip("Idle").SampleAnimation(cIdle, 0.4f);
            cIdle.transform.SetPositionAndRotation(new Vector3(1.6f, 0, 0.3f), Quaternion.Euler(0, 200, 0));
            var cSweep = Spawn(Model);
            Clip("Sweep").SampleAnimation(cSweep, 17.3f / 30f);
            cSweep.transform.SetPositionAndRotation(new Vector3(-2.3f, 0, 1.6f), Quaternion.Euler(0, 150, 0));
            var cTail = Spawn(Model);
            Clip("TailSweep").SampleAnimation(cTail, 16f / 30f);
            cTail.transform.SetPositionAndRotation(new Vector3(4.6f, 0, 3.2f), Quaternion.Euler(0, 210, 0));

            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(floor, scene);
            floor.transform.localScale = Vector3.one * 3;
            floor.GetComponent<Renderer>().sharedMaterial = new Material(Shader.Find("Universal Render Pipeline/Lit")) { color = new Color(0.18f, 0.18f, 0.19f) };
            var lg = new GameObject("Sun"); UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(lg, scene);
            var l = lg.AddComponent<Light>(); l.type = LightType.Directional; l.intensity = 1.6f;
            lg.transform.rotation = Quaternion.Euler(40, 150, 0);
            var lg2 = new GameObject("Fill"); UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(lg2, scene);
            var l2 = lg2.AddComponent<Light>(); l2.type = LightType.Directional; l2.intensity = 0.7f;
            lg2.transform.rotation = Quaternion.Euler(20, -40, 0);

            var cg = new GameObject("Cam"); UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(cg, scene);
            var cam = cg.AddComponent<Camera>();
            cam.scene = scene;
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.1f, 0.1f, 0.11f);
            cam.fieldOfView = 36;
            cg.transform.position = new Vector3(0.6f, 2.0f, -7.4f);
            cg.transform.LookAt(new Vector3(0.6f, 1.2f, 1.0f));
            var rt = new RenderTexture(1600, 900, 24);
            cam.targetTexture = rt;
            void Save(string file)
            {
                cam.Render();
                RenderTexture.active = rt;
                var tex = new Texture2D(1600, 900, TextureFormat.RGB24, false);
                tex.ReadPixels(new Rect(0, 0, 1600, 900), 0, 0);
                tex.Apply();
                RenderTexture.active = null;
                File.WriteAllBytes(Path.GetFullPath(file), tex.EncodeToPNG());
                sb.AppendLine("saved " + Path.GetFullPath(file));
            }
            Save("ArtSource/Enemies/renders_cutter/unity_scale.png");
            // крупно: робот и Резак в Idle рядом
            cg.transform.position = new Vector3(0.9f, 1.6f, -5.0f);
            cg.transform.LookAt(new Vector3(0.9f, 1.35f, 0.2f));
            Save("ArtSource/Enemies/renders_cutter/unity_scale_close.png");
            var b = cIdle.GetComponentInChildren<SkinnedMeshRenderer>();
            sb.AppendLine($"cutter idle bounds={b.bounds.size} top y={b.bounds.max.y:F2}");
            return sb.ToString();
        }
        finally { EditorSceneManager.ClosePreviewScene(scene); }
    }

    static Transform FindDeep(Transform t, string n) =>
        t.GetComponentsInChildren<Transform>(true).First(x => x.name == n);

    static AnimationClip Clip(string n) =>
        AssetDatabase.LoadAllAssetsAtPath(Dir + "Cutter@" + n + ".fbx").OfType<AnimationClip>().First(c => !c.name.StartsWith("__preview"));
}
