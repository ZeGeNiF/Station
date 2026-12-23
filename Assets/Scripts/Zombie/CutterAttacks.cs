using System;
using System.Collections;
using UnityEngine;
using UnityEngine.AI;

// Резак: широкий удар клинком, двойной удар, рывок издалека
// и удар хвостом по кругу, если робот зашёл сбоку или сзади.
[RequireComponent(typeof(ZombieHealth))]
public class CutterAttacks : MonoBehaviour, IEnemyAttacks
{
    [Serializable]
    public class Swing
    {
        public string trigger;
        public float length = 1.5f;
        [Tooltip("Моменты ударов от начала, с (у двойного — два).")]
        public float[] hitTimes = { 0.7f };
        [Tooltip("До какого момента доворачивается к роботу, с.")]
        public float trackUntil = 0.5f;
        public float reach = 2.4f;
        [Tooltip("Насколько робот может быть в стороне от взгляда, градусы (180 — со всех сторон).")]
        public float angle = 70f;
        public float damage = 25f;
        public float blockKnockback;
        public float push;
        public HitWeights weights = new HitWeights(10f, 45f, 45f, 0f);
        public float chance = 1f;
    }

    [Header("Удары вблизи")]
    [SerializeField] private Swing sweep = new Swing
    {
        trigger = "Sweep", length = 1.5f, hitTimes = new[] { 0.7f }, trackUntil = 0.5f,
        reach = 2.4f, angle = 75f, damage = 28f, blockKnockback = 1.0f, push = 0.8f,
        weights = new HitWeights(10f, 45f, 45f, 0f), chance = 1f
    };
    [SerializeField] private Swing doubleStrike = new Swing
    {
        trigger = "DoubleStrike", length = 1.6f, hitTimes = new[] { 0.45f, 0.9f }, trackUntil = 0.8f,
        reach = 2.2f, angle = 50f, damage = 16f, blockKnockback = 0.4f, push = 0f,
        weights = new HitWeights(10f, 45f, 45f, 0f), chance = 1f
    };
    [SerializeField] private Swing tailSweep = new Swing
    {
        trigger = "TailSweep", length = 1.6f, hitTimes = new[] { 0.75f }, trackUntil = 0f,
        reach = 2.8f, angle = 180f, damage = 20f, blockKnockback = 0.8f, push = 1.2f,
        weights = new HitWeights(0f, 25f, 15f, 60f), chance = 0.3f
    };
    [Tooltip("Если робот дальше этого угла от взгляда (сбоку или сзади) — бьёт хвостом.")]
    [SerializeField] private float behindAngle = 70f;
    [SerializeField] private float tailCooldown = 4f;
    [Tooltip("Робот подошёл ближе этого — крутится хвостом и отталкивает его, м.")]
    [SerializeField] private float closeSpinRange = 2f;
    [Tooltip("После рывка не крутится, пока не потеряет столько здоровья.")]
    [SerializeField] private float spinUnlockDamage = 100f;
    [Tooltip("Если после рывка его не бьют столько секунд, хвост снова доступен.")]
    [SerializeField] private float spinLockTime = 2f;

    [Header("Рывок")]
    [SerializeField] private string dashWindupTrigger = "DashWindup";
    [SerializeField] private string dashTrigger = "Dash";
    [SerializeField] private string dashEndTrigger = "DashEnd";
    [SerializeField] private Vector2 dashRange = new Vector2(3.5f, 8f);
    [Tooltip("Замах перед рывком: время увернуться или отойти, с.")]
    [SerializeField] private float dashWindup = 0.55f;
    [SerializeField] private float dashSpeed = 11f;
    [Tooltip("Насколько рывок пролетает дальше места, где был робот, м.")]
    [SerializeField] private float dashOvershoot = 1.5f;
    [Tooltip("Насколько впереди края тела рывок задевает робота, м.")]
    [SerializeField] private float dashHitRadius = 0.7f;
    [Tooltip("Ширина рывка в каждую сторону от линии движения, м.")]
    [SerializeField] private float dashHalfWidth = 0.6f;
    [SerializeField] private float dashDamage = 30f;
    [SerializeField] private float dashPush = 2.5f;
    [SerializeField] private float dashBlockKnockback = 2.0f;
    [SerializeField] private HitWeights dashWeights = new HitWeights(10f, 50f, 40f, 0f);
    [Tooltip("Сколько Резак приходит в себя после рывка — окно для атаки, с.")]
    [SerializeField] private float dashRecovery = 1.2f;
    [SerializeField] private float dashCooldown = 6f;

    [SerializeField] private float turnSpeed = 240f;

    private ZombieHealth health;
    private RoomEnemy roomEnemy;
    private NavMeshAgent agent;
    private Animator animator;
    private EnemyVoice voice;
    private Coroutine running;
    private float nextTailTime;
    private Rigidbody rbody;
    private RigidbodyInterpolation baseInterpolation;
    private bool defending;
    private float nextDashTime;

