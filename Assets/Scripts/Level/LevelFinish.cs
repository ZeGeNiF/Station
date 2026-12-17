using UnityEngine;
using TMPro;

// Конец пролога: игрок прошёл через дверь за комнатой босса.
public class LevelFinish : MonoBehaviour
{
    [SerializeField] private GameObject finishPanel;
    [SerializeField] private GameObject gameplayHUD;
    [SerializeField] private TMP_Text resultText;
    [SerializeField] private MainMenuController menuController;

    private bool finished;

    private void Awake()
    {
        finishPanel.SetActive(false);
    }

    private void OnTriggerEnter(Collider other)
    {
        if (finished || !other.CompareTag("Player"))
            return;

        finished = true;
        GameSounds.Play(SoundType.Finish);

        int seconds = Mathf.RoundToInt(Time.timeSinceLevelLoad);
        ResourceInventory resources = other.GetComponent<ResourceInventory>();

        resultText.text =
            "Время: " + (seconds / 60) + " мин " + (seconds % 60) + " с\n" +
            "Металлолом: " + (resources != null ? resources.Scrap : 0) + "\n" +
            "Микросхемы: " + (resources != null ? resources.Chips : 0);

        menuController.BlockPause();
        gameplayHUD.SetActive(false);
        finishPanel.SetActive(true);
        Time.timeScale = 0f;

        Debug.Log("Пролог пройден");
    }
}
