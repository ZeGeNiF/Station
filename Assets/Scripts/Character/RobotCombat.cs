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
    [Tooltip("Стойка левой стороны (зеркальная).")]
    [SerializeField] private string leftStanceState = "CombatStance_L";
    [Tooltip("Плавность смены стойки при смене стороны, с.")]
    [SerializeField] private float sideSwitchBlend = 0.2f;

    [Header("Мягкая автонаводка (без прицела)")]
    [Tooltip("WASD не нажаты: удар поворачивается к ближайшему врагу не дальше этого, м.")]
    [SerializeField] private float neutralAssistRadius = 3f;
    [Tooltip("WASD нажаты: враги ищутся не дальше этого, м.")]
    [SerializeField] private float directionalAssistRadius = 2.5f;
    [Tooltip("Насколько враг может быть в стороне от направления WASD, градусы (25 — конус 50°).")]
    [SerializeField] private float directionalAssistHalfAngle = 25f;
    [Tooltip("За сколько секунд робот доворачивается в начале удара.")]
    [SerializeField] private float assistTurnDuration = 0.08f;
    [Tooltip("Слои стен и мебели, через которые наводка не работает.")]
    [SerializeField] private LayerMask obstacleLayer = ~0;

    [Header("Серия и оглушение")]
    [Tooltip("Третий удар серии — добивание: во сколько раз сильнее.")]
    [SerializeField] private float finisherDamage = 1.25f;
    [Tooltip("Сила отлёта врага от добивания (1 — обычный толчок).")]
    [SerializeField] private float finisherKnockback = 1.6f;
    [Tooltip("Урон по стойкости элиты и боссов: доля от урона за удар рукой и ногой, и множитель добивания.")]
    [SerializeField] private float armPoise = 1f;
    [SerializeField] private float kickPoise = 1.3f;
    [SerializeField] private float finisherPoise = 2.5f;
    [Tooltip("Стоп-кадр от добивания, с (обычный — hitStopTime).")]
    [SerializeField] private float finisherHitStop = 0.1f;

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
    [Tooltip("Пойманного пила держит, пока он не дальше этого от робота, м.")]
    [SerializeField] private float sawHoldRange = 2.2f;
    [Tooltip("Сколько робот стоит в позе после того, как кнопку отпустили: в это время можно продолжить комбо, с.")]
    [SerializeField] private float sawLingerTime = 0.35f;
    [Tooltip("Насколько стан переживает последний тик пилы, с.")]
    [SerializeField] private float sawStunExtra = 0.4f;

    [Tooltip("Пила не берёт броню: удар отскакивает, робота отталкивает на столько метров.")]
    [SerializeField] private float sawBounceRecoil = 0.6f;
    [Tooltip("Отбрасывание врага, если кнопку отпустили раньше: за короткое и за почти полное пиление (сила толчка).")]
    [SerializeField] private float sawPushShort = 0.4f;
    [SerializeField] private float sawPushLong = 1f;
    [Tooltip("Отбрасывание после полного пиления (sawMaxTime).")]
    [SerializeField] private float sawPushFull = 3f;
    [Tooltip("После полного пиления робот возвращается в стойку и не может сразу бить, с.")]
    [SerializeField] private float sawFullRecovery = 0.55f;

    [Header("Попадание по касанию")]
    [Tooltip("За сколько секунд до момента удара конечность уже может задеть врага.")]
    [SerializeField] private float contactLead = 0.05f;
    [Tooltip("Сколько секунд после момента удара она ещё может задеть.")]
    [SerializeField] private float contactTail = 0.12f;
    [Tooltip("Толщина кончика руки и ноги, м.")]
    [SerializeField] private float armRadius = 0.2f;
    [SerializeField] private float legRadius = 0.24f;
    [Tooltip("Насколько молот и пила длиннее кисти, м.")]
    [SerializeField] private float hammerReach = 0.25f;
    [SerializeField] private float sawReach = 0.3f;
    [Tooltip("Заморозка кадра при попадании, с.")]
    [SerializeField] private float hitStopTime = 0.06f;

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
    private PlayerKnockdown knockdown;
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
    private bool turning;
    private float turnTime;
    private Quaternion turnFrom;
    private Quaternion turnTo;
    private readonly HashSet<ZombieHealth> sawVictims = new();
    // Задеты пилой до начала пиления (при первом касании).
    private readonly HashSet<ZombieHealth> sawCaught = new();
    private Vector3 lastTip;
    private Vector3 lastTip2;
    private bool tipValid;

    // Пиление: удар пилой с зажатой кнопкой останавливается в момент попадания,
    // и пила режет всех, кто рядом с ней, держа их в стане.
    private enum SawState { None, Sawing, Linger, Recover }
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
        knockdown = GetComponent<PlayerKnockdown>();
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
        // Пока на ноге висит Клещ, вздрагивание не мешает пнуть его другой ногой.
        bool helpless = knockdown != null && (knockdown.IsDown ||
            (knockdown.IsHelpless && (legGrab == null || !legGrab.AnyHeld)));
        if ((grab != null && grab.IsGrabbed) || helpless)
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
        Side before = side;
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

        // Вне удара робот сразу встаёт в боевую стойку новой стороны.
        if (side != before && !attacking)
            animator.CrossFadeInFixedTime(Stance, sideSwitchBlend, 0);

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
        if (sawState == SawState.Sawing || sawState == SawState.Recover)
            return;

        // Кнопку отпустили, робот ещё в позе — можно продолжить комбо.
        if (sawState == SawState.Linger)
        {
            // После третьего удара серия не продолжается: только с начала, когда робот вернётся в стойку.
            if (step == 2)
                return;
            if (CanUse(requested))
                StartStrike(requested, requested == limb ? (step + 1) % 3 : 0);
            return;
        }

        // Третий удар (добивание): переход в новый удар во время завершения закрыт,
        // нужно дождаться конца. Блок и уворот по-прежнему прерывают его.
        if (step == 2)
            return;

        // Нажатие во время удара запоминается и сработает
        // в фазе завершения, а не сразу.
        queued = true;
        queuedLimb = requested;
    }

    private void UpdateStrike()
    {
        Strike strike = Current;
        UpdateTurn();

        if (sawState != SawState.None)
        {
            UpdateSawing(strike);
            return;
        }

        if (strikeMod == LimbMod.Explosive && UpdateCharge(strike))
            return;

        time += Time.deltaTime * strikeSpeed;

        // Урон только если конечность за время удара реально прошла сквозь врага.
        if (time >= strike.hitTime - contactLead && time <= strike.hitTime + contactTail)
        {
            Contact(strike);
            if (!attacking)
                return;
        }
        else
            tipValid = false;

        if (!hitDone && time >= strike.hitTime)
        {
            hitDone = true;
            StrikeLanded?.Invoke(chargePart);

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
                animator.CrossFadeInFixedTime(Stance, blendOut, 0);
                return;
            }
            EndStrike();
        }
    }

    private string Stance =>
        side == Side.Left && animator.HasState(0, Animator.StringToHash(leftStanceState)) ? leftStanceState : stanceState;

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
        sawVictims.Clear();
        sawVictims.UnionWith(sawCaught);
        sawCaught.Clear();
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
            // Врага отбрасывает далеко, а робот сначала возвращается в стойку:
            // продолжить комбо нельзя, бить пока тоже.
            if (sawTime >= sawMaxTime)
            {
                ReleaseSawVictims();
                sawState = SawState.Recover;
                lingerTime = 0f;
                animator.speed = 1f;
                animator.CrossFadeInFixedTime(Stance, sawFullRecovery * 0.8f, 0);
                return;
            }

            // Кнопку отпустили — короткая пауза в позе, можно продолжить комбо.
            if (!GameControls.Held(AttackAction(limb)))
            {
                ReleaseSawVictims();
                sawState = SawState.Linger;
                lingerTime = 0f;
            }
            return;
        }

        lingerTime += Time.deltaTime;
        if (sawState == SawState.Recover)
        {
            if (lingerTime >= sawFullRecovery)
            {
                attacking = false;
                queued = false;
                sawState = SawState.None;
                step = 0;
                strikeSpeed = 1f;
            }
            return;
        }
        if (lingerTime >= sawLingerTime)
            EndStrike();
    }

    // Урон всем, кто у пилы: каждый тик они вздрагивают заново. Броню пила не берёт.
    private void SawTick(Strike strike)
    {
        float damage = sawDamagePerSecond * sawTickInterval;
        Vector3 tip = Tip(sawPart);
        float radius = armRadius + 0.1f;

        var touched = new HashSet<ZombieHealth>();
        foreach (Collider hit in Physics.OverlapSphere(tip, radius, enemyLayers, QueryTriggerInteraction.Collide))
        {
            ZombieHealth enemy = Victim(hit);
            if (enemy == null || !touched.Add(enemy))
                continue;

            BossBody boss = enemy.GetComponent<BossBody>();
            Vector3 point = hit.ClosestPoint(tip);
            if (boss != null && boss.IsArmored(boss.ZoneAt(point)))
            {
                SawBounce(boss, point);
                return;
            }
            float dealt = boss != null ? boss.ApplyHit(damage, point, LimbMod.Saw) : damage;
            enemy.TakeHit(dealt, HitKind.Saw, 0, dealt, transform.position, 0f);
            sawVictims.Add(enemy);
        }

        // Пойманный не вырвется, даже если вздрогнул и сдвинулся с кончика пилы.
        foreach (ZombieHealth enemy in sawVictims)
        {
            if (enemy == null || enemy.IsDead || touched.Contains(enemy) || enemy.GetComponent<BossBody>() != null ||
                (enemy.transform.position - transform.position).sqrMagnitude > sawHoldRange * sawHoldRange)
                continue;
            enemy.TakeHit(damage, HitKind.Saw, 0, damage, transform.position, 0f);
        }
    }

    // Кнопку отпустили: всех, кого пилили, отбрасывает — чем дольше пилил, тем дальше.
    private void ReleaseSawVictims()
    {
        float k = sawMaxTime > 0f ? Mathf.Clamp01(sawTime / sawMaxTime) : 1f;
        // Далеко — только после полного пиления.
        float push = k >= 1f ? sawPushFull : Mathf.Lerp(sawPushShort, sawPushLong, k);
        foreach (ZombieHealth enemy in sawVictims)
        {
            if (enemy == null || enemy.IsDead || enemy.GetComponent<BossBody>() != null)
                continue;
            enemy.ApplyKnockback(enemy.transform.position - transform.position,
                push);
        }
        sawVictims.Clear();
    }

    // Пила отскочила от брони: удар сорван, робота отталкивает.
    private void SawBounce(BossBody boss, Vector3 point)
    {
        boss.PlayArmorHit(point);
        sawVictims.Clear();
        EndStrike();
        if (block != null)
            block.Push(boss.transform.position, sawBounceRecoil);
        if (knockdown != null)
            knockdown.Flinch(boss.transform.position);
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
        sawCaught.Clear();
        tipValid = false;
        lastTip2 = Vector3.zero;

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
        animator.CrossFadeInFixedTime(Stance, blendOut, 0);
    }

    // Направление удара выбирается один раз, в самом начале замаха:
    // цель прицела, иначе враг в конусе вокруг WASD, иначе ближайший враг рядом.
    // Робот только доворачивается, к врагу его не притягивает.
    private void FaceAttackDirection()
    {
        turning = false;
        Vector3 direction = AttackDirection();
        direction.y = 0f;
        if (direction.sqrMagnitude <= 0.01f)
            return;

        turning = true;
        turnTime = 0f;
        turnFrom = transform.rotation;
        turnTo = Quaternion.LookRotation(direction);
    }

    private Vector3 AttackDirection()
    {
        if (playerAim != null && playerAim.IsAiming && playerAim.CurrentTarget != null)
        {
            // Клещ на ноге — не цель для поворота.
            return PlayerAim.OnRobot(playerAim.CurrentTarget)
                ? Vector3.zero
                : playerAim.CurrentTarget.transform.position - transform.position;
        }

        Vector3 desired = Vector3.zero;
        if (moveAction != null && cameraTransform != null)
        {
            Vector3 input = GameControls.Move.ReadValue<Vector3>();
            Vector3 forward = cameraTransform.forward;
            Vector3 right = cameraTransform.right;
            forward.y = 0f;
            right.y = 0f;
            desired = forward.normalized * input.z + right.normalized * input.x;
        }

        bool pressed = desired.sqrMagnitude > 0.01f;
        ZombieHealth enemy = pressed
            ? AssistTarget(directionalAssistRadius, desired)
            : AssistTarget(neutralAssistRadius, Vector3.zero);
        return enemy != null ? enemy.transform.position - transform.position : desired;
    }

    // Доворот к выбранному направлению. Закончился — до конца удара робот больше не вертится.
    private void UpdateTurn()
    {
        if (!turning)
            return;
        turnTime += Time.deltaTime;
        float k = assistTurnDuration > 0f ? Mathf.Clamp01(turnTime / assistTurnDuration) : 1f;
        transform.rotation = Quaternion.Slerp(turnFrom, turnTo, k);
        if (k >= 1f)
            turning = false;
    }

    // Живой враг для наводки. С направлением — самый близкий к нему по углу
    // (при равенстве — ближайший), без направления — просто ближайший.
    private ZombieHealth AssistTarget(float radius, Vector3 desired)
    {
        bool directional = desired != Vector3.zero;
        ZombieHealth best = null;
        float bestAngle = float.MaxValue, bestDistance = float.MaxValue;
        foreach (ZombieHealth enemy in ZombieHealth.All)
        {
            // Клещи на ноге и враги в тёмной камере не в счёт.
            if (enemy.IsDead || enemy.Covered || PlayerAim.OnRobot(enemy) ||
                (enemyLayers.value & (1 << enemy.gameObject.layer)) == 0)
                continue;
            Vector3 to = enemy.transform.position - transform.position;
            to.y = 0f;
            float distance = to.magnitude;
            if (distance > radius)
                continue;

            float angle = directional ? Vector3.Angle(desired, to) : 0f;
            if (directional && angle > directionalAssistHalfAngle)
                continue;
            bool sameAngle = Mathf.Abs(angle - bestAngle) < 0.5f;
            if (sameAngle ? distance >= bestDistance : angle > bestAngle)
                continue;
            // Высота 1,2 м: стены и колонны мешают, столы и низкие ящики — нет.
            if (EnemyPath.Blocked(transform.position, enemy.transform.position, 0f, 1.2f, out _, obstacleLayer))
                continue;

            best = enemy;
            bestAngle = angle;
            bestDistance = distance;
        }
        return best;
    }

    // Кончик бьющей конечности сейчас: кисть (с молотом или пилой — дальше) или стопа.
    private Vector3 Tip(BodyPart part)
    {
        bool right = part == BodyPart.RightArm || part == BodyPart.RightLeg;
        bool arm = part == BodyPart.RightArm || part == BodyPart.LeftArm;
        Transform end = animator.GetBoneTransform(arm
            ? (right ? HumanBodyBones.RightHand : HumanBodyBones.LeftHand)
            : (right ? HumanBodyBones.RightFoot : HumanBodyBones.LeftFoot));
        Transform mid = animator.GetBoneTransform(arm
            ? (right ? HumanBodyBones.RightLowerArm : HumanBodyBones.LeftLowerArm)
            : (right ? HumanBodyBones.RightLowerLeg : HumanBodyBones.LeftLowerLeg));
        if (end == null || mid == null)
            return HitCenter(Current);

        if (!arm)
        {
            Transform toes = animator.GetBoneTransform(right ? HumanBodyBones.RightToes : HumanBodyBones.LeftToes);
            return toes != null ? Vector3.Lerp(end.position, toes.position, 0.6f) : end.position;
        }

        LimbMod mod = health != null ? health.GetMod(part) : LimbMod.None;
        float extra = mod == LimbMod.Hammer ? hammerReach : mod == LimbMod.Saw ? sawReach : 0.08f;
        return end.position + (end.position - mid.position).normalized * extra;
    }

    // Тело врага, которого задела конечность. У босса — только зоны тела (по форме модели).
    private static ZombieHealth Victim(Collider hit)
    {
        ZombieHealth enemy = hit.GetComponentInParent<ZombieHealth>();
        if (enemy == null || enemy.IsDead)
            return null;
        bool zone = hit.GetComponent<BossZone>() != null;
        if (enemy.GetComponent<BossBody>() != null ? !zone : hit.isTrigger)
            return null;
        return enemy;
    }

    // Кончик конечности за этот кадр прошёл отрезок: всех, кого он задел, бьёт один раз.
    private void Contact(Strike strike)
    {
        Vector3 tip = Tip(chargePart);
        Vector3 from = tipValid ? lastTip : tip;
        lastTip = tip;
        tipValid = true;

        float r = limb == Limb.Arm ? armRadius : legRadius;
        if (strikeMod == LimbMod.Hammer)
            r += 0.06f;

        Vector3 tip2 = tip, from2 = from;
        // Третий удар рукой — обеими руками сразу.
        bool twoHands = limb == Limb.Arm && step == 2;
        if (twoHands)
        {
            BodyPart other = chargePart == BodyPart.RightArm ? BodyPart.LeftArm : BodyPart.RightArm;
            tip2 = Tip(other);
            from2 = tipValid && lastTip2 != Vector3.zero ? lastTip2 : tip2;
            lastTip2 = tip2;
        }

        for (int pass = 0; pass < (twoHands ? 2 : 1); pass++)
        {
            Vector3 a = pass == 0 ? from : from2, b = pass == 0 ? tip : tip2;
            foreach (Collider hit in Physics.OverlapCapsule(a, b, r, enemyLayers, QueryTriggerInteraction.Collide))
            {
                ZombieHealth enemy = Victim(hit);
                if (enemy == null || hitEnemies.Contains(enemy))
                    continue;
                DealDamage(strike, enemy, hit.ClosestPoint(b));
                if (!attacking)
                    return;
            }
        }
    }

    private void DealDamage(Strike strike, ZombieHealth target, Vector3 center)
    {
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

        {
            ZombieHealth enemy = target;
            // Одного врага один удар задевает только раз.
            hitEnemies.Add(enemy);

            // У босса урон зависит от зоны тела, в которую пришёлся удар; пила броню не берёт.
            BossBody boss = enemy.GetComponent<BossBody>();
            if (boss != null && strikeMod == LimbMod.Saw && boss.IsArmored(boss.ZoneAt(center)))
            {
                SawBounce(boss, center);
                return;
            }
            bool finisher = step == 2;
            if (finisher)
                damage *= finisherDamage;
            float dealt = boss != null ? boss.ApplyHit(damage, center, strikeMod) : damage;
            // Стойку босса ломает сила самого удара: броня гасит урон, но не толчок.
            float poise = damage * (limb == Limb.Leg ? kickPoise : armPoise) * (finisher ? finisherPoise : 1f);
            // Кнопка зажата — сейчас начнётся пиление: враг пойман с первого касания и не отлетает.
            bool sawing = strikeMod == LimbMod.Saw && GameControls.Held(AttackAction(limb));
            enemy.TakeHit(dealt, sawing ? HitKind.Saw : limb == Limb.Leg ? HitKind.Kick : HitKind.Arm, step + 1, poise,
                transform.position, finisher && !sawing ? finisherKnockback : 0f);
            if (sawing)
                sawCaught.Add(enemy);
            HitStop.Do(finisher ? finisherHitStop : hitStopTime);

            // Заряженный удар взрывной модификацией отбрасывает врага:
            // чем дольше заряд, тем дальше.
            if (strikeMod == LimbMod.Explosive && chargeTime >= chargedMinTime && !enemy.IsDead && boss == null)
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