    public bool Busy => running != null;
    public bool HasAttackArmor => running != null && !exposed;
    public bool Countering => defending;
    // Приходит в себя после рывка: первый же удар оглушает.
    public bool Exposed => exposed;
    private bool exposed;

    // Сам хвост вокруг себя пилой не остановить: он для того и нужен, чтобы отогнать робота.
    public bool Halt()
    {
        if (defending)
            return false;
        StopRunning();
        return true;
    }

    private void Awake()
    {
        health = GetComponent<ZombieHealth>();
        roomEnemy = GetComponent<RoomEnemy>();
        health.Damaged += OnDamaged;
        agent = GetComponent<NavMeshAgent>();
        animator = GetComponentInChildren<Animator>();
        voice = GetComponent<EnemyVoice>();
        nextDashTime = Time.time + 1.5f;
        rbody = GetComponent<Rigidbody>();
        if (rbody != null)
            baseInterpolation = rbody.interpolation;
    }

    private bool Interrupted => health.IsDead || health.IsKnockedBack || health.IsStunned;

    private float spinLockedUntil = -1f;
    private float spinUnlockHealth;

    // Только что был рывок: роботу дают время побить его.
    private bool SpinLocked => Time.time < spinLockedUntil && health.Health > spinUnlockHealth;

    private void OnDamaged(float amount)
    {
        if (SpinLocked)
            spinLockedUntil = Mathf.Max(spinLockedUntil, Time.time + spinLockTime);
    }

    public bool TryAttack(PlayerHealth player)
    {
        if (Busy || player == null || player.IsDead || Interrupted)
            return false;

        Transform target = player.transform;
        Vector3 to = target.position - transform.position;
        to.y = 0f;
        float distance = to.magnitude;
        float off = to.sqrMagnitude > 0.001f ? Vector3.Angle(transform.forward, to) : 0f;

        Swing chosen = null;

        // Робот вплотную — хвост вокруг себя, чтобы оттолкнуть. Его ничем не сбить.
        if (distance <= closeSpinRange && Time.time >= nextTailTime && !SpinLocked)
        {
            nextTailTime = Time.time + tailCooldown;
            running = StartCoroutine(Defense(SwingRoutine(tailSweep, player)));
            if (voice != null)
                voice.Attack();
            return true;
        }

        if (distance <= Mathf.Max(sweep.reach, doubleStrike.reach))
        {
            // Робот сбоку или сзади — сначала развернуться к нему.
            if (off > behindAngle)
            {
                Face(target.position);
                return false;
            }
            float s = distance <= sweep.reach ? sweep.chance : 0f;
            float d = distance <= doubleStrike.reach ? doubleStrike.chance : 0f;
            float r = UnityEngine.Random.value * (s + d);
            chosen = r < s ? sweep : doubleStrike;
        }

        if (chosen != null)
        {
            running = StartCoroutine(SwingRoutine(chosen, player));
        }
        else if (distance >= dashRange.x && distance <= dashRange.y && Time.time >= nextDashTime && AgentReady &&
            EnemyPath.ClearForDash(transform.position, target.position, agent.radius * transform.lossyScale.x))
        {
            nextDashTime = Time.time + dashCooldown;
            running = StartCoroutine(DashRoutine(player));
        }
        else
        {
            return false;
        }

        if (voice != null)
            voice.Attack();
        return true;
    }

    private IEnumerator SwingRoutine(Swing a, PlayerHealth player)
    {
        Trigger(a.trigger, true);
        float t = 0f;
        int next = 0;

        while (t < a.length)
        {
            if (Interrupted)
                break;

            if (t < a.trackUntil)
                Face(player.transform.position);

            if (next < a.hitTimes.Length && t >= a.hitTimes[next])
            {
                next++;
                if (EnemyHit.InReach(transform, player.transform, a.reach, a.angle))
                    Hit(player, a.damage, a.weights, a.blockKnockback, a.push);
            }

            t += Time.deltaTime;
            yield return null;
        }

        running = null;
    }

