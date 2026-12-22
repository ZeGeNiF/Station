using UnityEngine;

// Как работает смена стороны конечностей.
public enum SideSwitchMode
{
    Press,      // нажатие переключает сторону
    HoldLeft,   // активна правая, пока клавиша зажата — левая
    HoldRight   // активна левая, пока клавиша зажата — правая
}

// Настройки управления, сохраняются между запусками.
// Клавиши хранит GameControls, здесь — режимы работы.
public static class ControlSettings
{
    private const string AimToggleKey = "Controls.AimToggle";
    private const string SideModeKey = "Controls.SideMode";

    // true — прицел включается и выключается нажатием,
    // false — работает, пока клавиша удерживается.
    public static bool AimToggle
    {
        get => PlayerPrefs.GetInt(AimToggleKey, 1) == 1;
        set
        {
            PlayerPrefs.SetInt(AimToggleKey, value ? 1 : 0);
            PlayerPrefs.Save();
        }
    }

    public static SideSwitchMode SideMode
    {
        get => (SideSwitchMode)Mathf.Clamp(PlayerPrefs.GetInt(SideModeKey, 0), 0, 2);
        set
        {
            PlayerPrefs.SetInt(SideModeKey, (int)value);
            PlayerPrefs.Save();
        }
    }

    public static void ResetAll()
    {
        PlayerPrefs.DeleteKey(AimToggleKey);
        PlayerPrefs.DeleteKey(SideModeKey);
        PlayerPrefs.Save();
    }
}
