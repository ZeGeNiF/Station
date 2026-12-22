using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;

// Ближний бой робота: комбо из трёх ударов рукой (ЛКМ) и ногой (ПКМ).
// Бьёт конечность активной стороны, сторона меняется клавишей E.
// Тайминги ударов взяты из ArtSource/StationRobotV2/attack_timings.md.
public class RobotCombat : MonoBehaviour
{
    public enum Limb { Arm, Leg }
    public enum Side { Right, Left }

    [System.Serializable]
    public class Strike
    {
        public string clip;          // имя состояния в Animator без _R/_L
        public float length;         // длина клипа, с
        public float hitTime;        // момент попадания, с
        public float recoverTime;    // начало завершения: с него можно бить дальше
        public float damage;
        public float range = 0.9f;   // насколько впереди центр зоны удара
        public float radius = 0.5f;
        public float height = 1f;
    }

    [Header("Удары рукой (ЛКМ)")]
    [SerializeField] private Strike[] armStrikes =
    {
        new Strike { clip = "ArmAttack1", length = 0.533f, hitTime = 0.267f, recoverTime = 0.333f, damage = 14f, height = 1.2f },
        new Strike { clip = "ArmAttack2", length = 0.733f, hitTime = 0.367f, recoverTime = 0.433f, damage = 17f, height = 1.2f },
        new Strike { clip = "ArmAttack3", length = 1.067f, hitTime = 0.567f, recoverTime = 0.667f, damage = 28f, height = 1.0f, range = 1.5f },
    };

    [Header("Удары ногой (ПКМ)")]
    [SerializeField] private Strike[] legStrikes =
    {
        new Strike { clip = "LegAttack1", length = 0.733f, hitTime = 0.333f, recoverTime = 0.400f, damage = 18f, height = 0.7f, range = 1.5f },
        new Strike { clip = "LegAttack2", length = 0.867f, hitTime = 0.433f, recoverTime = 0.500f, damage = 22f, height = 0.8f, radius = 0.9f },
        new Strike { clip = "LegAttack3", length = 1.133f, hitTime = 0.600f, recoverTime = 0.700f, damage = 32f, height = 0.5f, range = 1.4f },
    };

    [Header("Общее")]
    [SerializeField] private LayerMask enemyLayers = ~0;
    [Tooltip("Плавность перехода в удар, с.")]
    [SerializeField] private float blendIn = 0.06f;
    [Tooltip("Плавность выхода из удара в боевую стойку, с.")]
    [SerializeField] private float blendOut = 0.2f;
    [SerializeField] private string stanceState = "CombatStance";

    [Header("Молот")]
    [Tooltip("Во сколько раз молот бьёт сильнее обычной конечности.")]
    [SerializeField] private float hammerDamage = 1.6f;
    [Tooltip("Скорость ударов молотом (1 — как обычно).")]
    [SerializeField] private float hammerSpeed = 0.75f;
    [Tooltip("Насколько шире зона удара молотом, м.")]
    [SerializeField] private float hammerExtraRadius = 0.15f;

    [Header("Пила")]
    [Tooltip("Во сколько раз пила бьёт сильнее обычной конечности.")]
    [SerializeField] private float sawDamage = 1.4f;
    [Tooltip("Насколько шире зона удара пилой (размашистые удары), м.")]
    [SerializeField] private float sawExtraRadius = 0.2f;
    [Tooltip("Урон пиления в секунду, пока кнопка удерживается.")]
    [SerializeField] private float sawDamagePerSecond = 22f;
    [Tooltip("Как часто пила наносит урон при пилении, с.")]
    [SerializeField] private float sawTickInterval = 0.2f;
    [Tooltip("Сколько можно пилить подряд, с. Потом пиление заканчивается само.")]
    [SerializeField] private float sawMaxTime = 2f;
    [Tooltip("Сколько робот стоит в позе после того, как кнопку отпустили: в это время можно продолжить комбо, с.")]
    [SerializeField] private float sawLingerTime = 0.35f;
    [Tooltip("Насколько стан переживает последний тик пилы, с.")]
    [SerializeField] private float sawStunExtra = 0.4f;

