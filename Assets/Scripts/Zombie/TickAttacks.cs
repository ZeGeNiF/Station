using System.Collections;
using UnityEngine;
using UnityEngine.AI;

// Клещ: кружит вокруг робота, приседает и прыгает, вцепляется в голень
// и грызёт её. Сбросить — ударить другой ногой. Вблизи ещё и кусает.
[RequireComponent(typeof(ZombieHealth))]
public class TickAttacks : MonoBehaviour, IEnemyAttacks
{
    [Header("Кружение")]
    [SerializeField] private float circleRadius = 2.8f;
    [Tooltip("Скорость обхода по кругу, градусы в секунду.")]
    [SerializeField] private float circleAngularSpeed = 70f;
    [SerializeField] private Vector2 circleTime = new Vector2(0.8f, 1.6f);

    [Header("Прыжок")]
    [Tooltip("Приседание перед прыжком: в это время можно увернуться, с.")]
    [SerializeField] private float crouchTime = 0.45f;
    [SerializeField] private float leapTime = 0.45f;
    [SerializeField] private float leapHeight = 0.8f;
    [SerializeField] private float leapMaxDistance = 5f;
    [SerializeField] private float leapCooldown = 4f;
    [Tooltip("Насколько близко к роботу надо приземлиться, чтобы вцепиться, м.")]
    [SerializeField] private float latchReach = 1.0f;
    [SerializeField] private float missRecovery = 0.8f;

    [Header("На ноге")]
    [SerializeField] private float holdBiteInterval = 0.8f;
    [SerializeField] private float holdBiteDamage = 5f;
    [Tooltip("Дольше этого Клещ не держится и отпадает сам, с.")]
    [SerializeField] private float maxHoldTime = 6f;
    [Tooltip("Урон Клещу от удара другой ногой.")]
    [SerializeField] private float kickDamage = 25f;
    [SerializeField] private float kickKnockback = 1.6f;
    [Tooltip("На каком расстоянии от оси голени стоит Клещ (по полу), м.")]
    [SerializeField] private float shinDistance = 0.325f;

    [Header("Укус вблизи")]
    [SerializeField] private float biteReach = 1.1f;
    [SerializeField] private float biteHitTime = 0.25f;
    [SerializeField] private float biteLength = 0.7f;
    [SerializeField] private float biteDamage = 7f;
    [SerializeField] private float biteChance = 0.5f;
    [SerializeField] private HitWeights biteWeights = new HitWeights(0f, 15f, 5f, 80f);

    [Header("Притворная смерть")]
    [Tooltip("Притворяется мёртвым один раз, когда здоровья остаётся меньше этой доли.")]
    [SerializeField, Range(0f, 1f)] private float fakeDeathBelow = 0.4f;
    [SerializeField] private Vector2 fakeTime = new Vector2(2.5f, 4.5f);
    [Tooltip("Робот подошёл ближе — Клещ вскакивает и бросается.")]
    [SerializeField] private float wakeDistance = 1.8f;
    [SerializeField] private float reviveTime = 1.0f;
    [SerializeField] private string fakeDeathState = "FakeDeath";
    [SerializeField] private string reviveState = "Revive";
    [Tooltip("Перед тем как притвориться мёртвым (и в ответ на серию ударов) Клещ быстро отскакивает назад.")]
    [SerializeField] private float hopDistance = 2.2f;
    [SerializeField] private float hopTime = 0.28f;
    [SerializeField] private float hopHeight = 0.35f;

    [Header("Анимация")]
    [SerializeField] private string crouchTrigger = "Crouch";
    [SerializeField] private string leapTrigger = "Leap";
    [SerializeField] private string landTrigger = "Land";
    [SerializeField] private string grabTrigger = "LegGrab";
    [SerializeField] private string biteTrigger = "Bite";
    [SerializeField] private string shakenTrigger = "Shaken";
    [SerializeField] private float turnSpeed = 540f;

