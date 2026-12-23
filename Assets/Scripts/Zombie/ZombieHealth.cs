using System.Collections;
using UnityEngine;
using UnityEngine.AI;

// Чем ударили врага: от этого зависит, сбивает ли удар замах.
public enum HitKind { Other, Arm, Kick, Saw }

public class ZombieHealth : MonoBehaviour
{
    [Header("Здоровье")]
    [SerializeField] private float maxHealth = 100f;

    [Header("Смерть")]
    [SerializeField] private string deathTrigger = "Die";
    [SerializeField] private float deathAnimationDuration = 2f;
    [SerializeField] private bool desroyAfterDearh = true;

    [Header("Реакция на удар")]
    [SerializeField] private string hitState = "Hit";
    [Tooltip("Сколько длится вздрагивание. 0 — по длине клипа Hit.")]
    [SerializeField] private float flinchTime = 0f;
    [SerializeField] private string deathState = "Death";

    [Header("Оглушение")]
    [Tooltip("Сколько полных оглушений подряд враг терпит, потом отвечает атакой с бронёй.")]
    [SerializeField] private int maxStuns = 2;
    [Tooltip("Без ударов столько секунд — счётчик оглушений сбрасывается.")]
    [SerializeField] private float stunResetDelay = 2f;
    [Tooltip("Удар ногой сбивает замах (рукой — никогда).")]
    [SerializeField] private bool canBeInterruptedByKick = true;
    [Tooltip("Элита и боссы: удары только вспыхивают, пока не пробита полоска стойкости.")]
    [SerializeField] private bool usesPoiseBar = false;
    [SerializeField] private float maxPoise = 60f;
    [Tooltip("Сколько враг шатается, когда стойка пробита, с.")]
    [SerializeField] private float poiseBreakTime = 1.2f;
    [Tooltip("Постоянная броня босса: добивание не отбрасывает и не оглушает сверх стойки.")]
    [SerializeField] private bool bossArmor = false;
    [Tooltip("Сколько секунд терпит пилу, потом отвечает атакой с бронёй. 0 — пила держит до конца.")]
    [SerializeField] private float sawPatience = 0f;

    [Header("Отталкивание от выстрелов")]
    [SerializeField] private float knockbackImpulse = 3f;
    [SerializeField] private float knockbackDuration = 0.25f;
    [Tooltip("Какая доля толчка доходит до врага: 1 — весь, у тяжёлых меньше.")]
    [SerializeField, Range(0f, 1f)] private float knockbackScale = 1f;
    [Tooltip("Какую долю своей силы отлетевший враг передаёт тому, в кого врезался.")]
    [SerializeField, Range(0f, 1f)] private float bumpTransfer = 0.6f;
    [SerializeField] private float navMeshSearchRadius = 5f;

    private float currentHealth;
    private Animator animator;
    private NavMeshAgent agent;
    private Rigidbody rb;
    private ZombieChase zombieChase;
    private ZombieAttack zombieAttack;
    private Coroutine knockbackCoroutine;

    // Дольше промежутка между тиками пилы, чтобы стан не прерывался.
    private const float sawHoldTime = 0.45f;
    // Слабее этого толчок дальше не передаётся.
    private const float minBump = 0.15f;
    private static readonly System.Collections.Generic.List<ZombieHealth> all =
        new System.Collections.Generic.List<ZombieHealth>();

    public static System.Collections.Generic.IReadOnlyList<ZombieHealth> All => all;

    // Стоит в тёмной камере содержания, игроку его не видно.
    public bool Covered { get; private set; }
    private FadeObject fade;

    public void SetCovered(bool value)
    {
        if (Covered == value)
            return;
        Covered = value;
        if (fade == null)
            fade = GetComponentInChildren<FadeObject>(true);
        if (fade != null)
            fade.SetCovered(value);
    }

    private void OnEnable() => all.Add(this);
    private void OnDisable() => all.Remove(this);

    public bool IsDead { get; private set; }
    public float Health => currentHealth;
    public float MaxHealth => maxHealth;

