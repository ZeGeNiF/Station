using System;
using System.Collections;
using UnityEngine;
using UnityEngine.AI;

// Босс пролога «Регулятор».
// Тяжёлый удар (кулак застревает в полу, волна сбивает с ног), двойной взмах,
// рывок (врезавшись в стену, оглушён), захват длинной рукой с подъёмом и ударами,
// быстрый удар тонкой рукой. Рёв при встрече и по команде (подкрепление).
[RequireComponent(typeof(ZombieHealth))]
public class RegulatorAttacks : MonoBehaviour, IEnemyAttacks
{
    [Header("Тяжёлый удар")]
    [SerializeField] private string slamTrigger = "HeavySlam";
    [Tooltip("Замах до удара о пол, с.")]
    [SerializeField] private float slamWindup = 0.9f;
    [Tooltip("Доля клипа HeavySlam, когда кулак касается пола.")]
    [SerializeField] private float slamImpactFraction = 0.281f;
    [SerializeField] private float slamReach = 2.4f;
    [SerializeField] private float slamAngle = 45f;
    [SerializeField] private float slamDamage = 35f;
    [SerializeField] private HitWeights slamWeights = new HitWeights(20f, 50f, 30f, 0f);
    [SerializeField] private float slamBlockKnockback = 1.5f;
    [Tooltip("Волна от удара: сбивает с ног всех рядом с местом удара.")]
    [SerializeField] private float shockwaveRadius = 2.0f;
    [SerializeField] private float shockwaveDamage = 8f;
    [SerializeField] private float knockdownPush = 1.5f;
    [Tooltip("Сколько кулак сидит в полу — главное окно для атаки, с.")]
    [SerializeField] private float slamStuck = 1.5f;
    [SerializeField] private float slamRecover = 0.5f;
    [SerializeField] private float slamChance = 0.35f;

    [Header("Двойной взмах")]
    [SerializeField] private string sweepTrigger = "DoubleSweep";
    [SerializeField] private float sweepLength = 1.6f;
    [SerializeField] private float sweepHit1 = 0.55f;
    [SerializeField] private float sweepHit2 = 1.1f;
    [SerializeField] private float sweepReach1 = 2.6f;
    [Tooltip("Второй взмах достаёт дальше: отступить назад от него трудно.")]
    [SerializeField] private float sweepReach2 = 3.3f;
    [SerializeField] private float sweepAngle = 80f;
    [SerializeField] private float sweepDamage = 20f;
    [SerializeField] private HitWeights sweepWeights = new HitWeights(10f, 45f, 45f, 0f);
    [SerializeField] private float sweepPush = 1.0f;
    [SerializeField] private float sweepChance = 0.4f;

    [Header("Рывок")]
    [SerializeField] private string dashWindupTrigger = "DashWindup";
    [SerializeField] private string dashTrigger = "Dash";
    [SerializeField] private string dashEndTrigger = "DashEnd";
    [SerializeField] private string wallStunTrigger = "WallStun";
    [SerializeField] private Vector2 dashRange = new Vector2(4.5f, 11f);
    [SerializeField] private float dashWindup = 0.6f;
    [SerializeField] private float dashSpeed = 10f;
    [Tooltip("Дальше этого рывок не летит, даже если стены нет, м.")]
    [SerializeField] private float dashMaxDistance = 14f;
    [Tooltip("Насколько впереди края тела таран задевает робота, м.")]
    [SerializeField] private float dashHitRadius = 0.5f;
    [Tooltip("Ширина тарана в каждую сторону от линии рывка, м.")]
    [SerializeField] private float dashHalfWidth = 0.9f;
    [SerializeField] private float dashDamage = 25f;
    [SerializeField] private HitWeights dashWeights = new HitWeights(10f, 60f, 30f, 0f);
    [SerializeField] private float dashKnockdownPush = 2.5f;
    [SerializeField] private float dashEndRecovery = 0.8f;
    [Tooltip("Врезался в стену — оглушён, можно бить, с.")]
    [SerializeField] private float wallStun = 2.0f;
    [SerializeField] private float dashCooldown = 7f;

