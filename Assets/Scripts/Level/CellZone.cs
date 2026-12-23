using UnityEngine;

// Внутренность пристройки (камеры содержания): если игрок зашёл внутрь,
// появляются её пол и стены (ближние к камере — прозрачные). Снаружи её не видно.
public class CellZone : MonoBehaviour
{
    [Tooltip("Размер внутренности в локальных осях объекта, м.")]
    [SerializeField] private Vector3 size = new Vector3(3.2f, 4f, 2.8f);
    [Tooltip("Центр внутренности в локальных осях объекта.")]
    [SerializeField] private Vector3 center = new Vector3(0f, 2f, -1.55f);

    [Tooltip("Свет внутри: горит, только пока игрок внутри.")]
    [SerializeField] private Light innerLight;

    [Tooltip("За сколько секунд появляется и исчезает.")]
    [SerializeField] private float fadeTime = 0.25f;
    [Tooltip("Появляться начинает уже на пороге: насколько раньше входа, м.")]
    [SerializeField] private float threshold = 0.5f;

    public float FadeTime => fadeTime;

    private bool lit;
    private float fullIntensity;

    private void Awake()
    {
        if (innerLight != null)
            fullIntensity = innerLight.intensity;
    }

    public void SetLit(bool value) => lit = value;

    private void Update()
    {
        if (innerLight == null)
            return;
        innerLight.intensity = Mathf.MoveTowards(
            innerLight.intensity, lit ? fullIntensity : 0f, fullIntensity * Time.deltaTime / Mathf.Max(fadeTime, 0.01f));
        innerLight.enabled = innerLight.intensity > 0f;
    }

    // Игрок внутри или на пороге.
    public bool Contains(Vector3 position) => Inside(position, threshold);

    // Полностью внутри: такого врага снаружи не видно.
    public bool Hides(Vector3 position) => Inside(position, 0f);

    private bool Inside(Vector3 position, float front)
    {
        Vector3 local = transform.InverseTransformPoint(position) - center;
        if (local.z > 0f)
            local.z = Mathf.Max(0f, local.z - front);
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