    private ZombieHealth health;
    private NavMeshAgent agent;
    private Rigidbody body;
    private Collider[] colliders;
    private Animator animator;
    private Coroutine running;
    private float nextLeapTime;

    private PlayerLegGrab heldBy;
    private RobotCombat heldCombat;
    private BodyPart heldLeg;
    private bool kicked;
    private bool dropped;
    private bool fakeUsed;
    private bool faking;
    private bool woken;

    public bool IsFaking => faking;

    public bool Busy => running != null;
    public bool HasAttackArmor => windup;
    public bool Countering => countering;
    public bool Exposed => false;
    // Начатый отскок докручивается до конца (0,3 с), иначе Клещ зависнет в воздухе.
    public bool Halt() => !countering && Interrupt();
    private bool windup;
    private bool countering;
    public bool IsLatched => heldBy != null;

    private void Awake()
    {
        health = GetComponent<ZombieHealth>();
        agent = GetComponent<NavMeshAgent>();
        body = GetComponent<Rigidbody>();
        colliders = GetComponents<Collider>();
        animator = GetComponentInChildren<Animator>();
        nextLeapTime = Time.time + 1f;
        health.Damaged += OnDamaged;
    }

    private bool Interrupted => health.IsDead || health.IsKnockedBack || health.IsStunned;

    public bool TryAttack(PlayerHealth player)
    {
        if (Busy || player == null || player.IsDead || Interrupted)
            return false;

        Vector3 to = player.transform.position - transform.position;
        to.y = 0f;
        float distance = to.magnitude;

        if (distance <= biteReach && Random.value < biteChance)
            running = StartCoroutine(BiteRoutine(player));
        else
            // Обе ноги уже заняты другими Клещами — не прыгает, а кружит рядом.
            running = StartCoroutine(CircleAndLeap(player, Time.time >= nextLeapTime && LegFree(player)));
        return true;
    }

    private static bool LegFree(PlayerHealth player)
    {
        // Робота держат целиком — прыгать на ноги незачем.
        if (player.TryGetComponent(out PlayerGrab grab) && grab.IsGrabbed)
            return false;
        var legGrab = player.GetComponent<PlayerLegGrab>();
        if (legGrab == null)
            return true;
        return (player.HasPart(BodyPart.LeftLeg) && !legGrab.IsHeld(BodyPart.LeftLeg)) ||
               (player.HasPart(BodyPart.RightLeg) && !legGrab.IsHeld(BodyPart.RightLeg));
    }

    // ---------- Притворная смерть ----------

    private void OnDamaged(float amount)
    {
        if (faking)
        {
            woken = true;
            return;
        }
        // Под пилой не притворяется: держат крепко.
        if (fakeUsed || health.HeldBySaw || health.IsDead || IsLatched || physicsOff ||
            health.Health > health.MaxHealth * fakeDeathBelow)
            return;

        fakeUsed = true;
        if (running != null)
            StopCoroutine(running);
        running = StartCoroutine(FakeDeathRoutine());
    }

    // Падает как мёртвый, лежит и вскакивает, когда робот подойдёт или ударит.
    private IEnumerator FakeDeathRoutine()
    {
        faking = true;
        woken = false;
        if (agent != null)
            agent.updateRotation = true;
        var player = FindAnyObjectByType<PlayerHealth>();
        // Сначала быстрый отскок от робота, потом падает.
        yield return HopBack(player != null ? player.transform.position : transform.position + transform.forward);
        if (health.IsDead)
        {
            faking = false;
            running = null;
            yield break;
        }
        woken = false;
        if (AgentReady)
        {
            agent.isStopped = true;
            agent.velocity = Vector3.zero;
        }
        SetSpeed(0f);
        Play(fakeDeathState);
        if (TryGetComponent(out EnemyVoice voice))
            voice.Death();

        float lie = Random.Range(fakeTime.x, fakeTime.y);
        float t = 0f;
        while (t < lie && !health.IsDead && !woken)
        {
            if (t > 0.8f && player != null && !player.IsDead &&
                Vector3.Distance(player.transform.position, transform.position) <= wakeDistance)
                break;
            t += Time.deltaTime;
            yield return null;
        }

        if (health.IsDead)
        {
            faking = false;
            running = null;
            yield break;
        }

        Play(reviveState);
        t = 0f;
        while (t < reviveTime && !health.IsDead)
        {
            if (player != null)
                Face(player.transform.position);
            t += Time.deltaTime;
            yield return null;
        }
        faking = false;

        // Сразу бросается на робота, если до него допрыгнуть.
        if (player != null && !player.IsDead && !health.IsDead && LegFree(player) &&
            Vector3.Distance(player.transform.position, transform.position) <= leapMaxDistance)
        {
            nextLeapTime = Time.time + leapCooldown;
            yield return LeapRoutine(player);
            yield break;
        }
        running = null;
    }