    [Header("Захват длинной рукой")]
    [SerializeField] private string grabTrigger = "GrabReach";
    [SerializeField] private string holdTrigger = "GrabHold";
    [SerializeField] private string punchTrigger = "GrabPunch";
    [SerializeField] private string throwTrigger = "GrabThrow";
    [SerializeField] private string breakTrigger = "GrabBreak";
    [SerializeField] private float grabTime = 0.55f;
    [SerializeField] private float grabReach = 3.0f;
    [SerializeField] private float grabAngle = 40f;
    [SerializeField] private float grabMissRecovery = 0.8f;
    [SerializeField] private float grabCooldown = 8f;
    [SerializeField] private float grabChance = 0.25f;
    [SerializeField] private float holdDistance = 1.1f;
    [SerializeField] private float holdLift = 0.6f;
    [SerializeField] private int pressesToEscape = 8;
    [SerializeField] private float punchInterval = 1.0f;
    [SerializeField] private float punchDamage = 12f;
    [Tooltip("Удар от начала замаха в клипе GrabPunch, с.")]
    [SerializeField] private float punchHitTime = 0.5f;
    [SerializeField] private HitWeights punchWeights = new HitWeights(25f, 75f, 0f, 0f);
    [SerializeField] private int punches = 3;
    [SerializeField] private float throwHitTime = 0.5f;
    [SerializeField] private float throwLength = 1.2f;
    [SerializeField] private float throwDamage = 20f;
    [SerializeField] private float throwPush = 3f;
    [SerializeField] private float breakStun = 1.5f;

    [Header("Удар тонкой рукой (если массивная разрушена)")]
    [SerializeField] private string thinTrigger = "ThinStrike";
    [SerializeField] private float thinLength = 0.9f;
    [SerializeField] private float thinHit = 0.35f;
    [SerializeField] private float thinReach = 2.4f;
    [SerializeField] private float thinAngle = 50f;
    [SerializeField] private float thinDamage = 14f;
    [SerializeField] private HitWeights thinWeights = new HitWeights(15f, 50f, 35f, 0f);

    [Header("Рёв")]
    [SerializeField] private string roarTrigger = "Roar";
    [SerializeField] private float roarLength = 2.0f;

    [Header("Удар вокруг себя (если робот долго бьёт вплотную)")]
    [Tooltip("Радиус волны от края тела, м.")]
    [SerializeField] private float aroundRadius = 2f;
    [SerializeField] private float aroundDamage = 10f;
    [SerializeField] private float aroundPush = 2.5f;
    [SerializeField] private float aroundStuck = 1.57f;
    [Tooltip("Сколько робот лежит после волны от удара по полу, с.")]
    [SerializeField] private float waveLieTime = 1.8f;

    [Header("Смена фазы")]
    [Tooltip("Радиус толчка, которым босс отбрасывает робота, прежде чем убежать в центр.")]
    [SerializeField] private float shoveRadius = 2.5f;
    [SerializeField] private float shovePush = 3f;
    [SerializeField] private float shoveTime = 0.5f;
    [Tooltip("Скорость бега в центр комнаты, м/с.")]
    [SerializeField] private float retreatSpeed = 9f;
    [SerializeField] private float retreatRecovery = 0.4f;
    [SerializeField] private string shoveTrigger = "Hit";

    [SerializeField] private float turnSpeed = 150f;

    private ZombieHealth health;
    private NavMeshAgent agent;
    private RoomEnemy roomEnemy;
    private Animator animator;
    private Coroutine running;
    private PlayerGrab heldGrab;
    private bool escaped;
    private bool roared;
    private bool roarQueued;
    private float nextDashTime;
    private float nextGrabTime;
    private Rigidbody rbody;
    private RigidbodyInterpolation baseInterpolation;
    private bool defending;
    private bool phaseShift;
    private float tempo = 1f;

    // Темп боя: во второй фазе босс чуть быстрее во всём.
    public float Tempo
    {
        get => tempo;
        set
        {
            tempo = Mathf.Max(0.1f, value);
            if (animator != null)
                animator.speed = tempo;
        }
    }

    // Во сколько раз чаще рывок и захват (вторая фаза).
    public float CooldownFactor { get; set; } = 1f;

    private float Dt => Time.deltaTime * tempo;

    public bool Busy => running != null;
    public bool HasAttackArmor => running != null;
    public bool Countering => defending || phaseShift;
    public bool Exposed => false;
    // Ответный удар по полу и смену фазы не остановить и пилой.
    public bool Halt() => Interrupt();

    // Окно для контратаки: кулак в полу, оглушён у стены, отшатнулся после вырывания.
    public bool IsOpen { get; private set; }

