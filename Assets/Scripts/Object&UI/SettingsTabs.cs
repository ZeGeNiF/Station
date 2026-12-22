using UnityEngine;
using UnityEngine.UI;

// Вкладки окна настроек: Видео, Аудио, Управление.
// Видна одна страница, кнопка открытой вкладки подсвечена.
public class SettingsTabs : MonoBehaviour
{
    [SerializeField] private Button[] tabs;
    [SerializeField] private GameObject[] pages;
    [SerializeField] private Color activeTint = new Color(0.55f, 0.85f, 1f, 1f);
    [SerializeField] private Color inactiveTint = new Color(1f, 1f, 1f, 0.55f);

    // Последняя открытая вкладка сохраняется, пока игра запущена.
    private static int lastTab;

    private void Awake()
    {
        for (int i = 0; i < tabs.Length; i++)
        {
            int index = i;
            tabs[i].onClick.AddListener(() => Show(index));
        }
    }

    private void OnEnable()
    {
        Show(Mathf.Clamp(lastTab, 0, pages.Length - 1));
    }

    public void Show(int index)
    {
        if (ControlsPage.IsRebinding)
            return;

        lastTab = index;

        for (int i = 0; i < pages.Length; i++)
        {
            if (pages[i] != null)
                pages[i].SetActive(i == index);
        }

        for (int i = 0; i < tabs.Length; i++)
        {
            if (tabs[i] != null && tabs[i].targetGraphic != null)
                tabs[i].targetGraphic.color = i == index ? activeTint : inactiveTint;
        }
    }

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStatics() => lastTab = 0;
}