    private void Play(string state)
    {
        if (animator != null && animator.HasState(0, Animator.StringToHash(state)))
            animator.CrossFadeInFixedTime(state, 0.1f, 0, 0f);
    }

    // ---------- Укус ----------

    private IEnumerator BiteRoutine(PlayerHealth player)
    {
        Trigger(biteTrigger, true);
        float t = 0f;
        bool hit = false;
        while (t < biteLength && !Interrupted)
        {
            if (!hit)
                Face(player.transform.position);
            if (!hit && t >= biteHitTime)
            {
                hit = true;
                if (EnemyHit.InReach(transform, player.transform, biteReach, 70f))
                    player.TakeDamage(EnemyHit.Pick(biteWeights, player), biteDamage, transform.position);
            }
            t += Time.deltaTime;
            yield return null;
        }
        running = null;
    }

    // ---------- Кружение и прыжок ----------

    private IEnumerator CircleAndLeap(PlayerHealth player, bool leap)
    {
        Transform target = player.transform;
        float dir = Random.value < 0.5f ? -1f : 1f;
        float duration = Random.Range(circleTime.x, circleTime.y);
        bool rotationWasOn = agent.updateRotation;
        agent.updateRotation = false;

        float t = 0f;
        while (t < duration)
        {
            if (Interrupted || !AgentReady)
                break;

            Vector3 from = transform.position - target.position;
            from.y = 0f;
            if (from.sqrMagnitude < 0.01f)
                from = -target.forward;
            Vector3 next = Quaternion.Euler(0f, dir * circleAngularSpeed * 0.5f, 0f) * from.normalized * circleRadius;

            agent.isStopped = false;
            agent.SetDestination(target.position + next);
            Face(target.position);
            SetSpeed(agent.velocity.magnitude);

            t += Time.deltaTime;
            yield return null;
        }

        agent.updateRotation = rotationWasOn;

        if (!leap || Interrupted || !AgentReady || player.IsDead)
        {
            running = null;
            yield break;
        }

        Vector3 toPlayer = target.position - transform.position;
        toPlayer.y = 0f;
        if (toPlayer.magnitude > leapMaxDistance)
        {
            running = null;
            yield break;
        }

        // Приседание — видно, что сейчас прыгнет.
        agent.isStopped = true;
        SetSpeed(0f);
        windup = true;
        Trigger(crouchTrigger, true);
        t = 0f;
        while (t < crouchTime)
        {
            if (Interrupted)
            {
                windup = false;
                running = null;
                yield break;
            }
            Face(target.position);
            t += Time.deltaTime;
            yield return null;
        }

        windup = false;
        nextLeapTime = Time.time + leapCooldown;
        yield return LeapRoutine(player);
    }

