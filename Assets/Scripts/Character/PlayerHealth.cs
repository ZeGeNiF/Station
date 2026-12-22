using System;
using UnityEngine;
using UnityEngine.UI;

// Части тела робота. Голова не отрывается, торс на нуле — смерть,
// рука или нога на нуле пропадает с модели.
public enum BodyPart
{
    Head,
    Torso,
    LeftArm,
    RightArm,
    LeftLeg,
    RightLeg
}

// Модификация, которой оснащена конечность. Отдельно модификации
// не подбираются: найденная рука или нога уже может быть с ней.
public enum LimbMod
{
    None,
    Hammer,
    Saw,
    Explosive
}

public class PlayerHealth : MonoBehaviour
{
    public const int PartCount = 6;
    public const float MaxPartHealth = 100f;

    [Header("Здоровье частей тела")]
    [SerializeField] private float headHealth = 100f;
    [SerializeField] private float torsoHealth = 100f;
    [SerializeField] private float leftArmHealth = 100f;
    [SerializeField] private float rightArmHealth = 100f;
    [SerializeField] private float leftLegHealth = 100f;
    [SerializeField] private float rightLegHealth = 100f;

    [Header("Здоровье частей тела")]
    [SerializeField] private Image headImage;
    [SerializeField] private Image torsoImage;
    [SerializeField] private Image leftArmImage;
    [SerializeField] private Image rightArmImage;
    [SerializeField] private Image leftLegImage;
    [SerializeField] private Image rightLegImage;

    [Header("Цвета здоровья")]
    [SerializeField] private Color healthyColor = Color.white;

    [Range(0f, 1f)]
    [SerializeField] private float hudAlpha = 0.7f;

    [SerializeField] private Color damagedColor = Color.red;

    [Tooltip("Цвет части на HUD, когда её уже нет.")]
    [SerializeField] private Color lostColor = new Color(0.15f, 0.15f, 0.15f, 0.25f);

    private readonly float[] health = new float[PartCount];
    private readonly bool[] lost = new bool[PartCount];
    private readonly LimbMod[] mods = new LimbMod[PartCount];

    // Меши каждой конечности: плечо/бедро и предплечье/голень.
    private static readonly string[][] LimbMeshNames =
    {
        null,
        null,
        new[] { "Part_UpperArm_L", "Part_LowerArm_L" },
        new[] { "Part_UpperArm_R", "Part_LowerArm_R" },
        new[] { "Part_UpperLeg_L", "Part_LowerLeg_L" },
        new[] { "Part_UpperLeg_R", "Part_LowerLeg_R" }
    };

    private Renderer[][] limbRenderers;
    private BodyHitbox[] hitboxes;
    private PlayerBlock block;
    private PlayerDodge dodge;
    private PlayerKnockdown knockdown;

    private GameOverManager gameOverManager;
    private bool isDead = false;
    public bool IsDead => isDead;

    // Срабатывает, когда рука или нога сломалась и пропала.
    public event Action<BodyPart> PartLost;

    // То же, но с модификацией, которая была на конечности
    // (к моменту PartLost она уже сброшена). Нужно для взрыва.
    public event Action<BodyPart, LimbMod> ModdedLimbLost;

    // Гиперброня: удары не сбивают робота (в блоке — без отталкивания и стана).
    private float hyperArmorUntil = -1f;
    public bool HasHyperArmor => Time.time < hyperArmorUntil;

    public void GrantHyperArmor(float duration)
    {
        hyperArmorUntil = Mathf.Max(hyperArmorUntil, Time.time + duration);
    }

    // Нагрев взрывной модификации от 0 до 1: это её потерянная прочность.
    public float GetHeat(BodyPart part)
    {
        int index = (int)part;
        if (lost[index] || mods[index] != LimbMod.Explosive)
            return 0f;
        return 1f - Mathf.Clamp01(health[index] / MaxPartHealth);
    }

    // Самонагрев взрывной модификации: снимает прочность без удара,
    // звука и множителей. На нуле конечность взрывается.
    public void Overheat(BodyPart part, float amount)
    {
        ApplyDamage(part, amount, true);
    }

    // Срабатывает, когда на место руки или ноги встала подобранная конечность.
    public event Action<BodyPart> LimbAttached;