    // Отключаются, когда разрушена соответствующая часть тела (этап 2).
    public bool CanSlam { get; set; } = true;
    public bool CanGrab { get; set; } = true;
    // Множитель скорости рывка и шага (повреждённые ноги).
    public float LegFactor { get; set; } = 1f;

    public event Action Roared;



    private void Awake()
    {
        health = GetComponent<ZombieHealth>();
        agent = GetComponent<NavMeshAgent>();
        roomEnemy = GetComponent<RoomEnemy>();
        animator = GetComponentInChildren<Animator>();
        rbody = GetComponent<Rigidbody>();
        if (rbody != null)
            baseInterpolation = rbody.interpolation;
        nextDashTime = Time.time + 3f;
        nextGrabTime = Time.time + 4f;
    }

    private bool Interrupted => health.IsDead || health.IsKnockedBack || health.IsStunned;

    // Рёв: при встрече сам, при вызове подкрепления — по команде.
    public void Roar()
    {
        roarQueued = true;
    }

    [Header("Подгонка шага")]
    [Tooltip("Скорость по земле у клипов ходьбы и бега, м/с.")]
    [SerializeField] private float walkClipSpeed = 0.91f;
    [SerializeField] private float runClipSpeed = 3.95f;

    private void Update()
    {
        if (health.IsDead)
            return;

        if (animator != null && agent != null && agent.enabled && HasParameter("MoveRate"))
        {
            float speed = agent.velocity.magnitude * LegFactor;
            float clip = Mathf.Lerp(walkClipSpeed, runClipSpeed, Mathf.InverseLerp(walkClipSpeed, runClipSpeed, speed));
            animator.SetFloat("MoveRate", Mathf.Clamp(speed / clip, 0.5f, 1.8f));
        }

        if (!roared && roomEnemy != null && roomEnemy.IsChasing)
        {
            roared = true;
            roarQueued = true;
        }

        if (roarQueued && !Busy && !Interrupted)
        {
            roarQueued = false;
            running = StartCoroutine(RoarRoutine());
        }
    }

    public bool TryAttack(PlayerHealth player)
    {
        if (Busy || player == null || player.IsDead || Interrupted || roarQueued || phaseShift)
            return false;

        Vector3 to = player.transform.position - transform.position;
        to.y = 0f;
        float distance = to.magnitude;


        bool grabReady = CanGrab && Time.time >= nextGrabTime;

        if (distance <= sweepReach1)
        {
            float s = CanSlam && distance <= slamReach ? slamChance : 0f;
            float w = CanSlam ? sweepChance : 0f;
            float g = grabReady ? grabChance : 0f;
            float th = CanSlam ? 0f : sweepChance + slamChance;
            float r = UnityEngine.Random.value * (s + w + g + th);

            if (r < s)
                running = StartCoroutine(SlamRoutine(player));
            else if (r < s + w)
                running = StartCoroutine(SweepRoutine(player));
            else if (r < s + w + g)
                running = StartCoroutine(GrabRoutine(player));
            else
                running = StartCoroutine(ThinRoutine(player));
            return true;
        }

        if (grabReady && distance <= grabReach && UnityEngine.Random.value < 0.5f)
        {
            running = StartCoroutine(GrabRoutine(player));
            return true;
        }

        if (distance >= dashRange.x && distance <= dashRange.y && Time.time >= nextDashTime && AgentReady &&
            // Перед ним колонна или мебель — сначала обходит, таранит потом.
            EnemyPath.ClearForDash(transform.position, player.transform.position, agent.radius * transform.lossyScale.x))
        {
            nextDashTime = Time.time + dashCooldown * CooldownFactor;
            running = StartCoroutine(DashRoutine(player));
            return true;
        }

        return false;
    }

    // Удар по полу, волна во все стороны от самого босса. Блок не спасает, только уворот.
    private IEnumerator AroundSlamRoutine(PlayerHealth player)
    {
        StopAgent();
        Trigger(slamTrigger, true);
        float t = 0f;
        while (t < slamWindup || (BeforeImpact() && t < slamWindup + 0.6f))
        {
            if (Interrupted)
            {
                running = null;
                yield break;
            }
            t += Dt;
            yield return null;
        }

        Shockwave(player, aroundRadius, aroundDamage, aroundPush, waveLieTime);
        IsOpen = true;
        yield return Wait(aroundStuck);
        IsOpen = false;
        yield return Wait(slamRecover);
        running = null;
    }

