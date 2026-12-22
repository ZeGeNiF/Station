using UnityEngine;

// Вторая фаза Регулятора. На половине здоровья он толчком отбрасывает
// робота, рывком убегает в центр комнаты (в это время бессмертен) и ревёт:
// броня слетает, камеры содержания выпускают подкрепление. Дальше он
// без брони, чуть быстрее и злее.
[RequireComponent(typeof(ZombieHealth))]
public class BossPhases : MonoBehaviour
{
    [SerializeField, Range(0f, 1f)] private float secondPhaseAt = 0.5f;
    [Tooltip("Куда он убегает. Пусто — центр комнаты боя.")]
    [SerializeField] private Transform arenaCenter;
    [SerializeField] private ContainmentCell[] cells;
    [Tooltip("Через сколько секунд после рёва открываются камеры.")]
    [SerializeField] private float cellsDelay = 0.6f;

    [Header("Вторая фаза")]
    [Tooltip("Темп атак и движений.")]
    [SerializeField] private float tempo = 1.15f;
    [Tooltip("Множитель скорости ходьбы.")]
    [SerializeField] private float moveSpeed = 1.2f;
    [Tooltip("Множитель перезарядки рывка и захвата (меньше — чаще).")]
    [SerializeField] private float cooldowns = 0.7f;

    private ZombieHealth health;
    private RegulatorAttacks attacks;
    private BossBody body;
    private UnityEngine.AI.NavMeshAgent agent;
    private bool secondPhase;
    private float openAt = -1f;

    public bool SecondPhase => secondPhase;

    private void Awake()
    {
        health = GetComponent<ZombieHealth>();
        attacks = GetComponent<RegulatorAttacks>();
        body = GetComponent<BossBody>();
        agent = GetComponent<UnityEngine.AI.NavMeshAgent>();
        health.Damaged += OnDamaged;
    }

    private void OnDestroy()
    {
        if (health != null)
            health.Damaged -= OnDamaged;
    }

    private void OnDamaged(float amount)
    {
        if (secondPhase || health.IsDead || health.Health > health.MaxHealth * secondPhaseAt)
            return;

        secondPhase = true;
        health.Invulnerable = true;

        if (attacks == null)
        {
            OnRoar();
            OnShiftDone();
            return;
        }

        var player = FindAnyObjectByType<PlayerHealth>();
        attacks.BeginPhaseShift(player, Center(), OnRoar, OnShiftDone);
    }

    private void OnRoar()
    {
        if (body != null)
            body.ShedArmor();
        openAt = Time.time + cellsDelay;
    }

    private void OnShiftDone()
    {
        health.Invulnerable = false;
        if (attacks != null)
        {
            attacks.Tempo = tempo;
            attacks.CooldownFactor = cooldowns;
        }
        if (agent != null)
            agent.speed *= moveSpeed;
    }

    private Vector3 Center()
    {
        if (arenaCenter != null)
            return arenaCenter.position;

        var room = GetComponentInParent<RoomEncounter>();
        var box = room != null ? room.GetComponent<BoxCollider>() : null;
        if (box != null)
        {
            Vector3 c = room.transform.TransformPoint(box.center);
            c.y = transform.position.y;
            return c;
        }
        return transform.position;
    }

    private void Update()
    {
        if (openAt >= 0f && Time.time >= openAt)
        {
            openAt = -1f;
            foreach (ContainmentCell cell in cells)
            {
                if (cell != null)
                    cell.Open();
            }
        }
    }
}