    private void Awake()
    {
        health[(int)BodyPart.Head] = headHealth;
        health[(int)BodyPart.Torso] = torsoHealth;
        health[(int)BodyPart.LeftArm] = leftArmHealth;
        health[(int)BodyPart.RightArm] = rightArmHealth;
        health[(int)BodyPart.LeftLeg] = leftLegHealth;
        health[(int)BodyPart.RightLeg] = rightLegHealth;

        block = GetComponent<PlayerBlock>();
        dodge = GetComponent<PlayerDodge>();
        knockdown = GetComponent<PlayerKnockdown>();
        FindLimbRenderers();
        hitboxes = GetComponentsInChildren<BodyHitbox>(true);
    }

    private void Start()
    {
        UpdateAllColors();
        gameOverManager = FindFirstObjectByType<GameOverManager>();
    }

    private void FindLimbRenderers()
    {
        limbRenderers = new Renderer[PartCount][];
        Renderer[] all = GetComponentsInChildren<Renderer>(true);

        for (int part = 0; part < PartCount; part++)
        {
            string[] names = LimbMeshNames[part];
            if (names == null)
                continue;

            limbRenderers[part] = Array.FindAll(all,
                r => Array.IndexOf(names, r.name) >= 0);
        }
    }

    public static bool IsLimb(BodyPart part) =>
        part != BodyPart.Head && part != BodyPart.Torso;

    public float GetHealth(BodyPart part) => health[(int)part];

    // Есть ли часть на теле. Голова и торс есть всегда.
    public bool HasPart(BodyPart part) => !lost[(int)part];

    public int LegCount =>
        (HasPart(BodyPart.LeftLeg) ? 1 : 0) + (HasPart(BodyPart.RightLeg) ? 1 : 0);

    public void TakeDamage(BodyPart part, float damage)
    {
        TakeHit(part, damage, null);
    }

    // Удар от врага: если робот в блоке, он разворачивается к врагу,
    // а удар по корпусу и голове принимает рука.
    // knockback — на сколько метров сильный удар отталкивает робота в блоке.
    public void TakeDamage(BodyPart part, float damage, Vector3 attackerPosition, float knockback = 0f)
    {
        TakeHit(part, damage, attackerPosition, knockback);
    }

    // Укус вцепившегося врага: урон и лёгкое вздрагивание, которое не мешает его сбросить.
    public void TakeLightHit(BodyPart part, float damage)
    {
        TakeHit(part, damage, null, 0f, true);
    }

    private void TakeHit(BodyPart part, float damage, Vector3? attackerPosition, float knockback = 0f, bool light = false)
    {
        if (isDead || damage <= 0f || lost[(int)part])
            return;

        // Во время уклонения робот неуязвим.
        if (dodge != null && dodge.IsInvulnerable)
        {
            Debug.Log("Удар пропущен: уклонение.");
            return;
        }

        if (block != null && block.IsBlocking)
        {
            if (attackerPosition.HasValue)
                block.FaceAttacker(attackerPosition.Value);

            if (!HasHyperArmor)
                block.OnBlockedHit(attackerPosition, knockback);

            damage = block.Absorb(part, damage, out BodyPart arm, out float armDamage);
            Debug.Log("Удар в блок: " + part + " → " + damage +
                (armDamage > 0f ? ", рука " + arm + " → " + armDamage : ""));

            if (armDamage > 0f)
                ApplyDamage(arm, armDamage);
        }

        else if (knockdown != null)
        {
            // Не в блоке — робот вздрагивает, кадр на миг замирает.
            knockdown.Flinch(attackerPosition, light);
            if (!light)
                HitStop.Do(0.05f);
        }

        GameSounds.Play(SoundType.PlayerHurt);
        ApplyDamage(part, damage);
    }

    private void ApplyDamage(BodyPart part, float damage, bool raw = false)
    {
        if (isDead || damage <= 0f || lost[(int)part])
            return;

        int index = (int)part;

        // Молот прочнее обычной конечности, пила и взрывная — хрупкие.
        // Самонагрев (raw) снимает ровно столько, сколько задано.
        if (!raw)
            damage *= DamageTakenFactor(mods[index]);

        health[index] = Mathf.Max(0f, health[index] - damage);

        Debug.Log("Попадание: " + part + ". Остаток здоровья: " + health[index]);

        if (health[index] <= 0f)
        {
            if (part == BodyPart.Torso)
            {
                Die();
            }
            else if (IsLimb(part))
            {
                LoseLimb(part);
            }
        }

        SyncInspector();
        UpdatePartColor(part);
    }