    [Header("Взрывная модификация")]
    [Tooltip("Урон холодной модификации (обычные удары слабые).")]
    [SerializeField] private float explosiveColdDamage = 0.7f;
    [Tooltip("Урон полностью раскалённой модификации.")]
    [SerializeField] private float explosiveHotDamage = 3f;
    [Tooltip("Насколько уже зона удара (удары точечные), м.")]
    [SerializeField] private float explosiveRadiusCut = 0.15f;
    [Tooltip("Сколько можно заряжать удар, с.")]
    [SerializeField] private float chargeMaxTime = 2f;
    [Tooltip("Прибавка к урону за полный заряд (сверх нагрева).")]
    [SerializeField] private float chargeBonus = 0.5f;
    [Tooltip("Сколько прочности в секунду сгорает при зарядке.")]
    [SerializeField] private float chargeHeatPerSecond = 15f;
    [Tooltip("Сколько прочности в секунду сгорает, если держать кнопку после удара.")]
    [SerializeField] private float overheatPerSecond = 25f;
    [Tooltip("За сколько секунд до попадания робот останавливается для зарядки.")]
    [SerializeField] private float chargeLead = 0.08f;
    [Tooltip("С какого заряда удар считается заряженным и отбрасывает врага, с.")]
    [SerializeField] private float chargedMinTime = 0.15f;
    [Tooltip("Сила отбрасывания при коротком и при полном заряде (1 — обычный толчок).")]
    [SerializeField] private float chargedKnockbackMin = 1.5f;
    [SerializeField] private float chargedKnockbackMax = 3.5f;

    private Animator animator;
    private PlayerAim playerAim;
    private PlayerHealth health;
    private PlayerBlock block;
    private PlayerDodge dodge;
    private PlayerGrab grab;
    private PlayerLegGrab legGrab;
    private PlayerInput playerInput;
    private InputAction moveAction;
    private Transform cameraTransform;

    private Side side = Side.Right;
    private bool attacking;
    private Limb limb;
    private int step;
    private float time;
    private bool hitDone;
    private bool queued;
    private Limb queuedLimb;
    private LimbMod strikeMod;
    private float strikeSpeed = 1f;

    private readonly HashSet<ZombieHealth> hitEnemies = new();

    // Пиление: удар пилой с зажатой кнопкой останавливается в момент попадания,
    // и пила режет всех, кто рядом с ней, держа их в стане.
    private enum SawState { None, Sawing, Linger }
    private SawState sawState;
    private float sawTime;
    private float sawTickTimer;
    private float lingerTime;
    private BodyPart sawPart;

    // Взрывная модификация: зажатая кнопка останавливает удар перед попаданием
    // и греет модификацию; удар после этого сильнее. Если держать кнопку
    // и после удара, модификация продолжает греться, пока не взорвётся.
    private enum ChargeState { None, Charging, Released, Overheating }
    private ChargeState chargeState;
    private float chargeTime;
    private float heatDebt;
    private BodyPart chargePart;

    // Удар дошёл до момента попадания (часть тела, которой били).
    public event System.Action<BodyPart> StrikeLanded;

    public bool IsAttacking => attacking;
    public bool IsCharging => chargeState == ChargeState.Charging || chargeState == ChargeState.Overheating;
    public BodyPart ChargingPart => chargePart;
    public Side ActiveSide => side;
    public bool IsSawing => sawState == SawState.Sawing;
    public BodyPart SawingPart => sawPart;

    private void Awake()
    {
        animator = GetComponent<Animator>();
        playerAim = GetComponent<PlayerAim>();
        playerInput = GetComponent<PlayerInput>();
        health = GetComponent<PlayerHealth>();
        block = GetComponent<PlayerBlock>();
        dodge = GetComponent<PlayerDodge>();
        grab = GetComponent<PlayerGrab>();
        legGrab = GetComponent<PlayerLegGrab>();
    }

    private void Start()
    {
        if (playerInput != null)
            moveAction = GameControls.Move;

        if (Camera.main != null)
            cameraTransform = Camera.main.transform;
    }

    private void Update()
    {
        // Схваченный робот не бьёт: ЛКМ и ПКМ идут на вырывание.
        if (grab != null && grab.IsGrabbed)
        {
            if (attacking)
                CancelStrike();
            return;
        }

        // Блок прерывает удар, и продолжить это комбо уже нельзя.
        if (block != null && block.IsBlocking)
        {
            if (attacking)
                CancelStrike();
            return;
        }

        // Во время уклонения бить нельзя (сам рывок уже прервал удар).
        if (dodge != null && dodge.IsDodging)
            return;

        ReadInput();

        if (attacking)
            UpdateStrike();
    }