    // Волна от тела босса: сбивает с ног всех, кто ближе радиуса.
    private bool Shockwave(PlayerHealth player, float radius, float damage, float push, float lie = 0f)
    {
        if (player == null || player.IsDead || Dodging(player))
            return false;
        float body = agent != null ? agent.radius * transform.lossyScale.x : 1f;
        if (Flat(player.transform.position - transform.position).magnitude > body + radius)
            return false;
        if (damage > 0f)
            player.TakeDamage(EnemyHit.Pick(new HitWeights(0f, 0f, 0f, 1f), player), damage);
        KnockDown(player, push, lie);
        return true;
    }

    // Смена фазы: прерывает атаку, толчком отбрасывает робота, рывком бежит
    // в центр комнаты и ревёт. Пока это идёт, урон по нему не проходит
    // (бессмертие включает BossPhases). atCenter — момент рёва, done — конец.
    public void BeginPhaseShift(PlayerHealth player, Vector3 center, Action atCenter, Action done)
    {
        if (running != null)
            StopCoroutine(running);
        ReleaseHeld();
        IsOpen = false;
        // Смена фазы могла прервать защитный удар по полу: иначе флаг
        // остался бы навсегда, и босс больше не атаковал бы.
        defending = false;
        roarQueued = false;
        roared = true;
        phaseShift = true;
        running = StartCoroutine(PhaseShiftRoutine(player, center, atCenter, done));
    }

    private IEnumerator PhaseShiftRoutine(PlayerHealth player, Vector3 center, Action atCenter, Action done)
    {
        StopAgent();
        Trigger(shoveTrigger, false);
        Shockwave(player, shoveRadius, 0f, shovePush);
        yield return Wait(shoveTime);

        // Бег в центр по навигации — тем же движением, что и рывок.
        var path = new NavMeshPath();
        if (AgentReady && NavMesh.CalculatePath(transform.position, center, NavMesh.AllAreas, path) && path.corners.Length > 1)
        {
            Trigger(dashTrigger, false);
                RigidbodyInterpolation interpolation = rbody != null ? rbody.interpolation : RigidbodyInterpolation.None;
            if (rbody != null)
                rbody.interpolation = RigidbodyInterpolation.None;

            for (int i = 1; i < path.corners.Length && !health.IsDead; i++)
            {
                Vector3 corner = path.corners[i];
                while (!health.IsDead)
                {
                    Vector3 to = Flat(corner - transform.position);
                    float step = retreatSpeed * Dt;
                    if (to.sqrMagnitude > 0.0001f)
                        transform.rotation = Quaternion.LookRotation(to);
                    Vector3 next = to.magnitude <= step ? new Vector3(corner.x, transform.position.y, corner.z) : transform.position + to.normalized * step;
                    transform.position = next;
                    if (rbody != null)
                        rbody.position = next;
                    agent.nextPosition = next;
                    if (to.magnitude <= step)
                        break;
                    yield return null;
                }
            }

            if (rbody != null)
                rbody.interpolation = interpolation;
            Trigger(dashEndTrigger, false);
            yield return Wait(retreatRecovery);
        }

        if (player != null)
            transform.rotation = Quaternion.LookRotation(Flat(player.transform.position - transform.position).normalized + transform.forward * 0.001f);
        Trigger(roarTrigger, false);
        GameSounds.PlayAt(SoundType.BossRoar, transform.position + Vector3.up * 2f);
        Roared?.Invoke();
        atCenter?.Invoke();
        yield return Wait(roarLength);

        phaseShift = false;
        running = null;
        done?.Invoke();
    }

    private IEnumerator RoarRoutine()
    {
        StopAgent();
        Trigger(roarTrigger, false);
        GameSounds.PlayAt(SoundType.BossRoar, transform.position + Vector3.up * 2f);
        Roared?.Invoke();
        yield return Wait(roarLength);
        running = null;
    }