    // Старый вызов по имени: имена хитбоксов вроде "LeftForeArm"
    // и "RightLowerLeg" относятся к своей руке или ноге.
    public void TakeDamage(string partName, float damage)
    {
        if (TryParsePart(partName, out BodyPart part))
            TakeDamage(part, damage);
        else
            Debug.LogWarning("Неизвестная часть тела: " + partName);
    }

    public static bool TryParsePart(string partName, out BodyPart part)
    {
        part = BodyPart.Torso;

        if (string.IsNullOrEmpty(partName))
            return false;

        if (Enum.TryParse(partName, out part))
            return true;

        bool left = partName.StartsWith("Left");
        bool right = partName.StartsWith("Right");

        if (partName.Contains("Arm"))
        {
            part = left ? BodyPart.LeftArm : BodyPart.RightArm;
            return left || right;
        }

        if (partName.Contains("Leg"))
        {
            part = left ? BodyPart.LeftLeg : BodyPart.RightLeg;
            return left || right;
        }

        return false;
    }

    private void LoseLimb(BodyPart part)
    {
        lost[(int)part] = true;
        LimbMod lostMod = mods[(int)part];
        mods[(int)part] = LimbMod.None;

        Renderer[] renderers = limbRenderers[(int)part];
        if (renderers != null)
        {
            foreach (Renderer r in renderers)
                r.enabled = false;
        }

        // По пропавшей конечности больше нельзя попасть.
        foreach (BodyHitbox hitbox in hitboxes)
        {
            if (hitbox != null && hitbox.Part == part)
                hitbox.gameObject.SetActive(false);
        }

        Debug.Log("Конечность потеряна: " + part);
        PartLost?.Invoke(part);
        ModdedLimbLost?.Invoke(part, lostMod);
    }

    private void Die()
    {
        if (isDead)
            return;

        isDead = true;
        Debug.Log("Персонаж погиб: здоровье торса закончилось.");

        if (gameOverManager != null)
            gameOverManager.ShowGameOver();
        else
            Debug.LogWarning("GameOverManager не найден в сцене.");
    }

    // Состояние корпуса от 0 до 1: среднее по всем частям тела,
    // но не выше торса, потому что от него зависит жизнь.
    public float HealthPercent
    {
        get
        {
            float sum = 0f;
            foreach (float h in health)
                sum += h;

            float average = sum / PartCount;
            return Mathf.Min(average, health[(int)BodyPart.Torso]) / MaxPartHealth;
        }
    }

    // Повреждённой считается только часть, которая есть на теле:
    // потерянную конечность аптечка не вернёт.
    public bool HasDamage
    {
        get
        {
            for (int i = 0; i < PartCount; i++)
            {
                if (!lost[i] && health[i] < MaxPartHealth)
                    return true;
            }

            return false;
        }
    }

    public bool HealAllParts()
    {
        if (isDead || !HasDamage)
            return false;

        for (int i = 0; i < PartCount; i++)
        {
            if (!lost[i])
                health[i] = MaxPartHealth;
        }

        UpdateAllColors();

        Debug.Log("Аптечка использована: здоровье всех оставшихся частей восстановлено.");

        return true;
    }

    public LimbMod GetMod(BodyPart part) => mods[(int)part];

    // Доля урона, которую получает конечность с молотом.
    public const float HammerDamageTaken = 0.6f;

    // Доля урона, которую получает конечность с пилой.
    public const float SawDamageTaken = 1.5f;

    // Доля урона, которую получает взрывная модификация.
    public const float ExplosiveDamageTaken = 1.3f;

    private static float DamageTakenFactor(LimbMod mod)
    {
        switch (mod)
        {
            case LimbMod.Hammer: return HammerDamageTaken;
            case LimbMod.Saw: return SawDamageTaken;
            case LimbMod.Explosive: return ExplosiveDamageTaken;
            default: return 1f;
        }
    }

    // Сколько ног с молотом (каждая замедляет ходьбу).
    public int HammerLegCount =>
        (mods[(int)BodyPart.LeftLeg] == LimbMod.Hammer && !lost[(int)BodyPart.LeftLeg] ? 1 : 0) +
        (mods[(int)BodyPart.RightLeg] == LimbMod.Hammer && !lost[(int)BodyPart.RightLeg] ? 1 : 0);

