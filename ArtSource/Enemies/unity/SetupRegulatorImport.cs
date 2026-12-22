// Импорт «Регулятора» как Generic: аватар строится из Regulator.fbx, все клипы Regulator@*.fbx копируют этот аватар.
// Проверки: аватар валиден; пути кривых каждого клипа есть в иерархии модели; клип реально двигает кости;
// пластины Plate_* — отдельные MeshRenderer'ы под костями; точки (кулак, хват, когти) в Unity совпадают с замерами Blender.
// Запуск: unity command script run --file ArtSource/Enemies/unity/SetupRegulatorImport.cs --entry SetupRegulatorImport.Run
// Снимок рядом с роботом: ... --entry SetupRegulatorImport.Shot  (отдельная превью-сцена, открытые сцены не трогаются)
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

public static class SetupRegulatorImport
{
    const string Dir = "Assets/MyAssets/Enemies/Regulator/";
    const string Model = Dir + "Regulator.fbx";
    static readonly string[] Loops = { "Idle", "Walk", "Run", "Dash", "GrabHold" };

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
            foreach (var path in Directory.GetFiles(Dir, "Regulator@*.fbx").OrderBy(p => p))
            {
                var p = path.Replace('\\', '/');
                var clipName = Path.GetFileNameWithoutExtension(p).Split('@')[1];
                var ci = (ModelImporter)AssetImporter.GetAtPath(p);
                ci.animationType = ModelImporterAnimationType.Generic;
                ci.avatarSetup = ModelImporterAvatarSetup.CopyFromOther;
                ci.sourceAvatar = avatar;
                ci.motionNodeName = "";
                ci.preserveHierarchy = true;   // в клипах один корень FBX (Armature) — иначе Unity его схлопнет и пути не совпадут с моделью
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
                var animated = binds.Select(b => b.path).Distinct().Count();
                var head = FindDeep(go.transform, "Head");
                var fist = FindDeep(go.transform, "ArmBig_Fist");
                var grip = FindDeep(go.transform, "ArmThin_Grip");
                clip.SampleAnimation(go, 0f);
                var h0 = head.position; var f0 = fist.position; var g0 = grip.position;
                float maxMove = 0f;
                for (int k = 1; k <= 8; k++)
                {
                    clip.SampleAnimation(go, clip.length * k / 8f);
                    maxMove = Mathf.Max(maxMove, (head.position - h0).magnitude, (fist.position - f0).magnitude, (grip.position - g0).magnitude);
                }
                sb.AppendLine($"clip {clip.name}: {clip.length:F3}s loop={clip.isLooping} curves={binds.Length} animatedPaths={animated} missingPaths={missing.Count}{(missing.Count > 0 ? " e.g. " + missing[0] : "")} maxBoneMove={maxMove:F3}m");
            }