    // Бессмертие на время (босс при смене фазы).
    public bool Invulnerable { get; set; }

    // Сколько урона пришло (уже после всех множителей).
    public event System.Action<float> Damaged;
    public bool IsKnockedBack { get; private set; }

    // Прямо сейчас его держит пила.
    public bool HeldBySaw => Time.time < sawHeldUntil;
    private float sawHeldUntil = -1f;
    private float lastSawTime = -100f;
    private float sawnFor;

    // Стан: враг замирает на месте, не ходит и не бьёт.
    public bool IsStunned => !IsDead && (Time.time < stunnedUntil || Time.time < flinchUntil);

    // Вздрагивает от удара: ничего не делает, пока не доиграет клип Hit.
    public bool IsFlinching => !IsDead && Time.time < flinchUntil;
    private float flinchUntil = -1f;
    private bool flinchApplied;
    private IEnemyAttacks attacks;
    private PlayerHealth player;
    private float stunnedUntil = -1f;
    private bool stunApplied;
    private int stunCount;
    private float lastHitTime = -100f;
    private float currentPoise;
    private bool staggered;
    private bool countered;
    private HitFlash flash;

    public int StunCount => stunCount;
    public float Poise => currentPoise;
    public float MaxPoise => maxPoise;
    public bool UsesPoise => usesPoiseBar;

    public void Stun(float duration)
    {
        if (IsDead || duration <= 0f)
            return;

        stunnedUntil = Mathf.Max(stunnedUntil, Time.time + duration);

        if (stunApplied)
            return;
        stunApplied = true;

        if (agent != null && agent.enabled && agent.isOnNavMesh)
        {
            agent.isStopped = true;
            agent.velocity = Vector3.zero;
        }

        if (animator != null)
        {
            // Замороженная анимация заодно не даст сработать удару по событию.
            animator.ResetTrigger("Attack");
            animator.SetFloat("Speed", 0f);
            animator.speed = 0f;
        }
    }

    private void Update()
    {
        if (countered && (attacks == null || !attacks.Countering))
        {
            countered = false;
            stunCount = 0;
        }
        if (staggered && !IsFlinching)
            staggered = false;

        if (flinchApplied && !IsFlinching)
        {
            flinchApplied = false;
            if (!IsDead && !IsStunned && !IsKnockedBack && agent != null && agent.enabled && agent.isOnNavMesh)
                agent.isStopped = false;
        }

        if (stunApplied && !IsStunned)
        {
            stunApplied = false;
            if (animator != null)
                animator.speed = 1f;
            if (!IsDead && agent != null && agent.enabled && agent.isOnNavMesh)
                agent.isStopped = false;
        }
    }

    private void Awake()
    {
        currentHealth = maxHealth;
        currentPoise = maxPoise;

        animator = GetComponentInChildren<Animator>();
        agent = GetComponent<NavMeshAgent>();
        rb = GetComponent<Rigidbody>();
        // Сглаживание нужно только в полёте от удара: при ходьбе оно откатывает
        // шаги навигации, и враг идёт вдвое медленнее своей скорости.
        if (rb != null)
            rb.interpolation = RigidbodyInterpolation.None;
        zombieChase = GetComponent<ZombieChase>();
        zombieAttack = GetComponent<ZombieAttack>();
        attacks = GetComponent<IEnemyAttacks>();
        if (flinchTime <= 0f)
            flinchTime = ClipLength(hitState, 0.45f);
    }

    // Урон без подробностей удара (взрыв, пинок Клеща, выстрел).
    public void TakeDamage(float damage)
    {
        TakeHit(damage, HitKind.Other, 0, damage, null, 0f);
    }

    // Удар робота. kind — чем били, comboStep — номер удара в серии (1–3, 0 — вне серии),
    // poiseDamage — урон по стойкости, knockback — сила отлёта на добивании.
    public void TakeHit(float damage, HitKind kind, int comboStep, float poiseDamage, Vector3? from, float knockback)
    {
        if (IsDead || damage <= 0f || Invulnerable)
            return;

        if (kind == HitKind.Saw)
            sawHeldUntil = Time.time + sawHoldTime;

        currentHealth -= damage;
        currentHealth = Mathf.Max(currentHealth, 0f);

        GameSounds.PlayAt(
            SoundType.EnemyHit, transform.position + Vector3.up);
        Damaged?.Invoke(damage);

        if (currentHealth <= 0f)
        {
            Die();
            return;
        }

        React(kind, comboStep, poiseDamage, from, knockback);
    }