    private IEnumerator DashRoutine(PlayerHealth player)
    {
        Transform target = player.transform;
        agent.isStopped = true;
        Trigger(dashWindupTrigger, true);

        // Замах: смотрит на робота, но направление рывка запоминается в конце.
        float t = 0f;
        while (t < dashWindup)
        {
            if (Interrupted)
            {
                running = null;
                yield break;
            }
            Face(target.position);
            t += Time.deltaTime;
            yield return null;
        }

        Vector3 to = target.position - transform.position;
        to.y = 0f;
        Vector3 dir = to.sqrMagnitude > 0.001f ? to.normalized : transform.forward;
        float distance = Mathf.Min(to.magnitude + dashOvershoot, dashRange.y + dashOvershoot);
        transform.rotation = Quaternion.LookRotation(dir);

        Trigger(dashTrigger, false);
        // Сглаживание физического тела откатывает ручное перемещение — на время рывка выключаем.
        RigidbodyInterpolation interpolation = rbody != null ? rbody.interpolation : RigidbodyInterpolation.None;
        if (rbody != null)
            rbody.interpolation = RigidbodyInterpolation.None;
        bool hit = false;
        float travelled = 0f;
        while (travelled < distance && !Interrupted && AgentReady)
        {
            float step = dashSpeed * Time.deltaTime;
            Vector3 from = transform.position;
            Vector3 to2 = from + dir * step;
            // Рывок идёт по полу навигации и останавливается у стен.
            bool blocked = NavMesh.Raycast(from, to2, out NavMeshHit wall, NavMesh.AllAreas);
            if (blocked)
                to2 = wall.position;
            // За пределы комнаты (в проём двери) рывок не выносит.
            if (roomEnemy != null && roomEnemy.LeavesRoom(from, to2 + dir * (agent.radius * transform.lossyScale.x)))
            {
                blocked = true;
                to2 = from;
            }
            transform.position = to2;
            if (rbody != null)
                rbody.position = to2;
            agent.nextPosition = to2;
            float moved = Vector3.Distance(from, to2);
            travelled += step;

            if (!hit)
            {
                Vector3 rel = target.position - transform.position;
                rel.y = 0f;
                // От края тела Резака, а не от центра.
                float body = agent.radius * transform.lossyScale.x;
                var dodge = player.GetComponent<PlayerDodge>();
                if (EnemyHit.InDashPath(transform.position, dir, target.position, body + dashHitRadius, dashHalfWidth) &&
                    (dodge == null || !dodge.IsInvulnerable))
                {
                    hit = true;
                    Hit(player, dashDamage, dashWeights, dashBlockKnockback, dashPush);
                    break;
                }
            }

            // Упёрся в стену.
            if (blocked || moved < step * 0.2f)
                break;

            yield return null;
        }

        if (rbody != null)
            rbody.interpolation = interpolation;

        Trigger(dashEndTrigger, false);
        exposed = true;
        spinUnlockHealth = health.Health - spinUnlockDamage;
        spinLockedUntil = Time.time + dashRecovery + spinLockTime;
        t = 0f;
        while (t < dashRecovery && !Interrupted)
        {
            t += Time.deltaTime;
            yield return null;
        }

        exposed = false;
        running = null;
    }

    private void Hit(PlayerHealth player, float damage, HitWeights weights, float blockKnockback, float push)
    {
        var block = player.GetComponent<PlayerBlock>();
        bool blocking = block != null && block.IsBlocking;

        player.TakeDamage(EnemyHit.Pick(weights, player), damage, transform.position, blockKnockback);

        if (!blocking && push > 0f && block != null && !player.IsDead && !player.HasHyperArmor)
        {
            var dodge = player.GetComponent<PlayerDodge>();
            if (dodge == null || !dodge.IsInvulnerable)
                block.Push(transform.position, push);
        }
    }

    [Header("Подгонка шага")]
    [Tooltip("Скорость по земле у клипов ходьбы и бега, м/с.")]
    [SerializeField] private float walkClipSpeed = 1.15f;
    [SerializeField] private float runClipSpeed = 4.38f;

    // Ходьба и бег смешиваются по скорости, темп шага — под скорость движения.
    private void Update()
    {
        if (animator == null || agent == null || !agent.enabled || !HasParameter("MoveRate"))
            return;
        float speed = agent.velocity.magnitude;
        float k = Mathf.InverseLerp(walkClipSpeed, runClipSpeed, speed);
        float clip = Mathf.Lerp(walkClipSpeed, runClipSpeed, k);
        animator.SetFloat("MoveRate", Mathf.Clamp(speed / clip, 0.5f, 1.6f));
    }

    private bool AgentReady => agent != null && agent.enabled && agent.isOnNavMesh;

    private void Face(Vector3 point)
    {
        Vector3 to = point - transform.position;
        to.y = 0f;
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

    // Клип атаки зомби зовёт DealDamage событием. Урон Резак считает сам.
    public void DealDamage()
    {
    }

    // Удар по Резаку: прерывает атаку. Во время защитного хвоста не вздрагивает.
    public bool Interrupt()
    {
        if (defending)
            return false;
        StopRunning();
        return true;
    }

    // Стойка пробита и робот бьёт дальше — резкий выход из вздрагивания в хвост вокруг себя (гипер-армор).
    public bool TryCounter(PlayerHealth player)
    {
        if (defending)
            return true;
        if (player == null || player.IsDead || health.IsDead || SpinLocked)
            return false;
        Vector3 to = player.transform.position - transform.position;
        to.y = 0f;
        if (to.magnitude > tailSweep.reach)
            return false;
        StopRunning();
        nextTailTime = Time.time + tailCooldown;
        running = StartCoroutine(Defense(SwingRoutine(tailSweep, player)));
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
        exposed = false;
        if (rbody != null)
            rbody.interpolation = baseInterpolation;
    }

    private void OnDisable()
    {
        running = null;
        defending = false;
        exposed = false;
    }
}
