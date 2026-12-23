using UnityEngine;
using UnityEngine.AI;

// Проверки пути для рывков и прыжков: стены, мебель и закрытые двери.
// Живые существа препятствием не считаются.
public static class EnemyPath
{
    private static readonly RaycastHit[] hits = new RaycastHit[32];

    // Первая преграда на прямой от from до to. distance — сколько до неё по полу.
    public static bool Blocked(Vector3 from, Vector3 to, float radius, float height, out float distance, int layers = ~0)
    {
        from.y = to.y = Mathf.Min(from.y, to.y) + height;
        Vector3 way = to - from;
        distance = way.magnitude;
        if (distance < 0.01f)
            return false;

        int count = radius > 0f
            ? Physics.SphereCastNonAlloc(from, radius, way / distance, hits, distance, layers, QueryTriggerInteraction.Ignore)
            : Physics.RaycastNonAlloc(from, way / distance, hits, distance, layers, QueryTriggerInteraction.Ignore);

        bool blocked = false;
        for (int i = 0; i < count; i++)
        {
            // distance 0 — шар уже касается предмета сбоку, это не преграда впереди.
            if (hits[i].distance <= 0f || hits[i].distance >= distance || IsCreature(hits[i].collider))
                continue;
            distance = hits[i].distance;
            blocked = true;
        }
        return blocked;
    }

    // Можно ли таранить: между врагом и роботом нет ничего, кроме существ.
    public static bool ClearForDash(Vector3 from, Vector3 target, float bodyRadius)
    {
        // Робот может стоять вплотную к стене: последний метр по полу навигации не важен.
        if (NavMesh.Raycast(from, target, out NavMeshHit edge, NavMesh.AllAreas) &&
            Flat(target - edge.position).magnitude > 1f)
            return false;
        return !Blocked(from, target, bodyRadius, bodyRadius + 0.2f, out _);
    }

    // Лежащие на полу обломки (пластины брони) тоже не помеха.
    private static bool IsCreature(Collider c) =>
        c.attachedRigidbody != null && !c.attachedRigidbody.isKinematic ||
        c.GetComponentInParent<ZombieHealth>() != null || c.GetComponentInParent<PlayerHealth>() != null;

    private static Vector3 Flat(Vector3 v)
    {
        v.y = 0f;
        return v;
    }
}
