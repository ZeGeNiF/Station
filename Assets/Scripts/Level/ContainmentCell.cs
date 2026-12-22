using System.Collections;
using UnityEngine;

// Камера содержания за стеной комнаты: при вызове мигает красным, потом опускает дверь в пол
// и выпускает тех, кто сидел внутри.
public class ContainmentCell : MonoBehaviour
{
    [SerializeField] private Transform door;
    [Tooltip("На сколько метров поднимается дверь.")]
    [SerializeField] private float doorLift = 2.8f;
    [SerializeField] private float doorTime = 1.2f;
    [Tooltip("Сколько секунд мигает предупреждение перед открытием.")]
    [SerializeField] private float warningTime = 1.5f;
    [SerializeField] private Light warningLight;
    [SerializeField] private Renderer[] warningStrips;
    [SerializeField] private Color stripIdle = new Color(0.3f, 0.05f, 0.05f);
    [SerializeField] private Color stripAlarm = new Color(1f, 0.1f, 0.05f);
    [Tooltip("Кто внутри: выключены, пока камера закрыта.")]
    [SerializeField] private GameObject[] inmates;

    private Vector3 doorClosed;
    private bool opened;

    public bool IsOpened => opened;

    private void Awake()
    {
        if (door != null)
            doorClosed = door.localPosition;
        foreach (GameObject g in inmates)
        {
            if (g != null)
                g.SetActive(false);
        }
        SetAlarm(0f);
    }

    public void Open()
    {
        if (opened)
            return;
        opened = true;
        StartCoroutine(OpenRoutine());
    }

    private IEnumerator OpenRoutine()
    {
        GameSounds.PlayAt(SoundType.Alarm, transform.position + Vector3.up * 2f);

        float t = 0f;
        while (t < warningTime)
        {
            SetAlarm(Mathf.PingPong(t * 4f, 1f));
            t += Time.deltaTime;
            yield return null;
        }

        GameSounds.PlayAt(SoundType.DoorOpen, transform.position + Vector3.up);
        t = 0f;
        while (t < doorTime)
        {
            SetAlarm(Mathf.PingPong(t * 4f, 1f));
            if (door != null)
                door.localPosition = doorClosed + Vector3.up * doorLift * Mathf.SmoothStep(0f, 1f, t / doorTime);
            // Выходят, когда дверь поднялась наполовину.
            if (t >= doorTime * 0.5f)
                Release();
            t += Time.deltaTime;
            yield return null;
        }

        if (door != null)
        {
            door.localPosition = doorClosed + Vector3.up * doorLift;
            // Ушла в пол — прячем, чтобы не просвечивала сквозь прозрачную стену.
            door.gameObject.SetActive(false);
        }
        Release();
        SetAlarm(1f);
    }

    private void Release()
    {
        foreach (GameObject g in inmates)
        {
            if (g != null && !g.activeSelf)
                g.SetActive(true);
        }
    }

    private void SetAlarm(float k)
    {
        if (warningLight != null)
            warningLight.intensity = 6f * k;
        foreach (Renderer r in warningStrips)
        {
            if (r == null)
                continue;
            var block = new MaterialPropertyBlock();
            r.GetPropertyBlock(block);
            Color c = Color.Lerp(stripIdle, stripAlarm, k);
            block.SetColor("_BaseColor", c);
            block.SetColor("_EmissionColor", c * (0.5f + 2.5f * k));
            r.SetPropertyBlock(block);
        }
    }
}
