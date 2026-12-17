using UnityEngine;

// Подсказка обучения: показывается один раз, когда игрок входит в зону.
public class HintZone : MonoBehaviour
{
    [TextArea]
    [SerializeField] private string hint;
    [SerializeField] private float duration = 6f;

    private bool shown;

    private void OnTriggerEnter(Collider other)
    {
        if (shown || !other.CompareTag("Player"))
            return;

        shown = true;
        LevelMessages.Show(hint, duration);
    }
}