    private void ReadInput()
    {
        if (Time.timeScale == 0f)
            return;

        // Смена стороны не прерывает текущий удар: она действует со следующего.
        switch (ControlSettings.SideMode)
        {
            case SideSwitchMode.Press:
                if (GameControls.Pressed(GameAction.SwitchSide))
                    side = side == Side.Right ? Side.Left : Side.Right;
                break;
            case SideSwitchMode.HoldLeft:
                side = GameControls.Held(GameAction.SwitchSide) ? Side.Left : Side.Right;
                break;
            case SideSwitchMode.HoldRight:
                side = GameControls.Held(GameAction.SwitchSide) ? Side.Right : Side.Left;
                break;
        }

        if (GameControls.Pressed(GameAction.ArmAttack))
            RequestAttack(Limb.Arm);
        else if (GameControls.Pressed(GameAction.LegAttack))
            RequestAttack(Limb.Leg);
    }

    // Конечность активной стороны: если её нет, удар не происходит.
    private bool CanUse(Limb requested)
    {
        // Нога, в которую вцепился Клещ, не бьёт: сбросить его можно только другой.
        if (legGrab != null && legGrab.IsHeld(PartOf(requested)))
            return false;

        return health == null || health.HasPart(PartOf(requested));
    }

    private BodyPart PartOf(Limb requested)
    {
        return requested == Limb.Arm
            ? (side == Side.Right ? BodyPart.RightArm : BodyPart.LeftArm)
            : (side == Side.Right ? BodyPart.RightLeg : BodyPart.LeftLeg);
    }

    private void RequestAttack(Limb requested)
    {
        if (health != null && health.IsDead)
            return;

        if (!attacking)
        {
            if (CanUse(requested))
                StartStrike(requested, 0);
            return;
        }

        // Пока пила режет, новые нажатия не считаются.
        if (sawState == SawState.Sawing)
            return;

        // Кнопку отпустили, робот ещё в позе — можно продолжить комбо.
        if (sawState == SawState.Linger)
        {
            if (CanUse(requested))
                StartStrike(requested, requested == limb ? (step + 1) % 3 : 0);
            return;
        }

        // Нажатие во время удара запоминается и сработает
        // в фазе завершения, а не сразу.
        queued = true;
        queuedLimb = requested;
    }

    private void UpdateStrike()
    {
        Strike strike = Current;

        if (sawState != SawState.None)
        {
            UpdateSawing(strike);
            return;
        }

        if (strikeMod == LimbMod.Explosive && UpdateCharge(strike))
            return;

        time += Time.deltaTime * strikeSpeed;

        if (!hitDone && time >= strike.hitTime)
        {
            hitDone = true;
            DealDamage(strike);

            // Пила и кнопка всё ещё зажата — робот замирает и пилит.
            if (strikeMod == LimbMod.Saw && GameControls.Held(AttackAction(limb)))
            {
                StartSawing();
                return;
            }
        }

        if (queued && time >= strike.recoverTime)
        {
            queued = false;

            // Пока шёл удар, сторону могли сменить на сломанную.
            if (!CanUse(queuedLimb))
                return;

            // Та же конечность — следующий удар комбо,
            // после третьего комбо начинается заново.
            // Другая конечность — её первый удар.
            int next = queuedLimb == limb ? (step + 1) % 3 : 0;
            StartStrike(queuedLimb, next);
            return;
        }

        if (time >= strike.length)
        {
            // Взрывная: удар закончился, а кнопку так и держат —
            // следующий удар не начинается, модификация продолжает греться.
            if (strikeMod == LimbMod.Explosive && hitDone && GameControls.Held(AttackAction(limb)))
            {
                chargeState = ChargeState.Overheating;
                animator.speed = 1f;
                animator.CrossFadeInFixedTime(stanceState, blendOut, 0);
                return;
            }
            EndStrike();
        }
    }

    private Strike Current => (limb == Limb.Arm ? armStrikes : legStrikes)[step];