    private IEnumerator LeapRoutine(PlayerHealth player)
    {
        Transform target = player.transform;
        Vector3 start = transform.position;
        Vector3 aim = target.position - start;
        aim.y = 0f;
        float distance = Mathf.Min(aim.magnitude, leapMaxDistance);
        Vector3 forward = aim.sqrMagnitude > 0.001f ? aim.normalized : transform.forward;
        // Прыгаем туда, где робот был в момент прыжка: уворот спасает.
        Vector3 end = start + forward * Mathf.Max(0f, distance - 0.35f);
        end.y = target.position.y;
        // Стена или закрытая дверь на пути: прыжок кончается перед ней.
        clearFrom = start;
        if (EnemyPath.Blocked(start, end, 0f, 0.4f, out float free))
            end = start + forward * Mathf.Max(0f, free - 0.35f);

        Trigger(leapTrigger, false);
        SetPhysics(false);

        float t = 0f;
        while (t < leapTime)
        {
            float k = t / leapTime;
            Vector3 p = Vector3.Lerp(start, end, k);
            p.y += Mathf.Sin(k * Mathf.PI) * leapHeight;
            transform.position = p;
            transform.rotation = Quaternion.LookRotation(forward);
            t += Time.deltaTime;
            yield return null;
        }
        transform.position = end;

        var legGrab = player.GetComponent<PlayerLegGrab>();
        var dodge = player.GetComponent<PlayerDodge>();
        Vector3 offset = target.position - end;
        offset.y = 0f;

        bool landedOn = !health.IsDead && !player.IsDead && offset.magnitude <= latchReach &&
            (dodge == null || !dodge.IsInvulnerable) && legGrab != null;

        if (landedOn && TryLatch(player, legGrab, forward))
        {
            yield return HoldRoutine(player);
            yield break;
        }

        // Промах: приземлился и приходит в себя.
        Trigger(landTrigger, false);
        Land();
        t = 0f;
        while (t < missRecovery && !Interrupted)
        {
            t += Time.deltaTime;
            yield return null;
        }
        running = null;
    }

    // ---------- На ноге ----------

    private bool TryLatch(PlayerHealth player, PlayerLegGrab legGrab, Vector3 approach)
    {
        // Ближняя к Клещу нога, если она свободна, иначе другая.
        Vector3 right = player.transform.right;
        bool fromRight = Vector3.Dot(-approach, right) > 0f;
        BodyPart first = fromRight ? BodyPart.RightLeg : BodyPart.LeftLeg;
        BodyPart second = fromRight ? BodyPart.LeftLeg : BodyPart.RightLeg;

        dropped = false;
        kicked = false;
        if (legGrab.TryLatch(first, OnDropped))
            heldLeg = first;
        else if (legGrab.TryLatch(second, OnDropped))
            heldLeg = second;
        else
            return false;

        heldBy = legGrab;
        SetBool("Latched", true);
        heldCombat = player.GetComponent<RobotCombat>();
        if (heldCombat != null)
            heldCombat.StrikeLanded += OnRobotStrike;
        return true;
    }

    private IEnumerator HoldRoutine(PlayerHealth player)
    {
        Trigger(grabTrigger, true);
        float held = 0f;
        float nextBite = holdBiteInterval * 0.5f;

        while (held < maxHoldTime && !kicked && !dropped && !health.IsDead && !health.IsStunned && !player.IsDead)
        {
            if (held >= nextBite)
            {
                nextBite += holdBiteInterval;
                player.TakeLightHit(heldLeg, holdBiteDamage);
            }
            held += Time.deltaTime;
            yield return null;
        }

        Vector3 away = transform.position - player.transform.position;
        away.y = 0f;
        clearFrom = player.transform.position;
        Unlatch();
        Land();

        if (kicked && !health.IsDead)
        {
            Trigger(shakenTrigger, false);
            health.TakeDamage(kickDamage);
            if (!health.IsDead)
                health.ApplyKnockback(away.sqrMagnitude > 0.001f ? away.normalized : -transform.forward, kickKnockback);
        }

        running = null;
    }

