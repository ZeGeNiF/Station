using UnityEngine;

// Внутренность пристройки (камеры содержания): если игрок зашёл внутрь,
// её пол и дальние стены перестают быть прозрачными.
public class CellZone : MonoBehaviour
{
    [Tooltip("Размер внутренности в локальных осях объекта, м.")]
    [SerializeField] private Vector3 size = new Vector3(3.2f, 4f, 2.8f);
    [Tooltip("Центр внутренности в локальных осях объекта.")]
    [SerializeField] private Vector3 center = new Vector3(0f, 2f, -1.55f);

    public bool Contains(Vector3 position)
    {
        Vector3 local = transform.InverseTransformPoint(position) - center;
        return Mathf.Abs(local.x) <= size.x * 0.5f &&
               Mathf.Abs(local.y) <= size.y * 0.5f &&
               Mathf.Abs(local.z) <= size.z * 0.5f;
    }

    private void OnDrawGizmosSelected()
    {
        Gizmos.matrix = transform.localToWorldMatrix;
        Gizmos.color = new Color(1f, 0.3f, 0.2f, 0.5f);
        Gizmos.DrawWireCube(center, size);
    }
}
