using System;
using System.Collections.Generic;
using UnityEngine;

// Внешний вид модификаций на роботе. Молот встаёт вместо кисти или стопы:
// кисть (стопа) сжимается в точку, а ударная часть крепится к предплечью
// (голени) там, где была кисть, и двигается вместе с ним.
[RequireComponent(typeof(PlayerHealth))]
public class LimbModVisuals : MonoBehaviour
{
    [Serializable]
    public class Mount
    {
        public BodyPart part;
        [Tooltip("Кость, к которой крепится модификация (предплечье или голень).")]
        public Transform parent;
        [Tooltip("Кость, которая прячется под модификацией (кисть или стопа).")]
        public Transform hidden;
        public Vector3 localPosition;
        public Quaternion localRotation = Quaternion.identity;
        public Vector3 localScale = Vector3.one;
    }

    [Header("Модели")]
    [SerializeField] private GameObject hammerArm;
    [SerializeField] private GameObject hammerLeg;
    [SerializeField] private GameObject sawArm;
    [Tooltip("Пила на ноге — накладка на голень и стопу, сама стопа остаётся видна.")]
    [SerializeField] private GameObject sawLeg;
    [Tooltip("Взрывная заменяет конечность целиком: внутри части Upper, Lower и End.")]
    [SerializeField] private GameObject explosiveArm;
    [SerializeField] private GameObject explosiveLeg;

    [Header("Вращение диска пилы")]
    [Tooltip("Имя объекта диска внутри модели пилы.")]
    [SerializeField] private string sawBladeName = "SawBlade";
    [SerializeField] private Vector3 sawBladeAxis = Vector3.right;
    [SerializeField] private float sawIdleSpeed = 360f;
    [SerializeField] private float sawCutSpeed = 1800f;

    [Header("Точки крепления (заполняются настройкой)")]
    [SerializeField] private Mount[] mounts;

    private PlayerHealth health;
    private RobotCombat combat;
    private readonly Dictionary<BodyPart, Transform> sawBlades = new();
    private readonly Dictionary<BodyPart, GameObject> attached = new();
    private readonly Dictionary<BodyPart, List<GameObject>> pieces = new();
    private readonly Dictionary<BodyPart, Renderer[]> ownMeshes = new();
    private readonly List<Material> ownMaterials = new();
    private static readonly int EmissionColorId = Shader.PropertyToID("_EmissionColor");

    private void Awake()
    {
        health = GetComponent<PlayerHealth>();
        combat = GetComponent<RobotCombat>();
    }

    private void Update()
    {
        foreach (var pair in sawBlades)
        {
            if (pair.Value == null)
                continue;
            bool cutting = combat != null && combat.IsSawing && combat.SawingPart == pair.Key;
            float speed = cutting ? sawCutSpeed : sawIdleSpeed;
            pair.Value.Rotate(sawBladeAxis, speed * Time.deltaTime, Space.Self);
        }
    }

    private void OnEnable()
    {
        health.LimbAttached += Refresh;
        health.PartLost += Refresh;
    }

    private void OnDisable()
    {
        health.LimbAttached -= Refresh;
        health.PartLost -= Refresh;
    }

    private void Start()
    {
        foreach (Mount mount in mounts)
            Refresh(mount.part);
    }

    private void Refresh(BodyPart part)
    {
        Mount mount = Array.Find(mounts, m => m.part == part);
        if (mount == null || mount.parent == null)
            return;

        if (attached.TryGetValue(part, out GameObject old) && old != null)
            Destroy(old);
        attached.Remove(part);
        RemovePieces(part);
        sawBlades.Remove(part);

        LimbMod mod = health.HasPart(part) ? health.GetMod(part) : LimbMod.None;

        // Взрывная заменяет конечность целиком: свои меши прячутся,
        // а части модели висят на костях плеча (бедра), предплечья (голени) и кисти (стопы).
        bool whole = mod == LimbMod.Explosive && (IsArm(part) ? explosiveArm : explosiveLeg) != null;
        SetOwnMeshesVisible(part, health.HasPart(part) && !whole);
        if (whole)
        {
            if (mount.hidden != null)
                mount.hidden.localScale = Vector3.one;
            AttachPieces(part, IsArm(part) ? explosiveArm : explosiveLeg);
            return;
        }

        GameObject prefab = PrefabFor(part, mod);

        // Кисть или стопа прячется под модификацией, кроме пилы на ноге:
        // её лезвия идут поверх голени и стопы.
        bool keepsBone = mod == LimbMod.Saw && !IsArm(part);
        if (mount.hidden != null)
            mount.hidden.localScale = prefab != null && !keepsBone ? Vector3.one * 0.001f : Vector3.one;

        if (prefab == null)
            return;

        GameObject instance = Instantiate(prefab, mount.parent);
        instance.name = mod + "_" + part;
        instance.transform.localPosition = mount.localPosition;
        instance.transform.localRotation = mount.localRotation;
        instance.transform.localScale = mount.localScale;
        attached[part] = instance;

        if (mod == LimbMod.Saw)
        {
            Transform blade = FindChild(instance.transform, sawBladeName);
            if (blade != null)
                sawBlades[part] = blade;
        }
    }

