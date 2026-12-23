using System;
using System.Collections;
using UnityEngine;

// Атаки, которыми враг управляет сам (вместо одного триггера Attack).
// RoomEnemy подводит врага к игроку и спрашивает, можно ли атаковать.
public interface IEnemyAttacks
{
    // Идёт атака или захват: RoomEnemy в это время врага не двигает.
    bool Busy { get; }

    // Начать атаку, если сейчас можно. true — атака началась.
    bool TryAttack(PlayerHealth player);

    // Враг вздрогнул от удара: прервать атаку. false — сейчас вздрагивать нельзя
    // (в прыжке, на ноге робота, при смене фазы).
    bool Interrupt();

    // Враг уже замахнулся: удар рукой его не сбивает (ногой — может).
    bool HasAttackArmor { get; }

    // Идёт ответная атака с бронёй: её не сбить ничем.
    bool Countering { get; }

    // Лимит оглушений исчерпан: ответная атака с бронёй. true — начата.
    bool TryCounter(PlayerHealth player);

    // Пила держит врага: прервать всё, даже ответную атаку. false — держать нельзя.
    bool Halt();

    // Враг открыт после своего рывка: любой удар его оглушает.
    bool Exposed { get; }
}

// Сборщик: удар сверху механической рукой, удар плечом и захват.
// Время ударов задаётся здесь, а не событиями анимации,
// поэтому подходит любая модель, пока своей нет.
[RequireComponent(typeof(ZombieHealth))]
public class CollectorAttacks : MonoBehaviour, IEnemyAttacks
{
    [Serializable]
    public class Attack
    {
        public string trigger;
        [Tooltip("Длина всей атаки, с.")]
        public float length = 1.4f;
        [Tooltip("Момент удара от начала, с.")]
        public float hitTime = 0.7f;
        [Tooltip("До какого момента враг доворачивается к игроку, с.")]
        public float trackUntil = 0.5f;
        public float reach = 1.6f;
        public float angle = 70f;
        public float damage = 20f;
        [Tooltip("Отталкивание робота в блоке, м.")]
        public float blockKnockback;
        [Tooltip("Отталкивание робота без блока, м.")]
        public float push;
        public HitWeights weights = new HitWeights(10f, 50f, 40f, 0f);
        [Tooltip("Относительный шанс выбрать эту атаку.")]
        public float chance = 1f;
    }

    [Header("Удары")]
    [SerializeField] private Attack overhead = new Attack
    {
        trigger = "Overhead", length = 1.8f, hitTime = 1.0f, trackUntil = 0.7f, reach = 1.8f,
        damage = 30f, blockKnockback = 1.2f, push = 0.6f,
        weights = new HitWeights(30f, 40f, 30f, 0f), chance = 1f
    };
    [SerializeField] private Attack shoulder = new Attack
    {
        trigger = "Shoulder", length = 1.1f, hitTime = 0.45f, trackUntil = 0.35f, reach = 1.5f,
        damage = 14f, blockKnockback = 1.4f, push = 1.6f,
        weights = new HitWeights(0f, 60f, 40f, 0f), chance = 1f
    };

    [Header("Захват")]
    [SerializeField] private string grabTrigger = "GrabReach";
    [SerializeField] private string holdTrigger = "GrabHold";
    [SerializeField] private string throwTrigger = "Throw";
    [SerializeField] private string breakTrigger = "GrabBreak";
    [Tooltip("Рывок перед захватом: в это время можно увернуться, с.")]
    [SerializeField] private float grabTime = 0.65f;
    [SerializeField] private float grabReach = 1.4f;
    [SerializeField] private float grabAngle = 60f;
    [Tooltip("Восстановление после промаха захватом, с.")]
    [SerializeField] private float grabMissRecovery = 0.9f;
    [Tooltip("Относительный шанс выбрать захват, когда он готов.")]
    [SerializeField] private float grabChance = 0.8f;
    [SerializeField] private float grabCooldown = 7f;
    [Tooltip("На каком расстоянии перед собой Сборщик держит робота, м.")]
    [SerializeField] private float holdDistance = 0.75f;
    [Tooltip("Сколько держит, прежде чем бросить, с.")]
    [SerializeField] private float holdDuration = 3f;
    [Tooltip("Сколько нажатий ЛКМ / ПКМ нужно, чтобы вырваться.")]
    [SerializeField] private int pressesToEscape = 6;
    [SerializeField] private float squeezeInterval = 0.6f;
    [SerializeField] private float squeezeDamage = 4f;
    [SerializeField] private HitWeights squeezeWeights = new HitWeights(0f, 40f, 60f, 0f);
    [Tooltip("Момент броска от начала анимации броска, с.")]
    [SerializeField] private float throwHitTime = 0.4f;
    [SerializeField] private float throwLength = 1.1f;
    [SerializeField] private float throwDamage = 25f;
    [SerializeField] private float throwDistance = 2.5f;
    [Tooltip("Сколько Сборщик шатается, когда робот вырвался, с.")]
    [SerializeField] private float breakStun = 1.3f;