    private IEnumerator SlamRoutine(PlayerHealth player)
    {
        StopAgent();
        Trigger(slamTrigger, true);

        float t = 0f;
        while (t < slamWindup || (BeforeImpact() && t < slamWindup + 0.6f))
        {
            if (Interrupted)
            {
                running = null;
                yield break;
            }
            // Доворачивается почти до самого удара: долгий замах — время отойти.
            if (t < slamWindup * 0.7f)
                Face(player.transform.position);
            t += Dt;
            yield return null;
        }

        Vector3 impact = transform.position + transform.forward * (slamReach * 0.7f);
        bool direct = EnemyHit.InReach(transform, player.transform, slamReach, slamAngle) && !Dodging(player);
        if (direct)
        {
            bool blocking = Blocking(player);
            player.TakeDamage(EnemyHit.Pick(slamWeights, player), slamDamage, transform.position, slamBlockKnockback);
            if (!blocking)
                KnockDown(player, knockdownPush);
        }
        else if (Flat(player.transform.position - impact).magnitude <= shockwaveRadius && !Dodging(player))
        {
            // Волна по полу: блок от неё не спасает, только уворот.
            player.TakeDamage(EnemyHit.Pick(new HitWeights(0f, 0f, 0f, 1f), player), shockwaveDamage);
            KnockDown(player, knockdownPush, waveLieTime);
        }

        IsOpen = true;
        yield return Wait(slamStuck);
        IsOpen = false;
        yield return Wait(slamRecover);
        running = null;
    }

    private IEnumerator SweepRoutine(PlayerHealth player)
    {
        StopAgent();
        Trigger(sweepTrigger, true);
        float t = 0f;
        bool hit1 = false, hit2 = false;

        while (t < sweepLength)
        {
            if (Interrupted)
                break;

            // Первый взмах доворачивается, второй — нет: от него уходят вбок.
            if (t < sweepHit1 * 0.8f)
                Face(player.transform.position);

            if (!hit1 && t >= sweepHit1)
            {
                hit1 = true;
                if (EnemyHit.InReach(transform, player.transform, sweepReach1, sweepAngle))
                    Hit(player, sweepDamage, sweepWeights, 0.6f, sweepPush);
            }
            if (!hit2 && t >= sweepHit2)
            {
                hit2 = true;
                if (EnemyHit.InReach(transform, player.transform, sweepReach2, sweepAngle))
                    Hit(player, sweepDamage, sweepWeights, 1.0f, sweepPush * 1.5f);
            }

            t += Dt;
            yield return null;
        }

        running = null;
    }

    private IEnumerator ThinRoutine(PlayerHealth player)
    {
        StopAgent();
        Trigger(thinTrigger, true);
        float t = 0f;
        bool hit = false;
        while (t < thinLength)
        {
            if (Interrupted)
                break;
            if (t < thinHit * 0.8f)
                Face(player.transform.position);
            if (!hit && t >= thinHit)
            {
                hit = true;
                if (EnemyHit.InReach(transform, player.transform, thinReach, thinAngle))
                    Hit(player, thinDamage, thinWeights, 0.3f, 0f);
            }
            t += Dt;
            yield return null;
        }
        running = null;
    }

    private IEnumerator DashRoutine(PlayerHealth player)
    {
        Transform target = player.transform;
        StopAgent();
        Trigger(dashWindupTrigger, true);

        float t = 0f;
        while (t < dashWindup)
        {
            if (Interrupted)
            {
                running = null;
                yield break;
            }
            Face(target.position);
            t += Dt;
            yield return null;
        }

        Vector3 dir = Flat(target.position - transform.position);
        dir = dir.sqrMagnitude > 0.001f ? dir.normalized : transform.forward;
        transform.rotation = Quaternion.LookRotation(dir);
        Trigger(dashTrigger, false);
        // Сглаживание физического тела откатывает ручное перемещение — на время рывка выключаем.
        RigidbodyInterpolation interpolation = rbody != null ? rbody.interpolation : RigidbodyInterpolation.None;
        if (rbody != null)
            rbody.interpolation = RigidbodyInterpolation.None;

        // В отличие от Резака, сам не тормозит: летит до стены или до предела.
        bool wall = false;
        bool hit = false;
        float travelled = 0f;
        float body = agent.radius * transform.lossyScale.x;
        while (travelled < dashMaxDistance && !Interrupted && AgentReady)
        {
            float step = dashSpeed * LegFactor * Dt;
            Vector3 from = transform.position;
            Vector3 to = from + dir * step;
            // Граница комнаты — та же стена: в проём двери или камеры он не вылетает.
            bool leaves = roomEnemy != null && roomEnemy.LeavesRoom(from, to + dir * body);
            if (NavMesh.Raycast(from, to, out NavMeshHit edge, NavMesh.AllAreas) || leaves)
            {
                if (leaves)
                    edge.position = from;
                transform.position = edge.position;
                if (rbody != null)
                    rbody.position = edge.position;
                agent.nextPosition = edge.position;
                wall = true;
                break;
            }
            transform.position = to;
            if (rbody != null)
                rbody.position = to;
            agent.nextPosition = to;
            travelled += step;

            if (!hit && !Dodging(player) &&
                EnemyHit.InDashPath(transform.position, dir, target.position, body + dashHitRadius, dashHalfWidth))
            {
                hit = true;
                bool blocking = Blocking(player);
                player.TakeDamage(EnemyHit.Pick(dashWeights, player), dashDamage, transform.position, 2f);
                if (!blocking)
                    KnockDown(player, dashKnockdownPush);
            }

            yield return null;
        }

        if (rbody != null)
            rbody.interpolation = interpolation;

        if (wall && !hit)
        {
            Trigger(wallStunTrigger, false);
            IsOpen = true;
            yield return Wait(wallStun);
            IsOpen = false;
        }
        else
        {
            Trigger(dashEndTrigger, false);
            yield return Wait(dashEndRecovery);
        }

        running = null;
    }

