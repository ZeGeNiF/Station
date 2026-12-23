using UnityEngine;

// Комната с врагами. Вешается на объект с BoxCollider (Is Trigger),
// который закрывает пол: вошёл сюда — враги заметили.
[RequireComponent(typeof(BoxCollider))]
public class EnemyRoom : MonoBehaviour
{
    [Tooltip("Заметив игрока, гнаться за ним по всей комнате уровня, а не только внутри своей зоны.")]
    [SerializeField] private bool chaseWholeRoom = false;
    [Tooltip("Пристройки (камеры содержания), которые тоже считаются этой комнатой.")]
    [SerializeField] private CellZone[] cells;

    private BoxCollider box;
    private RoomArea area;
    private bool inTrigger;

    // Последний замеченный игрок. Остаётся известен, даже когда он вышел.
    public Transform Target { get; private set; }

    // Игрок, который сейчас находится в комнате. Если его нет — null.
    public Transform Player => Target != null && (inTrigger || InCells(Target.position)) ? Target : null;

    public bool PlayerInside => Player != null;

    // Погоня продолжается: игрок в зоне или (если разрешено) в любой части комнаты.
    public bool KeepChasing =>
        PlayerInside || chaseWholeRoom && Target != null && area != null && area.Contains(Target.position);

    private void Awake()
    {
        box = GetComponent<BoxCollider>();
        area = GetComponentInParent<RoomArea>();
    }

    // Точка в этой же комнате уровня (для прицела).
    public bool SameRoom(Vector3 position) => InsideWalls(position) || InCells(position);

    // Точка внутри стен комнаты, без пристроек: дальше рывок и таран не вылетают.
    public bool InsideWalls(Vector3 position)
    {
        if (area != null && area.Contains(position))
            return true;
        Vector3 local = transform.InverseTransformPoint(position) - box.center;
        return Mathf.Abs(local.x) <= box.size.x * 0.5f && Mathf.Abs(local.z) <= box.size.z * 0.5f;
    }

    private bool InCells(Vector3 position)
    {
        if (cells == null)
            return false;
        foreach (CellZone cell in cells)
        {
            if (cell != null && cell.Contains(position))
                return true;
        }
        return false;
    }

    private void Reset()
    {
        GetComponent<BoxCollider>().isTrigger = true;
    }

    private void OnTriggerEnter(Collider other)
    {
        if (!other.CompareTag("Player"))
            return;
        Target = other.transform;
        inTrigger = true;
    }

    private void OnTriggerExit(Collider other)
    {
        if (other.CompareTag("Player"))
            inTrigger = false;
    }

    private void OnDrawGizmos()
    {
        // Показываем границы комнаты в редакторе Unity.
        BoxCollider zone = GetComponent<BoxCollider>();

        Gizmos.color = Color.red;
        Gizmos.matrix = transform.localToWorldMatrix;
        Gizmos.DrawWireCube(zone.center, zone.size);
    }
}