            // сверка с regulator_timings.md
            Clip("HeavySlam").SampleAnimation(go, 50f / 30f);
            var fp = FindDeep(go.transform, "ArmBig_Fist").position;
            sb.AppendLine($"HeavySlam f50 (кулак застрял): центр кулака {fp.ToString("F2")} (Blender: (-0.26, 0.08, 0.95))");
            Clip("GrabHold").SampleAnimation(go, 0f);
            sb.AppendLine($"GrabHold f0: ArmThin_Grip {FindDeep(go.transform, "ArmThin_Grip").position.ToString("F2")} (Blender: ≈(0.03, 1.68, 1.03))");
            Clip("GrabReach").SampleAnimation(go, 10f / 30f);
            var f3 = FindDeep(go.transform, "ArmThin_Finger2_3");
            var tip = f3.position + f3.up * (0.1f * 0.9f + 0.085f);   // длина кости ≈0.09 + коготь 0.085 (оценка)
            sb.AppendLine($"GrabReach f10: кончик среднего когтя ≈ {tip.ToString("F2")}, по горизонтали {new Vector2(tip.x, tip.z).magnitude:F2} м (Blender: 3.11)");
            var lower = FindDeep(go.transform, "ArmThin_Lower");
            sb.AppendLine($"GrabReach f10: ArmThin_Lower localPosition {lower.localPosition.ToString("F3")} (растяжение руки)");
        }
        finally { Object.DestroyImmediate(go); }

        foreach (var r in prefab.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            sb.AppendLine($"skinned {r.name}: tris={r.sharedMesh.triangles.Length / 3} verts={r.sharedMesh.vertexCount} bones={r.bones.Length} mats={string.Join("/", r.sharedMaterials.Select(m => m ? m.name : "null"))} bounds={r.sharedMesh.bounds.size}");
        int ptris = 0;
        foreach (var r in prefab.GetComponentsInChildren<MeshRenderer>(true))
        {
            var mf = r.GetComponent<MeshFilter>();
            ptris += mf.sharedMesh.triangles.Length / 3;
            sb.AppendLine($"plate {r.name}: parent={r.transform.parent.name} local={r.transform.localPosition.ToString("F3")} tris={mf.sharedMesh.triangles.Length / 3} mat={r.sharedMaterial?.name}");
        }
        sb.AppendLine($"plates total tris={ptris}");
        var tissue = AssetDatabase.LoadAllAssetsAtPath(Model).OfType<Material>().FirstOrDefault(m => m.name == "REG_Tissue");
        if (tissue) sb.AppendLine($"REG_Tissue: shader={tissue.shader.name} emissionKW={tissue.IsKeywordEnabled("_EMISSION")} _EmissionColor={(tissue.HasProperty("_EmissionColor") ? tissue.GetColor("_EmissionColor").ToString() : "-")}");
        return sb.ToString();
    }

    // Снимок для масштаба: робот; Регулятор в Idle рядом; Регулятор с застрявшим кулаком (HeavySlam); Регулятор держит (GrabHold).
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
            var rb = robot.GetComponentsInChildren<Renderer>().Select(r => r.bounds).Aggregate((a, b) => { a.Encapsulate(b); return a; });
            sb.AppendLine($"robot: top y={rb.max.y:F2}");

            var cIdle = Spawn(Model);
            Clip("Idle").SampleAnimation(cIdle, 0.4f);
            cIdle.transform.SetPositionAndRotation(new Vector3(1.6f, 0, 0.3f), Quaternion.Euler(0, 200, 0));
            var cSlam = Spawn(Model);
            Clip("HeavySlam").SampleAnimation(cSlam, 50f / 30f);
            cSlam.transform.SetPositionAndRotation(new Vector3(-2.6f, 0, 1.8f), Quaternion.Euler(0, 140, 0));
            var cHold = Spawn(Model);
            Clip("GrabHold").SampleAnimation(cHold, 0f);
            cHold.transform.SetPositionAndRotation(new Vector3(4.4f, 0, 3.4f), Quaternion.Euler(0, 215, 0));
            // второй робот в точке хвата (для наглядности высоты удержания)
            var held = Spawn("Assets/MyAssets/StationRobotV2/StationRobotV2.fbx");
            if (robotIdle) robotIdle.SampleAnimation(held, 0);
            var gp = FindDeep(cHold.transform, "ArmThin_Grip").position;
            held.transform.rotation = cHold.transform.rotation * Quaternion.Euler(0, 180, 0);
            held.transform.position = gp - Vector3.up * 1.0f;
            sb.AppendLine($"hold grip world={gp.ToString("F2")}, held robot feet y={held.transform.position.y:F2}");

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
            cg.transform.position = new Vector3(0.8f, 2.2f, -8.4f);
            cg.transform.LookAt(new Vector3(0.8f, 1.2f, 1.2f));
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
            Save("ArtSource/Enemies/renders_regulator/unity_scale.png");
            cg.transform.position = new Vector3(0.9f, 1.7f, -5.2f);
            cg.transform.LookAt(new Vector3(0.9f, 1.3f, 0.2f));
            Save("ArtSource/Enemies/renders_regulator/unity_scale_close.png");
            var b = cIdle.GetComponentInChildren<SkinnedMeshRenderer>();
            sb.AppendLine($"regulator idle bounds={b.bounds.size} top y={b.bounds.max.y:F2}");
            return sb.ToString();
        }
        finally { EditorSceneManager.ClosePreviewScene(scene); }
    }

    static Transform FindDeep(Transform t, string n) =>
        t.GetComponentsInChildren<Transform>(true).First(x => x.name == n);

    static AnimationClip Clip(string n) =>
        AssetDatabase.LoadAllAssetsAtPath(Dir + "Regulator@" + n + ".fbx").OfType<AnimationClip>().First(c => !c.name.StartsWith("__preview"));
}