    [SerializeField] private float turnSpeed = 300f;

    [Header("Анимация ходьбы")]
    [Tooltip("С какой скоростью идёт клип ходьбы при скорости 1, м/с: по ней подгоняется шаг.")]
    [SerializeField] private float walkClipSpeed = 0.68f;
    [SerializeField] private string walkRateParameter = "WalkRate";

    private ZombieHealth health;
    private Animator animator;
    private EnemyVoice voice;
    private Coroutine running;
    private PlayerGrab heldGrab;
    private float nextGrabTime;
    private bool escaped;

    public bool Busy => running != null;
    public bool HasAttackArmor => windup;
    public bool Countering => countering;
    public bool Exposed => false;
    public bool Halt() => Interrupt();
    private bool windup;
    private bool countering;
    public bool IsHolding => heldGrab != null && heldGrab.IsGrabbed;

    private void Awake()
    {
        health = GetComponent<ZombieHealth>();
        animator = GetComponentInChildren<Animator>();
        voice = GetComponent<EnemyVoice>();
        nextGrabTime = Time.time + 2f;
    }

    private void Start()
    {
        hasWalkRate = animator != null && HasParameter(walkRateParameter);
        agent = GetComponent<UnityEngine.AI.NavMeshAgent>();
    }

    // Шаг в анимации совпадает со скоростью движения: ноги не скользят.
    private void Update()
    {
        if (!hasWalkRate || agent == null || !agent.enabled)
            return;
        float rate = agent.velocity.magnitude / Mathf.Max(0.01f, walkClipSpeed);
        animator.SetFloat(walkRateParameter, Mathf.Clamp(rate, 0.5f, 2.5f));
    }

    private bool hasWalkRate;
    private UnityEngine.AI.NavMeshAgent agent;

    public bool TryAttack(PlayerHealth player)
    {
        if (Busy || player == null || player.IsDead || Interrupted)
            return false;

        Transform target = player.transform;
        float o = EnemyHit.InReach(transform, target, overhead.reach, 180f) ? overhead.chance : 0f;
        float s = EnemyHit.InReach(transform, target, shoulder.reach, 180f) ? shoulder.chance : 0f;
        float g = Time.time >= nextGrabTime && EnemyHit.InReach(transform, target, grabReach, 180f) &&
            player.GetComponent<PlayerGrab>() != null ? grabChance : 0f;

        float total = o + s + g;
        if (total <= 0f)
            return false;

        float r = UnityEngine.Random.value * total;
        if (r < g)
            running = StartCoroutine(GrabRoutine(player));
        else if (r < g + o)
            running = StartCoroutine(StrikeRoutine(overhead, player));
        else
            running = StartCoroutine(StrikeRoutine(shoulder, player));

        if (voice != null)
            voice.Attack();
        return true;
    }

    private bool Interrupted => health.IsDead || health.IsKnockedBack || health.IsStunned;

    private IEnumerator StrikeRoutine(Attack a, PlayerHealth player)
    {
        Trigger(a.trigger, true);
        windup = true;
        float t = 0f;
        bool hit = false;

        while (t < a.length)
        {
            if (Interrupted)
                break;

            if (t < a.trackUntil)
                Face(player.transform.position);

            if (!hit && t >= a.hitTime)
            {
                hit = true;
                windup = false;
                if (EnemyHit.InReach(transform, player.transform, a.reach, a.angle))
                    Hit(player, a.damage, a.weights, a.blockKnockback, a.push);
            }

            t += Time.deltaTime;
            yield return null;
        }

        windup = false;
        countering = false;
        running = null;
    }