    private static bool IsArm(BodyPart part) => part == BodyPart.LeftArm || part == BodyPart.RightArm;
    private static bool IsRight(BodyPart part) => part == BodyPart.RightArm || part == BodyPart.RightLeg;

    // Части цельной модификации и кости, на которые они встают.
    private static readonly string[] PieceNames = { "Upper", "Lower", "End" };

    private HumanBodyBones[] BonesFor(BodyPart part)
    {
        switch (part)
        {
            case BodyPart.LeftArm: return new[] { HumanBodyBones.LeftUpperArm, HumanBodyBones.LeftLowerArm, HumanBodyBones.LeftHand };
            case BodyPart.RightArm: return new[] { HumanBodyBones.RightUpperArm, HumanBodyBones.RightLowerArm, HumanBodyBones.RightHand };
            case BodyPart.LeftLeg: return new[] { HumanBodyBones.LeftUpperLeg, HumanBodyBones.LeftLowerLeg, HumanBodyBones.LeftFoot };
            default: return new[] { HumanBodyBones.RightUpperLeg, HumanBodyBones.RightLowerLeg, HumanBodyBones.RightFoot };
        }
    }

    private void AttachPieces(BodyPart part, GameObject model)
    {
        Animator animator = GetComponent<Animator>();
        HumanBodyBones[] bones = BonesFor(part);
        var list = new List<GameObject>();

        for (int i = 0; i < PieceNames.Length; i++)
        {
            Transform source = model.transform.Find(PieceNames[i]);
            Transform bone = animator != null && animator.isHuman ? animator.GetBoneTransform(bones[i]) : null;
            if (source == null || bone == null)
                continue;

            GameObject piece = Instantiate(source.gameObject, bone);
            piece.name = "Explosive_" + PieceNames[i] + "_" + part;
            piece.transform.localPosition = Vector3.zero;
            piece.transform.localRotation = Quaternion.identity;
            // Модель сделана на левые кости, у правых ось X зеркальная.
            piece.transform.localScale = IsRight(part) ? new Vector3(-1f, 1f, 1f) : Vector3.one;

            // Свечение прорезей включается только на копии материала этой части.
            foreach (Renderer r in piece.GetComponentsInChildren<Renderer>())
            {
                Material[] mats = r.materials;
                foreach (Material m in mats)
                {
                    if (m.name.StartsWith("EX_Vents"))
                    {
                        m.EnableKeyword("_EMISSION");
                        m.SetColor(EmissionColorId, Color.black);
                    }
                }
                ownMaterials.AddRange(mats);
            }
            list.Add(piece);
        }

        pieces[part] = list;
    }

    private void RemovePieces(BodyPart part)
    {
        if (!pieces.TryGetValue(part, out List<GameObject> list))
            return;

        foreach (GameObject piece in list)
        {
            if (piece == null)
                continue;
            foreach (Renderer r in piece.GetComponentsInChildren<Renderer>())
            {
                foreach (Material m in r.sharedMaterials)
                {
                    if (ownMaterials.Remove(m))
                        Destroy(m);
                }
            }
            Destroy(piece);
        }
        pieces.Remove(part);
    }

    private void SetOwnMeshesVisible(BodyPart part, bool visible)
    {
        if (!ownMeshes.TryGetValue(part, out Renderer[] renderers))
        {
            string side = IsRight(part) ? "_R" : "_L";
            string upper = (IsArm(part) ? "Part_UpperArm" : "Part_UpperLeg") + side;
            string lower = (IsArm(part) ? "Part_LowerArm" : "Part_LowerLeg") + side;
            var found = new List<Renderer>();
            foreach (Renderer r in GetComponentsInChildren<Renderer>(true))
            {
                if (r.name == upper || r.name == lower)
                    found.Add(r);
            }
            renderers = found.ToArray();
            ownMeshes[part] = renderers;
        }

        foreach (Renderer r in renderers)
            r.enabled = visible;
    }

    // Все видимые детали модификации конечности (для окраски нагревом).
    public List<Renderer> GetModRenderers(BodyPart part)
    {
        var result = new List<Renderer>();
        if (pieces.TryGetValue(part, out List<GameObject> list))
        {
            foreach (GameObject piece in list)
            {
                if (piece != null)
                    result.AddRange(piece.GetComponentsInChildren<Renderer>());
            }
        }
        if (attached.TryGetValue(part, out GameObject go) && go != null)
            result.AddRange(go.GetComponentsInChildren<Renderer>());
        return result;
    }

    private static Transform FindChild(Transform root, string name)
    {
        foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
        {
            if (t.name == name)
                return t;
        }
        return null;
    }

    private GameObject PrefabFor(BodyPart part, LimbMod mod)
    {
        bool arm = IsArm(part);

        switch (mod)
        {
            case LimbMod.Hammer: return arm ? hammerArm : hammerLeg;
            case LimbMod.Saw: return arm ? sawArm : sawLeg;
            default: return null;
        }
    }

    // Мировая точка ударной части молота: туда бьёт удар этой конечностью.
    public Transform GetModTransform(BodyPart part) =>
        attached.TryGetValue(part, out GameObject go) && go != null ? go.transform : null;
}
