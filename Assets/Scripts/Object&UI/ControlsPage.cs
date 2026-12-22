using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UI;

// Страница «Управление»: список действий с клавишами и режимы управления.
// Строки собираются из шаблонов при первом открытии, поэтому новые
// действия из GameControls появляются здесь сами.
// Нажатие на клавишу действия — ждём новую клавишу (Esc — отмена).
public class ControlsPage : MonoBehaviour
{
    [SerializeField] private RectTransform content;
    [SerializeField] private TMP_Text labelTemplate;
    [SerializeField] private Button buttonTemplate;
    [SerializeField] private float rowHeight = 58f;
    [SerializeField] private Vector2 buttonSize = new Vector2(380f, 50f);
    [SerializeField] private float labelWidth = 520f;

    public static bool IsRebinding { get; private set; }

    // Esc, которым отменили назначение, не должен заодно закрыть настройки.
    public static bool BlocksEscape => IsRebinding || Time.frameCount <= lastRebindFrame + 1;
    private static int lastRebindFrame = -10;

    private bool waitMouseRelease;

    private readonly Dictionary<GameAction, TMP_Text> keyTexts = new();
    private TMP_Text aimModeText;
    private TMP_Text sideModeText;
    private InputActionRebindingExtensions.RebindingOperation rebind;
    private float ignoreClicksUntil;
    private bool built;

    private void OnEnable()
    {
        if (!built)
            Build();
        Refresh();
    }

    private void OnDisable()
    {
        CancelRebind();
    }

    private void OnDestroy()
    {
        CancelRebind();
    }

    private void Build()
    {
        built = true;
        labelTemplate.gameObject.SetActive(false);
        buttonTemplate.gameObject.SetActive(false);

        AddHeader("КЛАВИШИ");
        for (int i = 0; i < GameControls.Count; i++)
        {
            var action = (GameAction)i;
            keyTexts[action] = AddRow(GameControls.DisplayName(action), () => StartRebind(action));
        }

        AddHeader("РЕЖИМЫ");
        aimModeText = AddRow("Прицел", () =>
        {
            ControlSettings.AimToggle = !ControlSettings.AimToggle;
            Refresh();
        });
        sideModeText = AddRow("Смена стороны", () =>
        {
            ControlSettings.SideMode = (SideSwitchMode)(((int)ControlSettings.SideMode + 1) % 3);
            Refresh();
        });

        AddRow("", () =>
        {
            GameControls.ResetAll();
            ControlSettings.ResetAll();
            Refresh();
        }).text = "СБРОСИТЬ ВСЁ";
    }

    private RectTransform AddLine(string name)
    {
        var line = new GameObject(name, typeof(RectTransform), typeof(LayoutElement));
        var rect = (RectTransform)line.transform;
        rect.SetParent(content, false);
        line.GetComponent<LayoutElement>().preferredHeight = rowHeight;
        return rect;
    }

    private void AddHeader(string text)
    {
        RectTransform line = AddLine("Header " + text);
        TMP_Text label = Instantiate(labelTemplate, line);
        label.gameObject.SetActive(true);
        label.text = text;
        label.alignment = TextAlignmentOptions.Center;
        label.color = new Color(0.55f, 0.85f, 1f, 1f);
        Stretch(label.rectTransform);
    }

    // Строка: подпись слева, кнопка справа. Возвращает текст кнопки.
    private TMP_Text AddRow(string caption, UnityEngine.Events.UnityAction onClick)
    {
        RectTransform line = AddLine("Row " + caption);
        float total = labelWidth + 20f + buttonSize.x;

        TMP_Text label = Instantiate(labelTemplate, line);
        label.gameObject.SetActive(true);
        label.text = caption;
        label.alignment = TextAlignmentOptions.Left;
        RectTransform labelRect = label.rectTransform;
        labelRect.anchorMin = labelRect.anchorMax = new Vector2(0.5f, 0.5f);
        labelRect.sizeDelta = new Vector2(labelWidth, rowHeight);
        labelRect.anchoredPosition = new Vector2(-total / 2f + labelWidth / 2f, 0f);

        Button button = Instantiate(buttonTemplate, line);
        button.gameObject.SetActive(true);
        button.onClick.RemoveAllListeners();
        button.onClick.AddListener(() =>
        {
            if (Time.unscaledTime < ignoreClicksUntil || IsRebinding || waitMouseRelease)
                return;
            onClick();
        });
        RectTransform buttonRect = (RectTransform)button.transform;
        buttonRect.anchorMin = buttonRect.anchorMax = new Vector2(0.5f, 0.5f);
        buttonRect.sizeDelta = buttonSize;
        buttonRect.anchoredPosition = new Vector2(total / 2f - buttonSize.x / 2f, 0f);

        return button.GetComponentInChildren<TMP_Text>(true);
    }

    private static void Stretch(RectTransform rect)
    {
        rect.anchorMin = Vector2.zero;
        rect.anchorMax = Vector2.one;
        rect.offsetMin = rect.offsetMax = Vector2.zero;
    }

