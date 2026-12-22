using UnityEngine;

// Зона тела босса (коллайдер-триггер на кости). Какая зона ближе к удару —
// такая и получила его (см. BossBody).
public class BossZone : MonoBehaviour
{
    public BossZoneType zone;

    private Collider cached;

    public Collider Collider => cached != null ? cached : cached = GetComponent<Collider>();
}