    // Как враг отвечает на удар: полное вздрагивание (прерывает атаку)
    // или только отклик (вспышка и тряска), а враг продолжает своё.
    private void React(HitKind kind, int comboStep, float poiseDamage, Vector3? from, float knockback)
    {
        if (player == null)
            player = FindAnyObjectByType<PlayerHealth>();

        // Без ударов stunResetDelay секунд счётчик сбрасывается, стойка восстанавливается.
        if (Time.time - lastHitTime > stunResetDelay)
        {
            stunCount = 0;
            currentPoise = maxPoise;
            sawnFor = 0f;
        }
        float sinceSaw = Time.time - lastSawTime;
        lastHitTime = Time.time;

        Feedback();

        // Пила держит врага всё время, пока режет: ни замах, ни стойка не спасают.
        if (kind == HitKind.Saw)
        {
            lastSawTime = Time.time;
            if (sawPatience > 0f && (attacks == null || !attacks.Countering))
            {
                // Босс долго терпеть не станет: вырывается ударом по полу вокруг себя.
                sawnFor += Mathf.Min(sinceSaw, 0.3f);
                if (sawnFor >= sawPatience && Counter())
                {
                    sawnFor = 0f;
                    return;
                }
            }
            if (attacks == null || attacks.Halt())
                Flinch(Mathf.Max(flinchTime, sawHoldTime));
            return;
        }

        // Ответная атака с бронёй: её не сбить ничем.
        if (attacks != null && attacks.Countering)
            return;

        Vector3 away = from.HasValue ? transform.position - from.Value : -transform.forward;

        if (usesPoiseBar)
        {
            // Попался после своего рывка: оглушён сразу, и вся серия ударов проходит.
            if (attacks != null && attacks.Exposed && attacks.Interrupt())
            {
                currentPoise = maxPoise;
                stunCount = 0;
                Flinch(poiseBreakTime);
                staggered = true;
                return;
            }

            // Стойка пробита — враг шатается, каждый удар запускает Hit заново.
            // Слишком много ударов подряд — резко выходит в ответную атаку.
            if (staggered && IsFlinching)
            {
                stunCount++;
                if (stunCount > maxStuns && Counter())
                    return;
                Flinch(Mathf.Max(flinchTime, flinchUntil - Time.time));
                staggered = true;
                return;
            }

            currentPoise -= poiseDamage;
            if (currentPoise > 0f)
                return;

            currentPoise = maxPoise;
            stunCount = 1;
            if (attacks != null && !attacks.Interrupt())
                return;
            Flinch(poiseBreakTime);
            staggered = true;
            if (comboStep == 3 && !bossArmor && knockback > 0f)
                ApplyKnockback(away, knockback);
            return;
        }

        // Третий удар серии — добивание: оглушение без лимита и отлёт назад.
        if (comboStep == 3 && !bossArmor)
        {
            if (attacks != null && !attacks.Interrupt())
                return;
            Flinch();
            stunCount = 0;
            if (knockback > 0f)
                ApplyKnockback(away, knockback);
            return;
        }

        // Враг уже замахнулся: рукой замах не сбить, ногой — можно (если разрешено).
        if (attacks != null && attacks.HasAttackArmor)
        {
            if (kind == HitKind.Kick && canBeInterruptedByKick && attacks.Interrupt())
            {
                Flinch();
                stunCount++;
            }
            return;
        }

        if (stunCount < maxStuns)
        {
            if (attacks != null && !attacks.Interrupt())
                return;
            stunCount++;
            Flinch();
            return;
        }

        // Лимит оглушений: враг больше не вздрагивает и отвечает атакой с бронёй.
        Counter();
    }

