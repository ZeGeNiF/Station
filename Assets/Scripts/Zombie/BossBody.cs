using System;
using UnityEngine;

public enum BossZoneType
{
    BigArm,
    ThinArm,
    Chest,
    Back,
    Legs,
    Head,
    Body
}

// Зоны тела Регулятора. В первой фазе броня (массивная рука, спина)
// гасит урон, сломать её нельзя. Во второй фазе она слетает сама,
// и урон по всем частям становится одинаковым.
[RequireComponent(typeof(ZombieHealth))]
public class BossBody : MonoBehaviour
{
    [Serializable]
    public class Part
    {
        public BossZoneType zone;
        [Tooltip("Множитель урона по зоне в первой фазе.")]
        public float multiplier = 1f;
        [Tooltip("Пластины брони, которые слетают во второй фазе.")]
        public Renderer[] plates;
    }

    [SerializeField] private Part[] parts =
    {
        new Part { zone = BossZoneType.BigArm, multiplier = 0.4f },
        new Part { zone = BossZoneType.ThinArm, multiplier = 1f },
        new Part { zone = BossZoneType.Chest, multiplier = 1f },
        new Part { zone = BossZoneType.Back, multiplier = 0.4f },
        new Part { zone = BossZoneType.Legs, multiplier = 0.8f },
        new Part { zone = BossZoneType.Head, multiplier = 1f },
        new Part { zone = BossZoneType.Body, multiplier = 0.7f },
    };

    [Tooltip("Сколько урона проходит сквозь броню (пока она не слетела).")]
    [SerializeField] private float armorMultiplier = 0.1f;
    [Tooltip("Сколько урона проходит сквозь броню от молота.")]
    [SerializeField] private float hammerArmorMultiplier = 0.4f;

    [Tooltip("Множитель по груди, пока босс открыт (кулак в полу, оглушён). Только в первой фазе.")]
    [SerializeField] private float openChestMultiplier = 1.5f;

    [Header("Слабое место")]
    [SerializeField] private string tissueMaterial = "REG_Tissue";
    [SerializeField] private Color tissueGlow = new Color(1f, 0.45f, 0.1f);
    [SerializeField] private float glowCalm = 0.6f;
    [SerializeField] private float glowOpen = 3f;

    private ZombieHealth health;
    private RegulatorAttacks attacks;
    private BossZone[] zones;
    private Material tissue;
    private bool armorLost;

    // Последний удар: какая зона и сколько дошло (для проверки и подсказок).
    public BossZoneType LastZone { get; private set; }
    public float LastDealt { get; private set; }
    public bool ArmorLost => armorLost;

    private void Awake()
    {
        health = GetComponent<ZombieHealth>();
        attacks = GetComponent<RegulatorAttacks>();
        zones = GetComponentsInChildren<BossZone>(true);

        foreach (Renderer r in GetComponentsInChildren<Renderer>(true))
        {
            foreach (Material m in r.materials)
            {
                if (m.name.StartsWith(tissueMaterial))
                {
                    tissue = m;
                    tissue.EnableKeyword("_EMISSION");
                }
            }
        }
    }

    public Part Get(BossZoneType zone) => Array.Find(parts, p => p.zone == zone);

    // Ближайшая к точке удара зона.
    public BossZoneType ZoneAt(Vector3 point)
    {
        BossZoneType best = BossZoneType.Legs;
        float bestDistance = float.MaxValue;
        foreach (BossZone z in zones)
        {
            if (z == null || !z.isActiveAndEnabled)
                continue;
            float d = (z.Collider.ClosestPoint(point) - point).sqrMagnitude;
            if (d < bestDistance)
            {
                bestDistance = d;
                best = z.zone;
            }
        }
        return best;
    }

    // Удар робота: возвращает урон, который дойдёт до здоровья босса.
    // Броня: часть с пластинами, пока они не слетели во второй фазе.
    public bool IsArmored(BossZoneType zone)
    {
        Part part = Get(zone);
        return !armorLost && part != null && part.plates != null && part.plates.Length > 0;
    }

    // Место под звук удара по броне.
    public void PlayArmorHit(Vector3 point)
    {
        GameSounds.PlayAt(SoundType.ArmorHit, point);
    }

    public float ApplyHit(float damage, Vector3 point, LimbMod mod = LimbMod.None)
    {
        BossZoneType zone = ZoneAt(point);
        Part part = Get(zone);

        float k = 1f;
        if (IsArmored(zone))
        {
            // Пила сквозь броню не проходит вовсе, молот — лучше обычного удара.
            k = mod == LimbMod.Saw ? 0f : mod == LimbMod.Hammer ? hammerArmorMultiplier : armorMultiplier;
            PlayArmorHit(point);
        }
        else if (!armorLost && part != null)
        {
            k = part.multiplier;
            if (zone == BossZoneType.Chest && attacks != null && attacks.IsOpen)
                k = openChestMultiplier;
        }

        LastZone = zone;
        LastDealt = damage * k;
        return LastDealt;
    }

    // Вторая фаза: броня слетает разом, урон по всем частям одинаковый.
    public void ShedArmor()
    {
        armorLost = true;
        bool dropped = false;
        foreach (Part part in parts)
        {
            if (part.plates == null)
                continue;
            foreach (Renderer plate in part.plates)
            {
                if (plate != null && plate.gameObject.activeInHierarchy)
                {
                    DropPlate(plate);
                    dropped = true;
                }
            }
        }
        if (dropped)
            GameSounds.PlayAt(SoundType.Explosion, transform.position + Vector3.up * 1.5f);
    }

    // Пластина отваливается и падает на пол.
    private static void DropPlate(Renderer plate)
    {
        GameObject debris = Instantiate(plate.gameObject, plate.transform.position, plate.transform.rotation);
        debris.transform.localScale = plate.transform.lossyScale;
        foreach (Transform child in debris.transform)
            Destroy(child.gameObject);
        debris.AddComponent<BoxCollider>();
        var body = debris.AddComponent<Rigidbody>();
        body.mass = 20f;
        body.AddForce((Vector3.up * 2f + UnityEngine.Random.insideUnitSphere) * 3f, ForceMode.VelocityChange);
        body.AddTorque(UnityEngine.Random.insideUnitSphere * 5f, ForceMode.VelocityChange);
        Destroy(debris, 8f);

        plate.gameObject.SetActive(false);
    }

    private void Update()
    {
        if (tissue == null)
            return;

        if (health.IsDead)
        {
            tissue.SetColor("_EmissionColor", Color.black);
            return;
        }

        bool open = attacks != null && attacks.IsOpen;
        float speed = open ? 9f : 2.5f;
        float strength = (open ? glowOpen : glowCalm) * (0.75f + 0.25f * Mathf.Sin(Time.time * speed));
        tissue.SetColor("_EmissionColor", tissueGlow * strength);
    }
}