    // Висим на голени, мордой к роботу.
    private void LateUpdate()
    {
        if (heldBy == null)
            return;

        Transform shin = heldBy.Shin(heldLeg);
        Transform robot = heldBy.transform;
        Vector3 out_ = shin.position - robot.position;
        out_.y = 0f;
        Vector3 dir = out_.sqrMagnitude > 0.0004f ? out_.normalized : -robot.forward;
        Vector3 p = shin.position + dir * shinDistance;
        p.y = robot.position.y;
        transform.position = p;
        transform.rotation = Quaternion.LookRotation(-dir);
    }

    private void OnRobotStrike(BodyPart part)
    {
        // Сбрасывает только удар другой ногой.
        if (heldBy != null && PlayerHealth.IsLimb(part) && part != heldLeg &&
            (part == BodyPart.LeftLeg || part == BodyPart.RightLeg))
            kicked = true;
    }

    private void OnDropped()
    {
        dropped = true;
    }

    private void Unlatch()
    {
        SetBool("Latched", false);
        if (heldCombat != null)
            heldCombat.StrikeLanded -= OnRobotStrike;
        heldCombat = null;
        if (heldBy != null)
            heldBy.Release(heldLeg);
        heldBy = null;
    }

    // ---------- Вспомогательное ----------

    private bool AgentReady => agent != null && agent.enabled && agent.isOnNavMesh;

    private bool physicsOff;
    private bool wasKinematic;

    private void SetPhysics(bool on)
    {
        if (!on && !physicsOff)
        {
            physicsOff = true;
            if (agent != null)
                agent.enabled = false;
            if (body != null)
            {
                wasKinematic = body.isKinematic;
                body.isKinematic = true;
            }
            foreach (Collider c in colliders)
                c.enabled = false;
        }
        else if (on && physicsOff)
        {
            physicsOff = false;
            foreach (Collider c in colliders)
                c.enabled = true;
            if (body != null)
                body.isKinematic = wasKinematic;
            if (agent != null && !health.IsDead)
                agent.enabled = true;
        }
    }

    // Точка по нашу сторону стен: отсюда прыгали или здесь стоял робот.
    private Vector3 clearFrom;

    private void Land()
    {
        Vector3 p = transform.position;
        if (NavMesh.SamplePosition(p, out NavMeshHit hit, 2f, NavMesh.AllAreas))
            p = hit.position;
        // Ближайший пол оказался за стеной — приземляемся со своей стороны.
        if (EnemyPath.Blocked(clearFrom, p, 0f, 0.4f, out _) &&
            NavMesh.SamplePosition(clearFrom, out NavMeshHit near, 2f, NavMesh.AllAreas))
            p = near.position;
        transform.position = p;
        transform.rotation = Quaternion.Euler(0f, transform.eulerAngles.y, 0f);
        SetPhysics(true);
        if (AgentReady)
        {
            agent.Warp(p);
            agent.isStopped = true;
        }
    }

    private void Face(Vector3 point)
    {
        Vector3 to = point - transform.position;
        to.y = 0f;
        if (to.sqrMagnitude < 0.0001f)
            return;
        transform.rotation = Quaternion.RotateTowards(
            transform.rotation, Quaternion.LookRotation(to), turnSpeed * Time.deltaTime);
    }

    private void SetBool(string name, bool value)
    {
        if (animator != null && HasParameter(name))
            animator.SetBool(name, value);
    }

    [Header("Подгонка шага")]
    [Tooltip("Скорость по земле у клипа бега и у клипа обхода сбоку, м/с.")]
    [SerializeField] private float runClipSpeed = 3.9f;
    [SerializeField] private float strafeClipSpeed = 2.3f;

    // Бег или обход боком (Strafe: -1 влево, 1 вправо) и темп шага под скорость.
    private void Update()
    {
        if (animator == null || agent == null || !agent.enabled || !HasParameter("MoveRate"))
            return;
        Vector3 v = agent.velocity;
        v.y = 0f;
        float speed = v.magnitude;
        float side = speed > 0.1f ? Vector3.Dot(v / speed, transform.right) : 0f;
        float strafe = Mathf.Abs(side) > 0.6f ? Mathf.Sign(side) : 0f;
        animator.SetFloat("Strafe", strafe, 0.1f, Time.deltaTime);
        float clip = strafe != 0f ? strafeClipSpeed : runClipSpeed;
        animator.SetFloat("MoveRate", Mathf.Clamp(speed / clip, 0.4f, 2f));
    }