    // Зарядка и перегрев взрывной модификации. true — кадр удара обработан здесь.
    private bool UpdateCharge(Strike strike)
    {
        // Модификация могла взорваться или её заменили.
        if (health != null && (!health.HasPart(chargePart) || health.GetMod(chargePart) != LimbMod.Explosive))
        {
            EndStrike();
            return true;
        }

        bool held = GameControls.Held(AttackAction(limb));

        switch (chargeState)
        {
            case ChargeState.None:
                // Кнопка ещё зажата перед самым попаданием — замираем и заряжаем.
                if (!hitDone && held && time >= strike.hitTime - chargeLead)
                {
                    chargeState = ChargeState.Charging;
                    chargeTime = 0f;
                    animator.speed = 0f;
                    return true;
                }
                return false;

            case ChargeState.Charging:
                chargeTime += Time.deltaTime;
                Heat(chargeHeatPerSecond * Time.deltaTime);

                if (!held || chargeTime >= chargeMaxTime)
                {
                    // Удар идёт дальше. Released: до конца этого удара
                    // повторной зарядки нет, но перегрев после него возможен.
                    chargeState = ChargeState.Released;
                    animator.speed = strikeSpeed;
                }
                return true;

            case ChargeState.Released:
                return false;

            case ChargeState.Overheating:
                if (!held)
                {
                    EndStrike();
                    return true;
                }
                Heat(overheatPerSecond * Time.deltaTime);
                return true;
        }

        return false;
    }

    // Самонагрев копится и списывается порциями, чтобы не дёргать здоровье каждый кадр.
    private void Heat(float amount)
    {
        heatDebt += amount;
        if (heatDebt < 1f || health == null)
            return;

        float portion = Mathf.Floor(heatDebt);
        heatDebt -= portion;
        health.Overheat(chargePart, portion);
    }

    private static GameAction AttackAction(Limb l) =>
        l == Limb.Arm ? GameAction.ArmAttack : GameAction.LegAttack;

    private void StartSawing()
    {
        sawState = SawState.Sawing;
        sawPart = PartOf(limb);
        sawTime = 0f;
        sawTickTimer = 0f;
        queued = false;
        // Поза замирает в момент попадания.
        animator.speed = 0f;
    }

    private void UpdateSawing(Strike strike)
    {
        // Пилу за это время могли сломать.
        if (health != null && (!health.HasPart(sawPart) || health.GetMod(sawPart) != LimbMod.Saw))
        {
            EndStrike();
            return;
        }

        if (sawState == SawState.Sawing)
        {
            sawTime += Time.deltaTime;
            sawTickTimer += Time.deltaTime;

            while (sawTickTimer >= sawTickInterval)
            {
                sawTickTimer -= sawTickInterval;
                SawTick(strike);
            }

            // Время вышло — пиление заканчивается само, комбо не продолжить.
            if (sawTime >= sawMaxTime)
            {
                EndStrike();
                return;
            }

            // Кнопку отпустили — короткая пауза в позе, можно продолжить комбо.
            if (!GameControls.Held(AttackAction(limb)))
            {
                sawState = SawState.Linger;
                lingerTime = 0f;
            }
            return;
        }

        lingerTime += Time.deltaTime;
        if (lingerTime >= sawLingerTime)
            EndStrike();
    }

    // Урон и стан всем, кто у пилы: и тому, кого режут, и подошедшим.
    private void SawTick(Strike strike)
    {
        float damage = sawDamagePerSecond * sawTickInterval;
        float radius = strike.radius + sawExtraRadius;

        var touched = new HashSet<ZombieHealth>();
        foreach (Collider hit in Physics.OverlapSphere(
                     HitCenter(strike), radius, enemyLayers, QueryTriggerInteraction.Collide))
        {
            ZombieHealth enemy = hit.GetComponentInParent<ZombieHealth>();
            if (enemy == null || enemy.IsDead || !touched.Add(enemy))
                continue;

            enemy.Stun(sawTickInterval + sawStunExtra);
            enemy.TakeDamage(damage);
        }
    }

    private void StartStrike(Limb newLimb, int newStep)
    {
        limb = newLimb;
        step = newStep;
        time = 0f;
        hitDone = false;
        queued = false;
        attacking = true;
        sawState = SawState.None;
        chargeState = ChargeState.None;
        chargeTime = 0f;
        chargePart = PartOf(newLimb);
        hitEnemies.Clear();

        // Модификация берётся в начале удара: смена стороны его не меняет.
        strikeMod = health != null ? health.GetMod(PartOf(newLimb)) : LimbMod.None;
        strikeSpeed = strikeMod == LimbMod.Hammer ? hammerSpeed : 1f;
        animator.speed = strikeSpeed;

        FaceAttackDirection();

        string suffix = side == Side.Right ? "_R" : "_L";
        animator.CrossFadeInFixedTime(Current.clip + suffix, blendIn, 0, 0f);
    }