    private IEnumerator GrabRoutine(PlayerHealth player)
    {
        nextGrabTime = Time.time + grabCooldown * CooldownFactor;
        StopAgent();
        Trigger(grabTrigger, true);

        float t = 0f;
        while (t < grabTime)
        {
            if (Interrupted)
            {
                running = null;
                yield break;
            }
            Face(player.transform.position);
            t += Dt;
            yield return null;
        }

        var grab = player.GetComponent<PlayerGrab>();
        var knock = player.GetComponent<PlayerKnockdown>();
        bool caught = EnemyHit.InReach(transform, player.transform, grabReach, grabAngle) && !Dodging(player) &&
            (knock == null || !knock.IsDown) &&
            grab != null && grab.TryGrab(transform, holdDistance, pressesToEscape, OnEscaped, holdLift);

        if (!caught)
        {
            yield return Wait(grabMissRecovery);
            running = null;
            yield break;
        }

        heldGrab = grab;
        escaped = false;
        SetHolding(true);
        Trigger(holdTrigger, false);

        // Замах начинается по таймеру, урон — в момент удара в клипе.
        int done = 0;
        float held = 0f;
        float nextSwing = punchInterval * 0.5f;
        float hitAt = -1f;
        while (done < punches)
        {
            if (Interrupted || !grab.IsGrabbed)
                break;
            if (hitAt < 0f && held >= nextSwing)
            {
                Trigger(punchTrigger, false);
                hitAt = held + punchHitTime;
            }
            if (hitAt >= 0f && held >= hitAt)
            {
                hitAt = -1f;
                done++;
                nextSwing = held + punchInterval - punchHitTime;
                player.TakeDamage(EnemyHit.Pick(punchWeights, player), punchDamage);
            }
            held += Dt;
            yield return null;
        }

        if (escaped)
        {
            heldGrab = null;
            SetHolding(false);
            Trigger(breakTrigger, false);
            IsOpen = true;
            yield return Wait(breakStun);
            IsOpen = false;
            running = null;
            yield break;
        }

        if (Interrupted || !grab.IsGrabbed)
        {
            ReleaseHeld();
            running = null;
            yield break;
        }

        // Последний удар — бросок.
        yield return Wait(punchInterval * 0.5f);
        Trigger(throwTrigger, true);
        t = 0f;
        bool thrown = false;
        while (t < throwLength)
        {
            if (!thrown && t >= throwHitTime)
            {
                thrown = true;
                ReleaseHeld();
                player.TakeDamage(BodyPart.Torso, throwDamage);
                KnockDown(player, throwPush);
            }
            t += Dt;
            yield return null;
        }

        ReleaseHeld();
        running = null;
    }

    private void OnEscaped()
    {
        escaped = true;
    }

    private void SetHolding(bool value)
    {
        if (animator != null && HasParameter("Holding"))
            animator.SetBool("Holding", value);
    }

    private void ReleaseHeld()
    {
        if (heldGrab != null && heldGrab.IsGrabbed)
            heldGrab.Release();
        heldGrab = null;
        SetHolding(false);
    }

    private void Hit(PlayerHealth player, float damage, HitWeights weights, float blockKnockback, float push)
    {
        if (Dodging(player))
            return;
        bool blocking = Blocking(player);
        player.TakeDamage(EnemyHit.Pick(weights, player), damage, transform.position, blockKnockback);
        if (!blocking && push > 0f && !player.IsDead && !player.HasHyperArmor)
        {
            var block = player.GetComponent<PlayerBlock>();
            if (block != null)
                block.Push(transform.position, push);
        }
    }

