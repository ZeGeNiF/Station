
using UnityEngine;

public class GameOverManager : MonoBehaviour
{
    [Header("Экран поражения")]
    [SerializeField] private GameObject gameOverPanel;
    [SerializeField] private GameObject gameplayHUD;

    [Header("Управление меню")]
    [SerializeField] private MainMenuController mainMenuController;

    private bool gameEnded = false;

    private void Awake()
    {
        Time.timeScale = 1f;

        if (gameOverPanel == null)
        {
            Debug.LogError("GameOverPanel не назначена!", this);
            return;
        }

        gameOverPanel.SetActive(false);

        if (gameplayHUD == null)
        {
            Debug.LogError("GameplayHUD не назначен!", this);
        }

        if (mainMenuController == null)
        {
            Debug.LogError("MainMenuController не назначен!", this);
        }
    }

    public void ShowGameOver()
    {
        if (gameEnded || gameOverPanel == null)
            return;

        gameEnded = true;
        GameSounds.Play(SoundType.GameOver);

        if (mainMenuController != null)
            mainMenuController.BlockPause();

        if (gameplayHUD != null)
            gameplayHUD.SetActive(false);

        gameOverPanel.SetActive(true);

        Time.timeScale = 0f;

        Debug.Log("Game Over");
    }

    // Кнопка «Новая попытка»

    public void RestartGame()
    {
        if (mainMenuController == null)
        {
            Debug.LogError("Не назначен MainMenuController!", this);
            return;
        }

        mainMenuController.RestartFromGameOver();
    }

    // Кнопка «Главное меню»

    public void ReturnToMainMenu()
    {
        gameEnded = false;

        if (gameOverPanel != null)
            gameOverPanel.SetActive(false);

        if (gameplayHUD != null)
            gameplayHUD.SetActive(false);

        if (mainMenuController != null)
            mainMenuController.ReturnToMainMenu();

        Time.timeScale = 0f;
    }
}
