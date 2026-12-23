using UnityEngine;
using UnityEngine.AI;

// Враг, привязанный к своей комнате:
// игрок вошёл — враг сразу идёт к нему,
// игрок вышел — враг забывает о нём и возвращается на место.
public class RoomEnemy : MonoBehaviour
{
    private enum State
    {
        Idle,
        Chase,
        Return
    }

    [Header("Комната")]
    [SerializeField] private EnemyRoom room;

    [Header("Атака")]
    [SerializeField] private float attackDistance = 0.9f;
    [SerializeField] private float attackCooldown = 1.5f;
    [SerializeField] private float turnSpeed = 360f;
    [Tooltip("Для врагов со своими атаками: если ни одна не достаёт, враг подходит до этого расстояния.")]
    [SerializeField] private float closeDistance = 1.2f;

    [Header("Движение")]
    [Tooltip("Как часто враг заново ищет путь, в секундах.")]
    [SerializeField] private float pathInterval = 0.2f;

    [Header("Анимация")]
    [SerializeField] private float animationSpeed = 1f;

    private static readonly int SpeedParameter = Animator.StringToHash("Speed");

    private NavMeshAgent agent;
    private Animator animator;
    private ZombieHealth health;
    private PlayerHealth playerHealth;
    private EnemyVoice voice;
    private IEnemyAttacks attacks;

    private State currentState = State.Idle;
    private Vector3 homePosition;
    private Quaternion homeRotation;
    private float nextAttackTime = 0f;
    private float nextPathTime = 0f;

    // Враг жив и идёт к игроку или дерётся с ним.
    public bool IsChasing =>
        currentState == State.Chase && (health == null || !health.IsDead);

    // Точка в той же комнате, что и враг.
    public bool SameRoom(Vector3 point) => room == null || room.SameRoom(point);

    // Рывок из from в to вынес бы врага за пределы комнаты (например, через дверь).
    public bool LeavesRoom(Vector3 from, Vector3 to) =>
        room != null && room.InsideWalls(from) && !room.InsideWalls(to);

    private void Awake()
    {
        agent = GetComponent<NavMeshAgent>();
        animator = GetComponentInChildren<Animator>();
        health = GetComponent<ZombieHealth>();
        voice = GetComponent<EnemyVoice>();
        attacks = GetComponent<IEnemyAttacks>();

        // Комнату можно не назначать вручную,
        // если враг лежит внутри её объекта.
        if (room == null)
            room = GetComponentInParent<EnemyRoom>();

        if (animator != null)
            animator.speed = animationSpeed;

        homePosition = transform.position;
        homeRotation = transform.rotation;
    }

    private void Start()
    {
        if (room == null)
            Debug.LogWarning("У врага не назначена комната.", this);
    }

    private void Update()
    {
        if (health != null && (health.IsDead || health.IsKnockedBack || health.IsStunned))
            return;

        // Атака со своей логикой (Сборщик): пока она идёт, враг стоит.
        if (attacks != null && attacks.Busy)
        {
            if (agent != null && agent.enabled && agent.isOnNavMesh)
                agent.isStopped = true;
            if (animator != null)
                animator.SetFloat(SpeedParameter, 0f);
            return;
        }

        if (agent == null || !agent.enabled || !agent.isOnNavMesh)
            return;

        UpdateState();

        switch (currentState)
        {
            case State.Idle:
                Idle();
                break;

            case State.Chase:
                Chase();
                break;

            case State.Return:
                Return();
                break;
        }

        if (animator != null)
            animator.SetFloat(SpeedParameter, agent.velocity.magnitude);
    }

    private void UpdateState()
    {
        if (CanSeePlayer())
        {
            if (currentState != State.Chase && voice != null)
                voice.Notice();

            SetState(State.Chase);
        }
        else if (currentState == State.Chase)
            SetState(State.Return);
    }

    private void SetState(State state)
    {
        if (currentState == state)
            return;

        currentState = state;
        nextPathTime = 0f;
    }

    // Новый путь нужен не в каждом кадре. Случайная добавка не даёт
    // всем врагам искать его одновременно.
    private void MoveTo(Vector3 point)
    {
        bool noPath = !agent.hasPath && !agent.pathPending;

        if (!noPath && Time.time < nextPathTime)
            return;

        nextPathTime = Time.time + pathInterval * Random.Range(0.8f, 1.2f);
        agent.SetDestination(point);
    }

    private bool CanSeePlayer()
    {
        // Уже гонится — может преследовать и дальше своей зоны.
        if (room == null || !(currentState == State.Chase ? room.KeepChasing : room.PlayerInside))
            return false;

        if (playerHealth == null)
            playerHealth = room.Target.GetComponent<PlayerHealth>();

        return playerHealth == null || !playerHealth.IsDead;
    }

    private void Idle()
    {
        agent.isStopped = true;

        transform.rotation = Quaternion.RotateTowards(
            transform.rotation, homeRotation, turnSpeed * Time.deltaTime);
    }

    private void Chase()
    {
        Vector3 toPlayer = room.Target.position - transform.position;
        toPlayer.y = 0f;

        // Из тёмной камеры, где его не видно, враг не бьёт — сначала выходит.
        if (health != null && health.Covered)
        {
            agent.isStopped = false;
            agent.stoppingDistance = closeDistance * 0.8f;
            MoveTo(room.Target.position);
            return;
        }

        if (toPlayer.magnitude > attackDistance)
        {
            agent.isStopped = false;
            agent.stoppingDistance = attackDistance * 0.8f;
            MoveTo(room.Target.position);
            return;
        }

        agent.isStopped = true;

        // Агент стоит, поэтому поворачиваемся к игроку сами.
        if (toPlayer.sqrMagnitude > 0.001f)
        {
            transform.rotation = Quaternion.RotateTowards(
                transform.rotation,
                Quaternion.LookRotation(toPlayer),
                turnSpeed * Time.deltaTime);
        }

        if (Time.time >= nextAttackTime)
        {
            if (attacks != null)
            {
                if (attacks.TryAttack(playerHealth))
                    nextAttackTime = Time.time + attackCooldown;
                else if (toPlayer.magnitude > closeDistance)
                {
                    // Ни одна атака сейчас не достаёт — подходим ближе.
                    agent.isStopped = false;
                    agent.stoppingDistance = closeDistance * 0.8f;
                    MoveTo(room.Target.position);
                }
                return;
            }

            nextAttackTime = Time.time + attackCooldown;

            if (animator != null)
                animator.SetTrigger("Attack");

            if (voice != null)
                voice.Attack();
        }
    }

    private void Return()
    {
        agent.isStopped = false;
        agent.stoppingDistance = 0.1f;
        MoveTo(homePosition);

        if (!agent.pathPending && agent.remainingDistance <= 0.2f)
            currentState = State.Idle;
    }
}