    private IEnumerator GrabRoutine(PlayerHealth player)
    {
        nextGrabTime = Time.time + grabCooldown;
        Trigger(grabTrigger, true);

        // Рывок: Сборщик тянется к роботу, уворот спасает.
        float t = 0f;
        while (t < grabTime)
        {
            if (Interrupted)
            {
                running = null;
                yield break;
            }
            Face(player.transform.position);
            t += Time.deltaTime;
            yield return null;
        }

        var grab = player.GetComponent<PlayerGrab>();
        var dodge = player.GetComponent<PlayerDodge>();
        bool caught = EnemyHit.InReach(transform, player.transform, grabReach, grabAngle) &&
            (dodge == null || !dodge.IsInvulnerable) &&
            grab != null && grab.TryGrab(transform, holdDistance, pressesToEscape, OnEscaped);

        if (!caught)
        {
            yield return Wait(grabMissRecovery);
            running = null;
            yield break;
        }

        heldGrab = grab;
        SetHolding(true);
        escaped = false;
        Trigger(holdTrigger, false);

        float held = 0f;
        float nextSqueeze = squeezeInterval;
        while (held < holdDuration)
        {
            if (Interrupted || !grab.IsGrabbed)
                break;

            if (held >= nextSqueeze)
            {
                nextSqueeze += squeezeInterval;
                player.TakeDamage(EnemyHit.Pick(squeezeWeights, player), squeezeDamage);
            }

            held += Time.deltaTime;
            yield return null;
        }

        if (escaped)
        {
            // Робот вырвался: Сборщик шатается и не атакует, можно бить.
            heldGrab = null;
            SetHolding(false);
            if (HasParameter(breakTrigger))
            {
                Trigger(breakTrigger, false);
                yield return Wait(breakStun);
            }
            else
            {
                // Без своей анимации — просто замирает.
                health.Stun(breakStun);
            }
            running = null;
            yield break;
        }

        if (Interrupted || !grab.IsGrabbed)
        {
            ReleaseHeld();
            running = null;
            yield break;
        }

        // Не вырвался — бросок.
        Trigger(throwTrigger, true);
        t = 0f;
        bool thrown = false;
        while (t < throwLength)
        {
            if (Interrupted && !thrown)
                break;

            if (!thrown && t >= throwHitTime)
            {
                thrown = true;
                ReleaseHeld();
                player.TakeDamage(BodyPart.Torso, throwDamage);
                var block = player.GetComponent<PlayerBlock>();
                if (block != null)
                    block.Push(transform.position, throwDistance);
            }

            t += Time.deltaTime;
            yield return null;
        }

        ReleaseHeld();
        running = null;
    }

    private void OnEscaped()
    {
        escaped = true;
    }

    // Флаг для аниматора: держит ли он сейчас робота (иначе выходит из позы захвата).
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
        var block = player.GetComponent<PlayerBlock>();
        bool blocking = block != null && block.IsBlocking;

        player.TakeDamage(EnemyHit.Pick(weights, player), damage, transform.position, blockKnockback);

        // Без блока сильный удар тоже отбрасывает (в блоке это делает сам блок).
        if (!blocking && push > 0f && block != null && !player.IsDead &&
            !player.HasHyperArmor)
        {
            var dodge = player.GetComponent<PlayerDodge>();
            if (dodge == null || !dodge.IsInvulnerable)
                block.Push(transform.position, push);
        }
    }

    private IEnumerator Wait(float seconds)
    {
        float t = 0f;
        while (t < seconds && !Interrupted)
        {
            t += Time.deltaTime;
            yield return null;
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

    // Своей модели пока нет: если в аниматоре нет нужного триггера,
    // атаки играют общий Attack, а удержание и вырывание — ничего.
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

    // Клип атаки зомби зовёт DealDamage событием. Урон Сборщик считает сам.
    public void DealDamage()
    {
    }

    public bool Interrupt()
    {
        if (running != null)
            StopCoroutine(running);
        running = null;
        windup = false;
        countering = false;
        ReleaseHeld();
        return true;
    }

    // Ответ на серию ударов: удар плечом с бронёй, если робот рядом.
    public bool TryCounter(PlayerHealth player)
    {
        if (player == null || player.IsDead || health.IsDead || IsHolding)
            return false;
        if (!EnemyHit.InReach(transform, player.transform, shoulder.reach + 0.4f, 180f))
            return false;
        Interrupt();
        countering = true;
        running = StartCoroutine(StrikeRoutine(shoulder, player));
        if (voice != null)
            voice.Attack();
        return true;
    }

    private void OnDisable()
    {
        ReleaseHeld();
        running = null;
    }
}
