using UnityEngine;
using TMPro;

// Короткие сообщения и подсказки внизу экрана.
public class LevelMessages : MonoBehaviour
{
    [SerializeField] private GameObject panel;
    [SerializeField] private TMP_Text messageText;

    private static LevelMessages instance;
    private float hideTime;

    private void Awake()
    {
        instance = this;
        panel.SetActive(false);
    }

    private void Update()
    {
        if (panel.activeSelf && Time.time >= hideTime)
            panel.SetActive(false);
    }

    public static void Show(string message, float duration = 4f)
    {
        if (instance == null || string.IsNullOrEmpty(message))
            return;

        instance.messageText.text = message;
        instance.hideTime = Time.time + duration;
        instance.panel.SetActive(true);
    }
}
