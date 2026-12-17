using UnityEngine;

// Награда за врага: после смерти из него выпадают ресурсы
// и сами летят к игроку.
[RequireComponent(typeof(ZombieHealth))]
public class EnemyLoot : MonoBehaviour
{
    [SerializeField] private int scrap = 1;
    [SerializeField] private int chips = 0;

    private ZombieHealth health;
    private bool dropped;

    private void Awake()
    {
        health = GetComponent<ZombieHealth>();
    }

    private void Update()
    {
        if (dropped || !health.IsDead)
            return;

        dropped = true;

        ResourceSpawner spawner = FindFirstObjectByType<ResourceSpawner>();

        if (spawner != null)
        {
            spawner.DropLoot(
                transform.position, GetComponentInParent<RoomArea>(),
                scrap, chips);
        }
    }
}