    // Ответная атака с бронёй. Счётчик сбросится, когда она закончится.
    private bool Counter()
    {
        if (attacks == null)
            return false;
        float was = flinchUntil;
        flinchUntil = -1f;
        if (attacks.TryCounter(player))
        {
            staggered = false;
            countered = true;
            return true;
        }
        flinchUntil = was;
        return false;
    }

    // Вспышка материала и мелкая тряска модели: удар дошёл, но враг не прерван.
    private void Feedback()
    {
        if (flash == null)
            flash = gameObject.AddComponent<HitFlash>();
        flash.Play(animator != null ? animator.transform : transform);
    }

    // Клип Hit с начала: новый удар прерывает прошлое вздрагивание.
    public void Flinch()
    {
        Flinch(flinchTime);
    }

    private void Flinch(float duration)
    {
        if (IsDead || duration <= 0f)
            return;
        staggered = false;
        flinchUntil = Time.time + duration;
        flinchApplied = true;
        if (agent != null && agent.enabled && agent.isOnNavMesh)
        {
            agent.isStopped = true;
            agent.velocity = Vector3.zero;
        }
        if (animator != null && !stunApplied && HasState(hitState))
        {
            animator.ResetTrigger("Attack");
            animator.SetFloat("Speed", 0f);
            animator.CrossFadeInFixedTime(hitState, 0.05f, 0, 0f);
        }
    }

    private bool HasState(string state) =>
        animator != null && animator.HasState(0, Animator.StringToHash(state));

    private float ClipLength(string clipName, float fallback)
    {
        if (animator == null || animator.runtimeAnimatorController == null)
            return fallback;
        foreach (AnimationClip clip in animator.runtimeAnimatorController.animationClips)
        {
            if (clip.name == clipName || clip.name.EndsWith("|" + clipName) || clip.name.EndsWith("@" + clipName))
                return clip.length;
        }
        return fallback;
    }

    // strength — во сколько раз сильнее обычного толчка.
    public void ApplyKnockback(Vector3 direction, float strength = 1f)
    {
        strength *= knockbackScale;
        if (IsDead || rb == null || strength <= 0f)
            return;

        // Ответную атаку толчком не сорвать, а босса не сбить ни с какой атаки.
        if (attacks != null && (attacks.Countering || bossArmor && attacks.Busy))
            return;

        // Если враг уже отталкивается, перезапускаем реакцию.
        if (knockbackCoroutine != null)
            StopCoroutine(knockbackCoroutine);

        knockbackCoroutine = StartCoroutine(
            KnockbackRoutine(direction, strength)
        );
    }

    private IEnumerator KnockbackRoutine(Vector3 direction, float strength)
    {
        IsKnockedBack = true;

        // Останавливаем управление движением через NavMesh.
        if (agent != null && agent.enabled)
        {
            if (agent.isOnNavMesh)
            {
                agent.isStopped = true;
                agent.ResetPath();
            }

            agent.enabled = false;
        }

        // Не даём врагу наклоняться от физического импульса.
        rb.constraints |= RigidbodyConstraints.FreezeRotation;

        // Временно разрешаем физическое движение.
        rb.useGravity = false;
        rb.isKinematic = false;
        rb.interpolation = RigidbodyInterpolation.Interpolate;
        rb.linearVelocity = Vector3.zero;

        // Отталкиваем только по горизонтали.
        direction.y = 0f;

        if (direction.sqrMagnitude > 0.001f)
        {
            direction.Normalize();

            rb.AddForce(
                direction * knockbackImpulse * strength,
                ForceMode.Impulse
            );
        }

        if (animator != null)
            animator.SetFloat("Speed", 0f);

        // Летит, пока не кончится толчок или пока не врежется в другого врага.
        direction.Normalize();
        var step = new WaitForFixedUpdate();
        for (float t = 0f; t < knockbackDuration; t += Time.fixedDeltaTime)
        {
            if (Bump(direction, strength))
                break;
            yield return step;
        }

        if (IsDead)
            yield break;

        // Ищем ближайшую точку на NavMesh.
        Vector3 currentPosition = rb.position;

        bool foundNavMesh = NavMesh.SamplePosition(
            currentPosition,
            out NavMeshHit navHit,
            navMeshSearchRadius,
            agent != null ? agent.areaMask : NavMesh.AllAreas
        );

        // Возвращаем объект к управлению ИИ.
        rb.linearVelocity = Vector3.zero;
        rb.isKinematic = true;
        rb.interpolation = RigidbodyInterpolation.None;
        rb.constraints &= ~RigidbodyConstraints.FreezeRotation;

        if (foundNavMesh)
        {
            transform.position = navHit.position;

            if (agent != null)
            {
                agent.enabled = true;
                agent.Warp(navHit.position);
                agent.isStopped = false;
            }
        }
        else
        {
            Debug.LogWarning(
                "Не удалось найти NavMesh рядом с зомби после отталкивания.",
                this
            );

            // Без найденной точки не включаем агент вне NavMesh.
            if (agent != null)
                agent.enabled = false;
        }

        IsKnockedBack = false;
        knockbackCoroutine = null;
    }

