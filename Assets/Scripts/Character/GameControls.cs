using System;
using UnityEngine;
using UnityEngine.InputSystem;

// Действия игрока, которые можно переназначить в настройках.
public enum GameAction
{
    MoveForward,
    MoveBack,
    MoveLeft,
    MoveRight,
    ArmAttack,
    LegAttack,
    SwitchSide,
    Block,
    Dodge,
    Aim,
    NextTarget,
    PrevTarget,
    Interact,
    RepairMenu
}

// Все клавиши управления в одном месте. У каждого действия одна привязка,
// она хранится в PlayerPrefs и меняется на странице «Управление».
// Скрипты робота спрашивают отсюда, а не напрямую у клавиатуры и мыши.
public static class GameControls
{
    private const string PrefsPrefix = "Controls.Bind.";

    private static readonly string[] Defaults =
    {
        "<Keyboard>/w",
        "<Keyboard>/s",
        "<Keyboard>/a",
        "<Keyboard>/d",
        "<Mouse>/leftButton",
        "<Mouse>/rightButton",
        "<Keyboard>/e",
        "<Keyboard>/shift",
        "<Keyboard>/space",
        "<Mouse>/middleButton",
        "<Mouse>/scroll/up",
        "<Mouse>/scroll/down",
        "<Keyboard>/f",
        "<Keyboard>/h"
    };

    private static readonly string[] Names =
    {
        "Вперёд",
        "Назад",
        "Влево",
        "Вправо",
        "Удар рукой",
        "Удар ногой",
        "Смена стороны",
        "Блок (удерживать)",
        "Уклонение",
        "Прицел",
        "Следующая цель",
        "Предыдущая цель",
        "Подобрать / заменить",
        "Меню ремонта"
    };

    public static readonly int Count = Enum.GetValues(typeof(GameAction)).Length;

    private static InputAction[] actions;
    private static InputAction move;

    // Сообщает интерфейсу, что привязки поменялись.
    public static event Action Changed;

    // Перемещение (WASD или то, что назначил игрок) как Vector3: x — вбок, z — вперёд.
    public static InputAction Move
    {
        get
        {
            EnsureCreated();
            return move;
        }
    }

    public static bool Pressed(GameAction action) => Get(action).WasPressedThisFrame();
    public static bool Held(GameAction action) => Get(action).IsPressed();
    public static bool Released(GameAction action) => Get(action).WasReleasedThisFrame();

    public static string DisplayName(GameAction action) => Names[(int)action];

    public static string GetPath(GameAction action)
    {
        return PlayerPrefs.GetString(PrefsPrefix + action, Defaults[(int)action]);
    }

    // Название клавиши для экрана: «E», «ЛКМ», «Колесо вверх» и т.п.
    public static string KeyName(GameAction action) => KeyNameForPath(GetPath(action));

    public static string KeyNameForPath(string path)
    {
        switch (path)
        {
            case "<Mouse>/leftButton": return "ЛКМ";
            case "<Mouse>/rightButton": return "ПКМ";
            case "<Mouse>/middleButton": return "СКМ";
            case "<Mouse>/forwardButton": return "Мышь 4";
            case "<Mouse>/backButton": return "Мышь 5";
            case "<Mouse>/scroll/up": return "Колесо вверх";
            case "<Mouse>/scroll/down": return "Колесо вниз";
            case "<Keyboard>/shift": return "Shift";
            case "<Keyboard>/ctrl": return "Ctrl";
            case "<Keyboard>/alt": return "Alt";
            case "<Keyboard>/space": return "Пробел";
        }

        string shown = InputControlPath.ToHumanReadableString(path,
            InputControlPath.HumanReadableStringOptions.OmitDevice);
        return string.IsNullOrEmpty(shown) ? path : shown.ToUpperInvariant();
    }

    // Назначает клавишу. Если она уже занята другим действием,
    // то действие получает прежнюю клавишу этого — клавиши меняются местами.
    public static void SetPath(GameAction action, string path)
    {
        string old = GetPath(action);
        if (old == path)
            return;

        for (int i = 0; i < Count; i++)
        {
            var other = (GameAction)i;
            if (other != action && GetPath(other) == path)
                Store(other, old);
        }

        Store(action, path);
        PlayerPrefs.Save();
        Rebuild();
    }

    public static void ResetAll()
    {
        for (int i = 0; i < Count; i++)
            PlayerPrefs.DeleteKey(PrefsPrefix + (GameAction)i);
        PlayerPrefs.Save();
        Rebuild();
    }

    private static void Store(GameAction action, string path)
    {
        if (path == Defaults[(int)action])
            PlayerPrefs.DeleteKey(PrefsPrefix + action);
        else
            PlayerPrefs.SetString(PrefsPrefix + action, path);
    }

    private static InputAction Get(GameAction action)
    {
        EnsureCreated();
        return actions[(int)action];
    }

    private static void EnsureCreated()
    {
        if (actions == null)
            Rebuild();
    }

    // Пересоздаёт действия под текущие клавиши. Вызывается редко:
    // при первом обращении и после изменения настроек.
    private static void Rebuild()
    {
        Dispose();

        actions = new InputAction[Count];
        for (int i = 0; i < Count; i++)
        {
            var action = (GameAction)i;
            actions[i] = new InputAction(action.ToString(), InputActionType.Button, GetPath(action));
            actions[i].Enable();
        }

        move = new InputAction("Move", InputActionType.Value, expectedControlType: "Vector3");
        move.AddCompositeBinding("3DVector")
            .With("Forward", GetPath(GameAction.MoveForward))
            .With("Backward", GetPath(GameAction.MoveBack))
            .With("Left", GetPath(GameAction.MoveLeft))
            .With("Right", GetPath(GameAction.MoveRight));
        move.Enable();

        Changed?.Invoke();
    }

    private static void Dispose()
    {
        if (actions != null)
        {
            foreach (InputAction action in actions)
                action?.Dispose();
        }
        move?.Dispose();
        actions = null;
        move = null;
    }

    // Статика переживает перезапуск Play Mode без перезагрузки домена.
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStatics()
    {
        Dispose();
        Changed = null;
    }
}