    private void Refresh()
    {
        foreach (var pair in keyTexts)
            pair.Value.text = GameControls.KeyName(pair.Key);

        if (aimModeText != null)
            aimModeText.text = ControlSettings.AimToggle ? "Нажатие — вкл/выкл" : "Удерживать";

        if (sideModeText != null)
        {
            switch (ControlSettings.SideMode)
            {
                case SideSwitchMode.HoldLeft: sideModeText.text = "Удерживать — левая"; break;
                case SideSwitchMode.HoldRight: sideModeText.text = "Удерживать — правая"; break;
                default: sideModeText.text = "Нажатие"; break;
            }
        }
    }

    private void StartRebind(GameAction action)
    {
        CancelRebind();

        IsRebinding = true;
        rebindAction = action;
        SetListScroll(false);
        keyTexts[action].text = "Нажмите… (Esc — отмена)";

        // Отдельное временное действие только для того, чтобы поймать клавишу.
        var listener = new InputAction("Listen", InputActionType.Button, "<Keyboard>/anyKey");
        rebind = listener.PerformInteractiveRebinding(0)
            .WithControlsHavingToMatchPath("<Keyboard>")
            .WithControlsHavingToMatchPath("<Mouse>")
            .WithControlsExcluding("<Keyboard>/anyKey")
            .WithControlsExcluding("<Mouse>/position")
            .WithControlsExcluding("<Mouse>/delta")
            .WithControlsExcluding("<Mouse>/scroll")
            .WithControlsExcluding("<Mouse>/scroll/x")
            .WithControlsExcluding("<Mouse>/scroll/y")
            .WithControlsExcluding("<Mouse>/scroll/left")
            .WithControlsExcluding("<Mouse>/scroll/right")
            .WithControlsExcluding("<Mouse>/press")
            .WithCancelingThrough("<Keyboard>/escape")
            .OnMatchWaitForAnother(0.05f)
            .OnComplete(op =>
            {
                string path = NormalizePath(op.selectedControl);
                FinishRebind(listener);
                if (!string.IsNullOrEmpty(path))
                    GameControls.SetPath(action, path);
                Refresh();
            })
            .OnCancel(op =>
            {
                FinishRebind(listener);
                Refresh();
            });
        rebindListener = listener;
        rebind.Start();
    }

    private GameAction rebindAction;
    private InputAction rebindListener;
    private ScrollRect listScroll;

    // Назначение колесом: прерываем обычное и записываем путь сами.
    private void CompleteWithPath(string path)
    {
        InputAction listener = rebindListener;
        GameAction action = rebindAction;
        rebind.Dispose();
        rebind = null;
        FinishRebind(listener);
        GameControls.SetPath(action, path);
        Refresh();
    }

    // Пока ждём клавишу, колесо не листает список.
    private void SetListScroll(bool enabled)
    {
        if (listScroll == null)
            listScroll = GetComponentInChildren<ScrollRect>(true);
        if (listScroll != null)
            listScroll.enabled = enabled;
    }

    // Левый и правый Shift/Ctrl/Alt считаются одной клавишей.
    private static string NormalizePath(InputControl control)
    {
        if (control == null)
            return null;

        string device = control.device is Keyboard ? "Keyboard" : control.device is Mouse ? "Mouse" : control.device.layout;
        string path = "<" + device + ">/" + control.path.Substring(control.device.path.Length + 1);
        switch (path)
        {
            case "<Keyboard>/leftShift":
            case "<Keyboard>/rightShift": return "<Keyboard>/shift";
            case "<Keyboard>/leftCtrl":
            case "<Keyboard>/rightCtrl": return "<Keyboard>/ctrl";
            case "<Keyboard>/leftAlt":
            case "<Keyboard>/rightAlt": return "<Keyboard>/alt";
        }
        return path;
    }

    private void FinishRebind(InputAction listener)
    {
        rebind?.Dispose();
        rebind = null;
        listener.Dispose();
        rebindListener = null;
        IsRebinding = false;
        SetListScroll(true);
        // Клик мышью, которым назначили клавишу, не должен нажать кнопку под курсором.
        ignoreClicksUntil = Time.unscaledTime + 0.1f;
        waitMouseRelease = true;
        lastRebindFrame = Time.frameCount;
    }

    private void Update()
    {
        // Колесо мыши — ось, а не кнопка, поэтому само назначение его не ловит.
        if (IsRebinding && rebind != null && Mouse.current != null)
        {
            float wheel = Mouse.current.scroll.ReadValue().y;
            if (Mathf.Abs(wheel) > 0.01f)
            {
                CompleteWithPath(wheel > 0f ? "<Mouse>/scroll/up" : "<Mouse>/scroll/down");
                return;
            }
        }

        if (!waitMouseRelease)
            return;

        Mouse mouse = Mouse.current;
        bool anyHeld = mouse != null && (mouse.leftButton.isPressed || mouse.rightButton.isPressed ||
            mouse.middleButton.isPressed || mouse.forwardButton.isPressed || mouse.backButton.isPressed);
        if (!anyHeld)
        {
            waitMouseRelease = false;
            ignoreClicksUntil = Time.unscaledTime + 0.05f;
        }
    }

    private void CancelRebind()
    {
        if (rebind != null)
            rebind.Cancel();
        IsRebinding = false;
    }

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStatics()
    {
        IsRebinding = false;
        lastRebindFrame = -10;
    }
}
