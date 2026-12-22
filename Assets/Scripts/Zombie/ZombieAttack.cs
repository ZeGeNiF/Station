using UnityEngine;

public class ZombieAttack : MonoBehaviour
{
    [Header("Настройки атаки")]
    [SerializeField] private float attackDamage = 15f;
    [SerializeField] private float attackRadius = 0.8f;
    [SerializeField] private Transform attackPoint;
    [SerializeField] private Transform player;

    [Tooltip("На сколько метров удар отталкивает игрока в блоке. 0 — обычный удар, у сильных врагов больше.")]
    [SerializeField] private float blockKnockback = 0f;

    [Tooltip("Шансы попасть по частям тела (относительные веса).")]
    [SerializeField] private HitWeights hitWeights = new HitWeights(10f, 40f, 40f, 10f);

    private void Start()
    {
        // Если игрок не назначен вручную, находим его по тегу.
        if (player == null)
        {
            GameObject playerObject =
                GameObject.FindGameObjectWithTag("Player");

            if (playerObject != null)
                player = playerObject.transform;
        }
    }

    public void DealDamage()
    {
        // Враг в стане (например, под пилой) не бьёт.
        if (TryGetComponent(out ZombieHealth health) && health.IsStunned)
            return;

        if (attackPoint == null)
        {
            Debug.LogWarning("Не назначен Attack Point у зомби.", this);
            return;
        }

        if (player == null)
            return;

        Vector3 directionToPlayer =
            (player.position - transform.position).normalized;

        float angle = Vector3.Angle(
            transform.forward,
            directionToPlayer
        );

        if (angle > 70f)
            return;

        Collider[] hits = Physics.OverlapSphere(
            attackPoint.position,
            attackRadius
        );

        // Удар достал робота, если в зону попал хоть один его хитбокс.
        // Какая часть пострадает — решают веса, а не близость хитбокса.
        PlayerHealth target = null;
        foreach (Collider hit in hits)
        {
            if (hit.GetComponent<BodyHitbox>() != null)
            {
                target = hit.GetComponentInParent<PlayerHealth>();
                if (target != null)
                    break;
            }
        }

        if (target == null)
            return;

        BodyPart part = EnemyHit.Pick(hitWeights, target);
        target.TakeDamage(part, attackDamage, transform.position, blockKnockback);
    }

    private void OnDrawGizmosSelected()
    {
        if (attackPoint == null)
            return;

        Gizmos.color = Color.red;
        Gizmos.DrawWireSphere(attackPoint.position, attackRadius);
    }
}
