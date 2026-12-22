using UnityEngine;
using UnityEngine.InputSystem;

public enum LimbKind
{
    Arm,
    Leg
}

// Найденная рука или нога (может быть с модификацией).
// Если у робота такой конечности не хватает, она ставится сама:
// на активную сторону, а если там своя цела — на свободное место.
// Если обе на месте, по F она заменяет конечность активной стороны,
// а старая падает на пол вместо подобранной.
[RequireComponent(typeof(Collider))]
public class LimbPickup : MonoBehaviour
{
    [SerializeField] private LimbKind kind = LimbKind.Arm;
    [SerializeField] private LimbMod mod = LimbMod.None;
    [Range(1f, 100f)][SerializeField] private float limbHealth = 100f;

    [Header("Вид")]
    [SerializeField] private Transform visual;

    [Header("Пульсирующее свечение")]
    [SerializeField] private Color glowColor = new Color(0.45f, 0.8f, 1f);
    [SerializeField] private float glowMin = 0.05f;
    [SerializeField] private float glowMax = 0.6f;
    [SerializeField] private float pulseSpeed = 2f;
    [SerializeField] private float lightRange = 1.6f;
    [SerializeField] private float lightMaxIntensity = 1.2f;

    private static readonly int EmissionColorId = Shader.PropertyToID("_EmissionColor");

    private PlayerHealth player;
    private RobotCombat combat;
    private Material[] glowMaterials;
    private Light glowLight;
    private float pulseOffset;

    // Комната, где лежит подбор: когда она скрыта, подбор со светом тоже гаснет.
    private RoomArea room;
    private Renderer[] renderers;
    private float shown = 1f;
    private bool shownInitialized;

    public LimbKind Kind => kind;
    public LimbMod Mod => mod;
    public float LimbHealth => limbHealth;

    private void Awake()
    {
        GetComponent<Collider>().isTrigger = true;
        SetupGlow();
        renderers = (visual != null ? visual : transform).GetComponentsInChildren<Renderer>();
    }

    private void Start()
    {
        room = GetComponentInParent<RoomArea>();
        if (room != null)
            return;

        foreach (RoomArea area in FindObjectsByType<RoomArea>(FindObjectsSortMode.None))
        {
            if (area.Contains(transform.position))
            {
                room = area;
                break;
            }
        }
    }

    // Плавно гаснет и появляется вместе с комнатой (так же быстро, как стены).
    private void UpdateRoomVisibility()
    {
        float target = room == null || room.IsVisible ? 1f : 0f;

        // В первом кадре без перехода: подбор сразу в нужном состоянии.
        if (!shownInitialized)
        {
            shownInitialized = true;
            shown = target;
        }
        else
        {
            shown = Mathf.MoveTowards(shown, target, Time.deltaTime / RoomVisibility.FadeTime);
        }

        bool visibleNow = shown > 0.5f;
        foreach (Renderer r in renderers)
        {
            if (r != null && r.enabled != visibleNow)
                r.enabled = visibleNow;
        }
        if (glowLight != null)
            glowLight.enabled = shown > 0.001f;
    }

    // Материалы модели общие с роботом, поэтому свечение включается
    // только на копиях у этого подбора. Плюс слабый свет на полу вокруг.
    private void SetupGlow()
    {
        // Разные подборы пульсируют не в такт.
        pulseOffset = Random.value * Mathf.PI * 2f;

        Transform root = visual != null ? visual : transform;
        var materials = new System.Collections.Generic.List<Material>();
        foreach (Renderer r in root.GetComponentsInChildren<Renderer>())
        {
            foreach (Material m in r.materials)
            {
                if (!m.HasProperty(EmissionColorId))
                    continue;
                m.EnableKeyword("_EMISSION");
                m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
                materials.Add(m);
            }
        }
        glowMaterials = materials.ToArray();

        var lightObject = new GameObject("PickupGlow");
        lightObject.transform.SetParent(root, false);
        lightObject.transform.localPosition = Vector3.up * 0.2f;
        glowLight = lightObject.AddComponent<Light>();
        glowLight.type = LightType.Point;
        glowLight.color = glowColor;
        glowLight.range = lightRange;
        glowLight.shadows = LightShadows.None;
        glowLight.renderMode = LightRenderMode.Auto;
    }

    private void UpdateGlow()
    {
        float t = Mathf.Sin(Time.time * pulseSpeed + pulseOffset) * 0.5f + 0.5f;

        Color emission = glowColor * Mathf.Lerp(glowMin, glowMax, t) * shown;
        foreach (Material m in glowMaterials)
            m.SetColor(EmissionColorId, emission);

        if (glowLight != null)
            glowLight.intensity = lightMaxIntensity * t * shown;
    }