    // Врезался в другого врага: тому достаётся часть силы, а этот останавливается.
    private bool Bump(Vector3 direction, float strength)
    {
        bool bumped = false;
        for (int i = all.Count - 1; i >= 0; i--)
        {
            ZombieHealth other = all[i];
            if (other == this || other.IsDead || other.IsKnockedBack || PlayerAim.OnRobot(other))
                continue;
            Vector3 to = other.transform.position - rb.position;
            if (Mathf.Abs(to.y) > 1.5f)
                continue;
            to.y = 0f;
            if (to.magnitude > BodyRadius + other.BodyRadius + 0.2f || Vector3.Dot(to.normalized, direction) < 0.4f)
                continue;
            bumped = true;
            if (strength * bumpTransfer >= minBump)
                other.ApplyKnockback(to.normalized + direction, strength * bumpTransfer);
        }
        return bumped;
    }

    private float BodyRadius => agent != null ? agent.radius * transform.lossyScale.x : 0.5f;

    private void Die()
    {
        if (IsDead)
            return;

        IsDead = true;
        IsKnockedBack = false;

        // Смерть в стане: анимация смерти должна играть.
        stunApplied = false;
        if (animator != null)
            animator.speed = 1f;

        if (TryGetComponent(out EnemyVoice voice))
            voice.Death();

        if (knockbackCoroutine != null)
        {
            StopCoroutine(knockbackCoroutine);
            knockbackCoroutine = null;
        }

        if (rb != null)
        {
            if (!rb.isKinematic)
                rb.linearVelocity = Vector3.zero;

            rb.isKinematic = true;
        }

        if (agent != null && agent.enabled)
        {
            if (agent.isOnNavMesh)
            {
                agent.isStopped = true;
                agent.ResetPath();
            }

            agent.enabled = false;
        }

        if (zombieChase != null)
            zombieChase.enabled = false;

        if (zombieAttack != null)
            zombieAttack.enabled = false;

        // Атака, начатая до смерти, не должна доигрываться.
        if (attacks is MonoBehaviour attackScript)
            attackScript.enabled = false;
        if (TryGetComponent(out RoomEnemy roomEnemy))
            roomEnemy.enabled = false;
        flinchUntil = -1f;

        if (animator != null)
        {
            animator.ResetTrigger("Attack");
            animator.SetFloat("Speed", 0f);
            animator.SetTrigger(deathTrigger);
            // Сразу в смерть, из какого бы состояния ни умер.
            if (HasState(deathState))
                animator.CrossFadeInFixedTime(deathState, 0.1f, 0, 0f);
        }
        else
        {
            Debug.LogWarning("У зомби не найден Animator.", this);
        }

        if (desroyAfterDearh)
            StartCoroutine(RemoveAfterDeath());
    }

    private IEnumerator RemoveAfterDeath()
    {
        yield return new WaitForSeconds(deathAnimationDuration);
        Destroy(gameObject);
    }
}