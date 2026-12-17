using System;
using UnityEngine;

public enum ResourceType
{
    Medkit,
    Scrap,
    Chip
}

// Предмет пролога: ремонтный набор, металлолом или микросхема.
// Лежит на полу, а выпавший из врага сам летит к игроку.
public class ResourcePickup : MonoBehaviour
{
    [SerializeField] private ResourceType type;
    [SerializeField] private int amount = 1;

    [Header("Полёт к игроку")]
    [SerializeField] private float flyDelay = 0.8f;
    [SerializeField] private float flySpeed = 9f;

    private Transform target;
    private float flyTime;
    private Action<ResourcePickup> returnToPool;

    // Предмет взят из пула: забываем прошлый полёт.
    public void Prepare(Action<ResourcePickup> onPickedUp)
    {
        target = null;
        returnToPool = onPickedUp;
    }

    public void FlyTo(Transform player)
    {
        target = player;
        flyTime = Time.time + flyDelay;
    }

    private void Update()
    {
        if (target == null || Time.time < flyTime)
            return;

        transform.position = Vector3.MoveTowards(
            transform.position, target.position, flySpeed * Time.deltaTime);
    }

    private void OnTriggerEnter(Collider other)
    {
        if (!gameObject.activeSelf || !other.CompareTag("Player"))
            return;

        if (TryPickUp(other))
        {
            GameSounds.Play(SoundType.Pickup);

            // Предметы, которые стоят на уровне заранее, в пул не входят.
            if (returnToPool != null)
                returnToPool(this);
            else
                Destroy(gameObject);
        }
        else
        {
            target = null;
        }
    }

    private bool TryPickUp(Collider player)
    {
        if (type == ResourceType.Medkit)
        {
            MedkitInventory medkits = player.GetComponent<MedkitInventory>();
            return medkits != null && medkits.AddMedkit();
        }

        ResourceInventory resources = player.GetComponent<ResourceInventory>();

        if (resources == null)
            return false;

        if (type == ResourceType.Scrap)
            resources.AddScrap(amount);
        else
            resources.AddChips(amount);

        return true;
    }
}
