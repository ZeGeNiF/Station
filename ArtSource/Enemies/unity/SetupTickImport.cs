// Импорт «Клеща» как Generic: аватар строится из Tick.fbx, все клипы Tick@*.fbx копируют этот аватар (один Animator играет всё).
// Проверка: пути кривых каждого клипа существуют в иерархии модели, клип реально двигает кости.
// Запуск: unity command script run --file ArtSource/Enemies/unity/SetupTickImport.cs --entry SetupTickImport.Run
// Снимок рядом с роботом: ... --entry SetupTickImport.Shot  (отдельная превью-сцена, открытые сцены не трогаются)
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

public static class SetupTickImport
{
    const string Dir = "Assets/MyAssets/Enemies/Tick/";
    const string Model = Dir + "Tick.fbx";
    static readonly string[] Loops = { "Idle", "Run", "Circle", "CircleRight", "Leap", "LegGrab" };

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
            sb.AppendLine($"model root children: {string.Join(", ", Enumerable.Range(0, go.transform.childCount).Select(i => go.transform.GetChild(i).name))}; animator={(anim ? anim.avatar.name : "none")}");
            foreach (var path in Directory.GetFiles(Dir, "Tick@*.fbx").OrderBy(p => p))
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
                // клип двигает кости? сравнить позицию головы и лап в начале и середине
                var head = FindDeep(go.transform, "Head");
                var footL = FindDeep(go.transform, "FHandL");
                clip.SampleAnimation(go, 0f);
                var h0 = head.position; var f0 = footL.position;
                float maxMove = 0f;
                for (int k = 1; k <= 8; k++)
                {
                    clip.SampleAnimation(go, clip.length * k / 8f);
                    maxMove = Mathf.Max(maxMove, (head.position - h0).magnitude, (footL.position - f0).magnitude);
                }
                sb.AppendLine($"clip {clip.name}: {clip.length:F3}s loop={clip.isLooping} curves={binds.Length} missingPaths={missing.Count}{(missing.Count > 0 ? " e.g. " + missing[0] : "")} maxBoneMove={maxMove:F3}m");
            }
            // где пасть в LegGrab (кадр 0) в координатах модели Unity
            var grab = Clip("LegGrab");
            grab.SampleAnimation(go, 0f);
            var mL = FindDeep(go.transform, "MandL");
            var mR = FindDeep(go.transform, "MandR");
            sb.AppendLine("path MandL: " + AnimationUtility.CalculateTransformPath(mL, go.transform));
            sb.AppendLine($"LegGrab f0: MandL={mL.position} MandR={mR.position} (кости жвал, начало)");
        }
        finally { Object.DestroyImmediate(go); }

        foreach (var r in prefab.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            sb.AppendLine($"renderer {r.name}: tris={r.sharedMesh.triangles.Length / 3} verts={r.sharedMesh.vertexCount} bones={r.bones.Length} mats={string.Join("/", r.sharedMaterials.Select(m => m ? m.name : "null"))} bounds={r.sharedMesh.bounds.size}");
        return sb.ToString();
    }

    // Снимок для масштаба: робот, Клещ в Idle рядом, Клещ в LegGrab на голени робота, Клещ в Leap.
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
            robot.transform.SetPositionAndRotation(Vector3.zero, Quaternion.Euler(0, 200, 0));
            var robotIdle = AssetDatabase.LoadAllAssetsAtPath("Assets/MyAssets/StationRobotV2/Animations/StationRobotV2@Idle.fbx")
                .OfType<AnimationClip>().FirstOrDefault(c => !c.name.StartsWith("__preview"));
            if (robotIdle) robotIdle.SampleAnimation(robot, 0);
            robot.transform.SetPositionAndRotation(Vector3.zero, Quaternion.Euler(0, 200, 0));
            var ra = robot.GetComponent<Animator>();
            Transform knee = ra && ra.isHuman ? ra.GetBoneTransform(HumanBodyBones.RightLowerLeg) : null;
            Transform foot = ra && ra.isHuman ? ra.GetBoneTransform(HumanBodyBones.RightFoot) : null;
            var head = ra && ra.isHuman ? ra.GetBoneTransform(HumanBodyBones.Head) : null;
            if (knee && foot) sb.AppendLine($"robot shin: knee y={knee.position.y:F2} ankle y={foot.position.y:F2}; head y={(head ? head.position.y : 0):F2}");

            // Клещ на голени: ось голени = середина колено-лодыжка, корень на 0.325 м от оси, смотрит на неё
            var tGrab = Spawn(Model);
            var shin = knee && foot ? (knee.position + foot.position) * 0.5f : new Vector3(0.1f, 0.3f, 0);
            var shinXZ = new Vector3(shin.x, 0, shin.z);
            var away = Quaternion.Euler(0, 200, 0) * Vector3.forward;          // со стороны лица робота
            away = Quaternion.Euler(0, -80, 0) * away;
            var rootPos = shinXZ + away * 0.325f;
            Clip("LegGrab").SampleAnimation(tGrab, 0.2f);
            tGrab.transform.SetPositionAndRotation(rootPos, Quaternion.LookRotation(-away, Vector3.up));

            var tIdle = Spawn(Model);
            Clip("Idle").SampleAnimation(tIdle, 0.3f);
            tIdle.transform.SetPositionAndRotation(new Vector3(1.25f, 0, -0.6f), Quaternion.Euler(0, 215, 0));
            var tBite = Spawn(Model);
            Clip("Crouch").SampleAnimation(tBite, 0.46f);
            tBite.transform.SetPositionAndRotation(new Vector3(-1.3f, 0, -0.4f), Quaternion.Euler(0, 140, 0));

            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(floor, scene);
            floor.transform.localScale = Vector3.one * 2;
            floor.GetComponent<Renderer>().sharedMaterial = new Material(Shader.Find("Universal Render Pipeline/Lit")) { color = new Color(0.18f, 0.18f, 0.19f) };
            var lg = new GameObject("Sun"); UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(lg, scene);
            var l = lg.AddComponent<Light>(); l.type = LightType.Directional; l.intensity = 1.6f;
            lg.transform.rotation = Quaternion.Euler(40, 150, 0);
            var lg2 = new GameObject("Fill"); UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(lg2, scene);
            var l2 = lg2.AddComponent<Light>(); l2.type = LightType.Directional; l2.intensity = 0.6f;
            lg2.transform.rotation = Quaternion.Euler(20, -40, 0);

            var cg = new GameObject("Cam"); UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(cg, scene);
            var cam = cg.AddComponent<Camera>();
            cam.scene = scene;
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.1f, 0.1f, 0.11f);
            cam.fieldOfView = 34;
            cg.transform.position = new Vector3(0.1f, 1.25f, -4.6f);
            cg.transform.LookAt(new Vector3(0.0f, 0.65f, 0));
            var rt = new RenderTexture(1600, 900, 24);
            cam.targetTexture = rt;
            cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(1600, 900, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, 1600, 900), 0, 0);
            tex.Apply();
            RenderTexture.active = null;
            var outp = Path.GetFullPath("ArtSource/Enemies/renders_tick/unity_scale.png");
            File.WriteAllBytes(outp, tex.EncodeToPNG());
            // крупный план захвата
            cg.transform.position = shin + away * 1.0f + Vector3.Cross(Vector3.up, away) * 0.9f + Vector3.up * 0.25f;
            cg.transform.LookAt(shin + Vector3.up * 0.05f);
            cam.fieldOfView = 40;
            cam.Render();
            RenderTexture.active = rt;
            tex.ReadPixels(new Rect(0, 0, 1600, 900), 0, 0);
            tex.Apply();
            RenderTexture.active = null;
            var outp2 = Path.GetFullPath("ArtSource/Enemies/renders_tick/unity_grab.png");
            File.WriteAllBytes(outp2, tex.EncodeToPNG());
            var b = tIdle.GetComponentInChildren<SkinnedMeshRenderer>();
            sb.AppendLine($"saved {outp}, {outp2}; tick idle bounds={b.bounds.size} top y={b.bounds.max.y:F2}");
            return sb.ToString();
        }
        finally { EditorSceneManager.ClosePreviewScene(scene); }
    }

    static Transform FindDeep(Transform t, string n) =>
        t.GetComponentsInChildren<Transform>(true).First(x => x.name == n);

    static AnimationClip Clip(string n) =>
        AssetDatabase.LoadAllAssetsAtPath(Dir + "Tick@" + n + ".fbx").OfType<AnimationClip>().First(c => !c.name.StartsWith("__preview"));
}