    private void OnDestroy()
    {
        if (glowMaterials == null)
            return;
        foreach (Material m in glowMaterials)
            Destroy(m);
    }

    private void Update()
    {
        UpdateRoomVisibility();
        UpdateGlow();

        if (player == null || Time.timeScale == 0f)
            return;

        if (player.IsDead)
            return;

        BodyPart target = ActivePart();
        LevelMessages.Show(GameControls.KeyName(GameAction.Interact) + " — заменить " +
            PartNameAccusative(target) + " на найденную" + ModName(mod), 0.25f);

        if (GameControls.Pressed(GameAction.Interact))
            Swap(target);
    }

    private void OnTriggerEnter(Collider other)
    {
        if (!other.CompareTag("Player"))
            return;

        PlayerHealth health = other.GetComponent<PlayerHealth>();
        if (health == null || health.IsDead)
            return;

        combat = other.GetComponent<RobotCombat>();

        // Не хватает такой конечности — встаёт сама.
        if (TryAutoAttach(health))
            return;

        player = health;
    }

    private void OnTriggerExit(Collider other)
    {
        if (player != null && other.gameObject == player.gameObject)
            player = null;
    }

    private RobotCombat.Side ActiveSide => combat != null ? combat.ActiveSide : RobotCombat.Side.Right;

    private BodyPart PartFor(RobotCombat.Side side)
    {
        if (kind == LimbKind.Arm)
            return side == RobotCombat.Side.Right ? BodyPart.RightArm : BodyPart.LeftArm;
        return side == RobotCombat.Side.Right ? BodyPart.RightLeg : BodyPart.LeftLeg;
    }

    private BodyPart ActivePart() => PartFor(ActiveSide);

    private bool TryAutoAttach(PlayerHealth health)
    {
        RobotCombat.Side active = ActiveSide;
        RobotCombat.Side other = active == RobotCombat.Side.Right ? RobotCombat.Side.Left : RobotCombat.Side.Right;

        BodyPart slot;
        if (!health.HasPart(PartFor(active)))
            slot = PartFor(active);
        else if (!health.HasPart(PartFor(other)))
            slot = PartFor(other);
        else
            return false;

        health.AttachLimb(slot, limbHealth, mod);
        GameSounds.Play(SoundType.Pickup);
        LevelMessages.Show("Установлена " + PartName(slot) + ModName(mod), 2.5f);
        Destroy(gameObject);
        return true;
    }

    // Замена: найденная встаёт на активную сторону,
    // а снятая остаётся лежать здесь же с её здоровьем и модификацией.
    private void Swap(BodyPart target)
    {
        float oldHealth = player.GetHealth(target);
        LimbMod oldMod = player.GetMod(target);

        player.AttachLimb(target, limbHealth, mod);
        GameSounds.Play(SoundType.Pickup);
        LevelMessages.Show("Установлена " + PartName(target) + ModName(mod), 2.5f);

        // На полу должна лежать модель снятой конечности, а не найденной:
        // ставим на это место префаб под её модификацию.
        LimbPickupCatalog catalog = LimbPickupCatalog.Instance;
        LimbPickup prefab = catalog != null ? catalog.Find(kind, oldMod) : null;

        if (prefab != null)
        {
            LimbPickup dropped = Instantiate(prefab, transform.position, transform.rotation, transform.parent);
            dropped.limbHealth = oldHealth;
            Destroy(gameObject);
            return;
        }

        Debug.LogWarning($"LimbPickupCatalog: нет префаба для {kind} / {oldMod}, модель на полу не сменится.", this);
        limbHealth = oldHealth;
        mod = oldMod;
    }

    private static string PartName(BodyPart part)
    {
        switch (part)
        {
            case BodyPart.LeftArm: return "левая рука";
            case BodyPart.RightArm: return "правая рука";
            case BodyPart.LeftLeg: return "левая нога";
            case BodyPart.RightLeg: return "правая нога";
            default: return part.ToString();
        }
    }

    private static string PartNameAccusative(BodyPart part)
    {
        switch (part)
        {
            case BodyPart.LeftArm: return "левую руку";
            case BodyPart.RightArm: return "правую руку";
            case BodyPart.LeftLeg: return "левую ногу";
            case BodyPart.RightLeg: return "правую ногу";
            default: return part.ToString();
        }
    }

    private static string ModName(LimbMod mod)
    {
        switch (mod)
        {
            case LimbMod.Hammer: return " (молот)";
            case LimbMod.Saw: return " (пила)";
            case LimbMod.Explosive: return " (взрывная)";
            default: return "";
        }
    }
}