    private void KnockDown(PlayerHealth player, float push, float lie = 0f)
    {
        if (player.IsDead || player.HasHyperArmor)
            return;
        var knock = player.GetComponent<PlayerKnockdown>();
        if (knock == null || !knock.KnockDown(transform.position, push, lie))
        {
            var block = player.GetComponent<PlayerBlock>();
            if (block != null)
                block.Push(transform.position, push);
        }
    }

    private static bool Dodging(PlayerHealth player)
    {
        var dodge = player.GetComponent<PlayerDodge>();
        return dodge != null && dodge.IsInvulnerable;
    }

    private static bool Blocking(PlayerHealth player)
    {
        var block = player.GetComponent<PlayerBlock>();
        return block != null && block.IsBlocking;
    }

    private static Vector3 Flat(Vector3 v)
    {
        v.y = 0f;
        return v;
    }

    private IEnumerator Wait(float seconds)
    {
        float t = 0f;
        while (t < seconds && !health.IsDead)
        {
            t += Dt;
            yield return null;
        }
    }

    private void StopAgent()
    {
        if (AgentReady)
        {
            agent.isStopped = true;
            agent.velocity = Vector3.zero;
        }
    }

    // Клип удара ещё не дошёл до касания кулаком пола (волна — строго по анимации).
    private bool BeforeImpact()
    {
        if (animator == null)
            return false;
        AnimatorStateInfo st = animator.GetCurrentAnimatorStateInfo(0);
        AnimatorStateInfo next = animator.GetNextAnimatorStateInfo(0);
        if (animator.IsInTransition(0) && next.IsName(slamTrigger))
            return true;
        return st.IsName(slamTrigger) && st.normalizedTime < slamImpactFraction;
    }

    private bool AgentReady => agent != null && agent.enabled && agent.isOnNavMesh;

    private void Face(Vector3 point)
    {
        Vector3 to = Flat(point - transform.position);
        if (to.sqrMagnitude < 0.0001f)
            return;
        transform.rotation = Quaternion.RotateTowards(
            transform.rotation, Quaternion.LookRotation(to), turnSpeed * Time.deltaTime);
    }

    private void Trigger(string name, bool fallbackToAttack)
    {
        if (animator == null || string.IsNullOrEmpty(name))
            return;
        if (animator.HasState(0, Animator.StringToHash(name)))
            animator.CrossFadeInFixedTime(name, 0.08f, 0, 0f);
        else if (HasParameter(name))
            animator.SetTrigger(name);
        else if (fallbackToAttack && HasParameter("Attack"))
            animator.SetTrigger("Attack");
    }

    private bool HasParameter(string name)
    {
        foreach (AnimatorControllerParameter p in animator.parameters)
        {
            if (p.name == name)
                return true;
        }
        return false;
    }

    // Старые клипы атаки зовут DealDamage событием. Урон босс считает сам.
    public void DealDamage()
    {
    }

    // Удар по боссу: прерывает атаку. При смене фазы и во время удара по полу не вздрагивает.
    public bool Interrupt()
    {
        if (phaseShift || defending)
            return false;
        StopRunning();
        return true;
    }

    // Стойка пробита и робот бьёт дальше — резкий выход из вздрагивания в удар по полу (гипер-армор).
    public bool TryCounter(PlayerHealth player)
    {
        if (phaseShift || defending)
            return true;
        if (player == null || player.IsDead || health.IsDead)
            return false;
        float body = agent != null ? agent.radius * transform.lossyScale.x : 1f;
        if (Flat(player.transform.position - transform.position).magnitude > body + aroundRadius)
            return false;
        StopRunning();
        running = StartCoroutine(Defense(AroundSlamRoutine(player)));
        return true;
    }

    private IEnumerator Defense(IEnumerator move)
    {
        defending = true;
        yield return move;
        defending = false;
        running = null;
    }

    private void StopRunning()
    {
        if (running != null)
            StopCoroutine(running);
        running = null;
        defending = false;
        ReleaseHeld();
        IsOpen = false;
        if (rbody != null)
            rbody.interpolation = baseInterpolation;
    }

    private void OnDisable()
    {
        ReleaseHeld();
        running = null;
        defending = false;
        IsOpen = false;
    }
}
