
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;
using TMPro;
using System.Collections.Generic;

public class MainMenuController : MonoBehaviour
{
    [Header("Панели")]
    [SerializeField] private GameObject mainMenuPanel;
    [SerializeField] private GameObject settingsPanel;
    [SerializeField] private GameObject pausePanel;
    [SerializeField] private GameObject gameplayHUD;

    [Header("Настройки")]
    [SerializeField] private TMP_Dropdown resolutionDropdown;

    [Header("Сцены (пусто — меню и игра в одной сцене)")]
    [SerializeField] private string gameSceneName;
    [SerializeField] private string menuSceneName;

    private readonly List<Resolution> availableResolutions = new List<Resolution>();

    private bool isPaused = false;
    private bool gameStarted = false;

    private enum SettingsSource
    {
        MainMenu,
        Pause
    }

    private SettingsSource settingsSource = SettingsSource.MainMenu;

    private static bool startImmediately = false;

    private void Start()
    {
        if (settingsPanel != null)
            settingsPanel.SetActive(false);

        if (pausePanel != null)
            pausePanel.SetActive(false);

        // В сцене уровня нет главного меню: игра начинается сразу.
        if (startImmediately || !string.IsNullOrEmpty(menuSceneName))
        {
            startImmediately = false;
            BeginGame();
        }
        else
        {
            gameStarted = false;
            isPaused = false;
            Time.timeScale = 0f;

            if (mainMenuPanel != null)
                mainMenuPanel.SetActive(true);

            if (gameplayHUD != null)
                gameplayHUD.SetActive(false);
        }

        if (resolutionDropdown != null)
            SetupResolutionDropdown();
    }

    private void Update()
    {
        if (!gameStarted)
            return;

        // Esc при открытом меню ремонта закрывает только его.
        if (RepairMenu.IsOpen)
            return;

        // Esc во время назначения клавиши отменяет только назначение.
        if (ControlsPage.BlocksEscape)
            return;

        if (Keyboard.current != null &&
            Keyboard.current.escapeKey.wasPressedThisFrame)
        {
            if (settingsPanel != null && settingsPanel.activeSelf)
            {
                BackFromSettings();
            }
            else
            {
                TogglePause();
            }
        }
    }

    public void NewGame()
    {
        if (!string.IsNullOrEmpty(gameSceneName))
        {
            Time.timeScale = 1f;
            SceneManager.LoadScene(gameSceneName);
            return;
        }

        RestartFromGameOver();
    }

    private void BeginGame()
    {
        gameStarted = true;
        isPaused = false;

        if (mainMenuPanel != null)
            mainMenuPanel.SetActive(false);

        if (settingsPanel != null)
            settingsPanel.SetActive(false);

        if (pausePanel != null)
            pausePanel.SetActive(false);

        if (gameplayHUD != null)
            gameplayHUD.SetActive(true);

        Time.timeScale = 1f;
        Debug.Log("Игра запущена");
    }

    // Настройки из главного меню.
    public void OpenSettings()
    {
        settingsSource = SettingsSource.MainMenu;

        if (mainMenuPanel != null)
            mainMenuPanel.SetActive(false);

        if (pausePanel != null)
            pausePanel.SetActive(false);

        if (settingsPanel != null)
            settingsPanel.SetActive(true);

        Debug.Log("Настройки открыты из главного меню");
    }

    // Настройки из меню паузы.
    public void OpenPauseSettings()
    {
        settingsSource = SettingsSource.Pause;

        if (pausePanel != null)
            pausePanel.SetActive(false);

        if (mainMenuPanel != null)
            mainMenuPanel.SetActive(false);

        if (settingsPanel != null)
            settingsPanel.SetActive(true);

        Debug.Log("Настройки открыты из паузы");
    }

    // Возврат из настроек.
    public void BackFromSettings()
    {
        if (settingsPanel != null)
            settingsPanel.SetActive(false);

        if (settingsSource == SettingsSource.Pause)
        {
            isPaused = true;

            if (pausePanel != null)
                pausePanel.SetActive(true);

            Time.timeScale = 0f;

            Debug.Log("Возврат из настроек в меню паузы");
        }
        else
        {
            if (mainMenuPanel != null)
                mainMenuPanel.SetActive(true);

            Time.timeScale = 0f;

            Debug.Log("Возврат из настроек в главное меню");
        }
    }

    public void BackToMainMenu()
    {
        if (settingsPanel != null)
            settingsPanel.SetActive(false);

        if (mainMenuPanel != null)
            mainMenuPanel.SetActive(true);

        settingsSource = SettingsSource.MainMenu;
        Time.timeScale = 0f;
    }

    // Экран поражения или финала открыт: Esc больше не работает.
    public void BlockPause()
    {
        gameStarted = false;
    }

    // Пауза.
    public void TogglePause()
    {
        if (!gameStarted || pausePanel == null)
            return;

        isPaused = !isPaused;

        pausePanel.SetActive(isPaused);
        Time.timeScale = isPaused ? 0f : 1f;

        Debug.Log(isPaused ? "Игра поставлена на паузу" : "Игра продолжена");
    }

    public void ResumeGame()
    {
        isPaused = false;

        if (pausePanel != null)
            pausePanel.SetActive(false);

        if (settingsPanel != null)
            settingsPanel.SetActive(false);

        Time.timeScale = 1f;
    }

    // Возврат в главное меню без загрузки другой сцены.
    public void ReturnToMainMenu()
    {
        if (!string.IsNullOrEmpty(menuSceneName))
        {
            SceneManager.LoadScene(menuSceneName);
            return;
        }

        gameStarted = false;
        isPaused = false;
        settingsSource = SettingsSource.MainMenu;

        if (pausePanel != null)
            pausePanel.SetActive(false);

        if (settingsPanel != null)
            settingsPanel.SetActive(false);

        if (gameplayHUD != null)
            gameplayHUD.SetActive(false);

        if (mainMenuPanel != null)
            mainMenuPanel.SetActive(true);

        Time.timeScale = 0f;
    }

    // Перезапуск текущей сцены.
    public void RestartFromGameOver()
    {
        startImmediately = true;
        Time.timeScale = 1f;

        SceneManager.LoadScene(SceneManager.GetActiveScene().buildIndex);
    }

    // Настройки разрешения экрана.
    private void SetupResolutionDropdown()
    {
        availableResolutions.Clear();

        availableResolutions.Add(new Resolution { width = 1280, height = 720 });
        availableResolutions.Add(new Resolution { width = 1920, height = 1080 });

        resolutionDropdown.ClearOptions();

        List<string> options = new List<string>();

        foreach (Resolution resolution in availableResolutions)
        {
            options.Add(resolution.width + " x " + resolution.height);
        }

        resolutionDropdown.AddOptions(options);

        int currentIndex = Screen.width >= 1920 ? 1 : 0;

        resolutionDropdown.SetValueWithoutNotify(currentIndex);
        resolutionDropdown.RefreshShownValue();

        resolutionDropdown.onValueChanged.RemoveListener(ChangeResolution);
        resolutionDropdown.onValueChanged.AddListener(ChangeResolution);
    }

    private void ChangeResolution(int index)
    {
        if (index < 0 || index >= availableResolutions.Count)
            return;

        Resolution resolution = availableResolutions[index];

        Screen.SetResolution(
            resolution.width,
            resolution.height,
            FullScreenMode.FullScreenWindow
        );
    }

    public void ExitGame()
    {
        Debug.Log("Выход из игры");
        Application.Quit();
    }
}
