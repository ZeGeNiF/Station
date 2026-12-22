
using UnityEngine;
using UnityEngine.AI;

public class ZombieChase : MonoBehaviour
{
    private enum State
    {
        Idle,
        Patrol,
        Chase
    }

    [Header("Патрулирование")]
    [SerializeField] private Transform[] patrolPoints;
    [SerializeField] private float patrolWaitTime = 1f;

    [Header("Обнаружение игрока")]
    [SerializeField] private float detectionRadius = 8f;

    [Header("Атака")]
    [SerializeField] private float attackDistance = 1.8f;
    [SerializeField] private float attackCooldown = 1.5f;

    private Transform player;
    private PlayerHealth playerHealth;

    private NavMeshAgent agent;
    private Animator animator;
    private ZombieHealth zombieHealth;

    private State currentState = State.Idle;

    private int currentPatrolIndex = 0;
    private float patrolWaitTimer = 0f;

    private bool patrolDestinationSet = false;
    private float nextAttackTime = 0f;

    private void Awake()
    {
        agent = GetComponent<NavMeshAgent>();
        animator = GetComponentInChildren<Animator>();
        zombieHealth = GetComponent<ZombieHealth>();
    }

    private void Update()
    {
        if (zombieHealth != null &&
            (zombieHealth.IsDead || zombieHealth.IsKnockedBack || zombieHealth.IsStunned))
            return;

        if (agent == null || !agent.enabled || !agent.isOnNavMesh)
            return;

        // Проверяем, жив ли игрок.
        if (playerHealth != null && playerHealth.IsDead)
        {
            agent.isStopped = true;
            agent.ResetPath();
            SetState(State.Idle);
            UpdateAnimation();
            return;
        }

        // Если игрок ещё не найден, пытаемся его обнаружить.
        if (currentState != State.Chase)
            DetectPlayer();

        // Выполняем поведение текущего состояния.
        switch (currentState)
        {
            case State.Idle:
                Idle();
                break;

            case State.Patrol:
                Patrol();
                break;

            case State.Chase:
                Chase();
                break;
        }

        UpdateAnimation();
    }

    private void DetectPlayer()
    {
        if (player == null)
        {
            GameObject playerObject =
                GameObject.FindGameObjectWithTag("Player");

            if (playerObject == null)
                return;

            player = playerObject.transform;
            playerHealth = playerObject.GetComponent<PlayerHealth>();
        }

        float distance = Vector3.Distance(
            transform.position,
            player.position
        );

        if (distance <= detectionRadius)
        {
            SetState(State.Chase);
            Debug.Log("Зомби обнаружил игрока!");
        }
    }

    private void Idle()
    {
        agent.isStopped = true;

        // Если точки патрулирования назначены,
        // переходим к патрулированию.
        if (patrolPoints != null && patrolPoints.Length > 0)
        {
            SetState(State.Patrol);
        }
    }

    private void Patrol()
    {
        if (patrolPoints == null || patrolPoints.Length == 0)
        {
            SetState(State.Idle);
            return;
        }

        Transform target = patrolPoints[currentPatrolIndex];

        if (target == null)
            return;

        // Назначаем точку только один раз.
        if (!patrolDestinationSet)
        {
            agent.isStopped = false;
            agent.SetDestination(target.position);
            patrolDestinationSet = true;
        }

        // Ждём, пока агент закончит рассчитывать путь.
        if (agent.pathPending)
            return;

        // Проверяем достижение точки.
        if (agent.remainingDistance <= agent.stoppingDistance + 0.1f)
        {
            agent.isStopped = true;
            patrolWaitTimer += Time.deltaTime;

            if (patrolWaitTimer >= patrolWaitTime)
            {
                patrolWaitTimer = 0f;

                // Выбираем следующую точку.
                currentPatrolIndex =
                    (currentPatrolIndex + 1) % patrolPoints.Length;

                // Разрешаем назначить новую цель.
                patrolDestinationSet = false;
            }
        }
    }

    private void Chase()
    {
        if (player == null)
        {
            SetState(State.Patrol);
            return;
        }

        float distance = Vector3.Distance(
            transform.position,
            player.position
        );

        // Если игрок вышел за радиус обнаружения,
        // прекращаем преследование.
        if (distance > detectionRadius)
        {
            Debug.Log("Зомби потерял игрока.");
            SetState(State.Patrol);
            return;
        }

        if (distance > attackDistance)
        {
            agent.isStopped = false;
            agent.SetDestination(player.position);
        }
        else
        {
            agent.isStopped = true;

            if (Time.time >= nextAttackTime)
            {
                nextAttackTime = Time.time + attackCooldown;

                Debug.Log("Зомби атакует игрока!");

                if (animator != null)
                    animator.SetTrigger("Attack");
            }
        }
    }

    private void SetState(State newState)
    {
        if (currentState == newState)
            return;

        currentState = newState;

        if (currentState == State.Patrol)
        {
            patrolWaitTimer = 0f;
            patrolDestinationSet = false;
        }

        if (currentState == State.Idle)
        {
            agent.isStopped = true;
            agent.ResetPath();
        }
    }

    private void UpdateAnimation()
    {
        if (animator != null && agent != null)
        {
            float speed = agent.velocity.magnitude;
            animator.SetFloat("Speed", speed);
        }
    }

    private void OnDrawGizmosSelected()
    {
        // Показываем радиус обнаружения в редакторе Unity.
        Gizmos.color = Color.yellow;
        Gizmos.DrawWireSphere(transform.position, detectionRadius);
    }
}