    // Поставить подобранную конечность на место руки или ноги.
    // Если там была своя конечность, она заменяется (её данные
    // нужно забрать раньше через GetHealth и GetMod).
    public void AttachLimb(BodyPart part, float limbHealth, LimbMod mod)
    {
        if (!IsLimb(part) || isDead)
            return;

        int index = (int)part;
        lost[index] = false;
        health[index] = Mathf.Clamp(limbHealth, 1f, MaxPartHealth);
        mods[index] = mod;

        Renderer[] renderers = limbRenderers[index];
        if (renderers != null)
        {
            foreach (Renderer r in renderers)
                r.enabled = true;
        }

        foreach (BodyHitbox hitbox in hitboxes)
        {
            if (hitbox != null && hitbox.Part == part)
                hitbox.gameObject.SetActive(true);
        }

        SyncInspector();
        UpdatePartColor(part);

        Debug.Log("Конечность установлена: " + part + " (" + mod + ", " + health[index] + ")");
        LimbAttached?.Invoke(part);
    }

    // Ремонтный набор чинит одну выбранную часть до полного здоровья.
    // Потерянную конечность он не возвращает.
    public bool HealPart(BodyPart part)
    {
        int index = (int)part;

        if (isDead || lost[index] || health[index] >= MaxPartHealth)
            return false;

        health[index] = MaxPartHealth;
        SyncInspector();
        UpdatePartColor(part);

        Debug.Log("Ремонт: " + part + " восстановлена полностью.");
        return true;
    }

    // Картинка части с HUD — её же показывает меню ремонта.
    public Sprite GetPartSprite(BodyPart part)
    {
        Image image = GetImage(part);
        return image != null ? image.sprite : null;
    }

    // Цвет части как на HUD: от красного (сломана) до белого (цела).
    public Color GetPartColor(BodyPart part, float alpha)
    {
        if (lost[(int)part])
            return new Color(lostColor.r, lostColor.g, lostColor.b, alpha * 0.5f);

        Color color = Color.Lerp(damagedColor, healthyColor,
            Mathf.Clamp01(health[(int)part] / MaxPartHealth));
        color.a = alpha;
        return color;
    }

    // Поля в инспекторе показывают текущее здоровье во время игры.
    private void SyncInspector()
    {
        headHealth = health[(int)BodyPart.Head];
        torsoHealth = health[(int)BodyPart.Torso];
        leftArmHealth = health[(int)BodyPart.LeftArm];
        rightArmHealth = health[(int)BodyPart.RightArm];
        leftLegHealth = health[(int)BodyPart.LeftLeg];
        rightLegHealth = health[(int)BodyPart.RightLeg];
    }

    private void UpdateAllColors()
    {
        SyncInspector();
        for (int i = 0; i < PartCount; i++)
            UpdatePartColor((BodyPart)i);
    }

    private Image GetImage(BodyPart part)
    {
        switch (part)
        {
            case BodyPart.Head: return headImage;
            case BodyPart.Torso: return torsoImage;
            case BodyPart.LeftArm: return leftArmImage;
            case BodyPart.RightArm: return rightArmImage;
            case BodyPart.LeftLeg: return leftLegImage;
            case BodyPart.RightLeg: return rightLegImage;
            default: return null;
        }
    }

    private void UpdatePartColor(BodyPart part)
    {
        Image targetImage = GetImage(part);

        if (targetImage == null)
            return;

        if (lost[(int)part])
        {
            targetImage.color = lostColor;
            return;
        }

        float healthPercent = Mathf.Clamp01(health[(int)part] / MaxPartHealth);
        Color partColor = Color.Lerp(damagedColor, healthyColor, healthPercent);

        partColor.a = hudAlpha;
        targetImage.color = partColor;
    }

    [ContextMenu("Тест: урон торсу 25")]
    private void TestTorseDamage()
    {
        TakeDamage(BodyPart.Torso, 25f);
    }

    [ContextMenu("Тест: сломать правую руку")]
    private void TestBreakRightArm()
    {
        TakeDamage(BodyPart.RightArm, MaxPartHealth);
    }

    [ContextMenu("Тест: сломать голову")]
    private void TestBreakHead()
    {
        TakeDamage(BodyPart.Head, MaxPartHealth);
    }

    [ContextMenu("Тест: сломать левую ногу")]
    private void TestBreakLeftLeg()
    {
        TakeDamage(BodyPart.LeftLeg, MaxPartHealth);
    }
}
