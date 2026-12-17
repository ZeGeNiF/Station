using UnityEngine;

// Комната с врагами. Вешается на объект с BoxCollider (Is Trigger),
// который закрывает весь пол комнаты.
[RequireComponent(typeof(BoxCollider))]
public class EnemyRoom : MonoBehaviour
{
    // Игрок, который сейчас находится в комнате. Если его нет — null.
    public Transform Player { get; private set; }

    public bool PlayerInside => Player != null;

    private void Reset()
    {
        GetComponent<BoxCollider>().isTrigger = true;
    }

    private void OnTriggerEnter(Collider other)
    {
        if (other.CompareTag("Player"))
            Player = other.transform;
    }

    private void OnTriggerExit(Collider other)
    {
        if (other.CompareTag("Player"))
            Player = null;
    }

    private void OnDrawGizmos()
    {
        // Показываем границы комнаты в редакторе Unity.
        BoxCollider box = GetComponent<BoxCollider>();

        Gizmos.color = Color.red;
        Gizmos.matrix = transform.localToWorldMatrix;
        Gizmos.DrawWireCube(box.center, box.size);
    }
}