    // Прерывание удара блоком или уклонением: комбо начинается заново,
    // а если момент удара ещё не наступил, урона не будет.
    public void CancelStrike()
    {
        if (!attacking)
            return;

        EndStrike();
    }

    private void EndStrike()
    {
        attacking = false;
        queued = false;
        sawState = SawState.None;
        chargeState = ChargeState.None;
        chargeTime = 0f;
        step = 0;
        strikeSpeed = 1f;
        animator.speed = 1f;
        animator.CrossFadeInFixedTime(stanceState, blendOut, 0);
    }

    // В начале удара робот сразу поворачивается к цели прицела
    // или туда, куда нажато направление движения.
    private void FaceAttackDirection()
    {
        Vector3 direction = Vector3.zero;

        if (playerAim != null && playerAim.IsAiming && playerAim.CurrentTarget != null)
        {
            direction = playerAim.CurrentTarget.transform.position - transform.position;
        }
        else if (moveAction != null && cameraTransform != null)
        {
            Vector3 input = GameControls.Move.ReadValue<Vector3>();
            Vector3 forward = cameraTransform.forward;
            Vector3 right = cameraTransform.right;
            forward.y = 0f;
            right.y = 0f;
            direction = forward.normalized * input.z + right.normalized * input.x;
        }

        direction.y = 0f;

        if (direction.sqrMagnitude > 0.01f)
            transform.rotation = Quaternion.LookRotation(direction);
    }

    private void DealDamage(Strike strike)
    {
        StrikeLanded?.Invoke(chargePart);

        Vector3 center = HitCenter(strike);
        float radius = strike.radius;
        float damage = strike.damage;

        if (strikeMod == LimbMod.Hammer)
        {
            radius += hammerExtraRadius;
            damage *= hammerDamage;
        }
        else if (strikeMod == LimbMod.Saw)
        {
            radius += sawExtraRadius;
            damage *= sawDamage;
        }
        else if (strikeMod == LimbMod.Explosive)
        {
            // Чем горячее модификация и дольше заряд, тем сильнее удар.
            float heat = health != null ? health.GetHeat(chargePart) : 0f;
            float charge = chargeMaxTime > 0f ? Mathf.Clamp01(chargeTime / chargeMaxTime) : 0f;
            radius = Mathf.Max(0.3f, radius - explosiveRadiusCut);
            damage *= Mathf.Lerp(explosiveColdDamage, explosiveHotDamage, heat) * (1f + chargeBonus * charge);
        }

        foreach (Collider hit in Physics.OverlapSphere(
                     center, radius, enemyLayers, QueryTriggerInteraction.Collide))
        {
            ZombieHealth enemy = hit.GetComponentInParent<ZombieHealth>();

            if (enemy == null || enemy.IsDead)
                continue;

            // Одного врага один удар задевает только раз.
            if (!hitEnemies.Add(enemy))
                continue;

            enemy.TakeDamage(damage);

            // Заряженный удар взрывной модификацией отбрасывает врага:
            // чем дольше заряд, тем дальше.
            if (strikeMod == LimbMod.Explosive && chargeTime >= chargedMinTime && !enemy.IsDead)
            {
                float charge = Mathf.Clamp01(chargeTime / chargeMaxTime);
                enemy.ApplyKnockback(enemy.transform.position - transform.position,
                    Mathf.Lerp(chargedKnockbackMin, chargedKnockbackMax, charge));
            }
        }
    }

    private Vector3 HitCenter(Strike strike)
    {
        return transform.position +
            Vector3.up * strike.height +
            transform.forward * strike.range;
    }

    private void OnDrawGizmosSelected()
    {
        Gizmos.color = new Color(1f, 0.4f, 0.2f, 0.6f);

        foreach (Strike strike in armStrikes)
            Gizmos.DrawWireSphere(HitCenter(strike), strike.radius);

        Gizmos.color = new Color(0.2f, 0.7f, 1f, 0.6f);

        foreach (Strike strike in legStrikes)
            Gizmos.DrawWireSphere(HitCenter(strike), strike.radius);
    }
}