    private void SetSpeed(float speed)
    {
        if (animator != null && HasParameter("Speed"))
            animator.SetFloat("Speed", speed);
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

    // Клип атаки зомби зовёт DealDamage событием. Урон Клещ считает сам.
    public void DealDamage()
    {
    }

    // На ноге и в прыжке Клещ от ударов не вздрагивает.
    public bool Interrupt()
    {
        if (IsLatched || physicsOff || faking)
            return false;
        windup = false;
        countering = false;
        if (running != null)
            StopCoroutine(running);
        running = null;
        if (agent != null)
            agent.updateRotation = true;
        return true;
    }

    // Ответ на серию ударов: отскок назад, его не сбить.
    public bool TryCounter(PlayerHealth player)
    {
        if (IsLatched || physicsOff || faking || health.IsDead || !AgentReady)
            return false;
        if (running != null)
            StopCoroutine(running);
        windup = false;
        countering = true;
        running = StartCoroutine(CounterRoutine(player));
        return true;
    }

    private IEnumerator CounterRoutine(PlayerHealth player)
    {
        yield return HopBack(player != null ? player.transform.position : transform.position + transform.forward);
        countering = false;
        running = null;
    }

    // Быстрый прыжок назад от точки from, лицом к ней.
    private IEnumerator HopBack(Vector3 from)
    {
        if (agent != null)
            agent.updateRotation = false;
        Vector3 away = transform.position - from;
        away.y = 0f;
        away = away.sqrMagnitude > 0.001f ? away.normalized : -transform.forward;
        float distance = hopDistance;
        if (AgentReady && NavMesh.Raycast(transform.position, transform.position + away * distance, out NavMeshHit edge, NavMesh.AllAreas))
            distance = Mathf.Max(0f, edge.distance - 0.2f);
        if (EnemyPath.Blocked(transform.position, transform.position + away * distance, 0f, 0.4f, out float free))
            distance = Mathf.Max(0f, free - 0.4f);
        if (AgentReady)
        {
            agent.isStopped = true;
            agent.velocity = Vector3.zero;
        }
        SetSpeed(0f);
        Trigger(leapTrigger, false);
        transform.rotation = Quaternion.LookRotation(-away);

        // Интерполяция кинематического тела съедает ручное движение (как у рывков).
        RigidbodyInterpolation interpolation = body != null ? body.interpolation : RigidbodyInterpolation.None;
        if (body != null)
            body.interpolation = RigidbodyInterpolation.None;
        Transform model = animator != null ? animator.transform : null;
        float baseY = model != null ? model.localPosition.y : 0f;
        float t = 0f, moved = 0f;
        while (t < hopTime && !health.IsDead)
        {
            t += Time.deltaTime;
            float k = Mathf.Clamp01(t / hopTime);
            float target = distance * Mathf.Sin(k * Mathf.PI * 0.5f);
            if (AgentReady)
                agent.Move(away * (target - moved));
            moved = target;
            if (model != null)
            {
                Vector3 lp = model.localPosition;
                lp.y = baseY + Mathf.Sin(k * Mathf.PI) * hopHeight;
                model.localPosition = lp;
            }
            yield return null;
        }
        if (model != null)
        {
            Vector3 lp = model.localPosition;
            lp.y = baseY;
            model.localPosition = lp;
        }
        if (body != null)
            body.interpolation = interpolation;
        Trigger(landTrigger, false);
        if (agent != null)
            agent.updateRotation = true;
    }

    private void OnDisable()
    {
        faking = false;
        windup = false;
        countering = false;
        Unlatch();
        if (physicsOff)
            SetPhysics(true);
        running = null;
    }
}
