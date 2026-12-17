using UnityEngine;
using UnityEngine.UI;

// Добавляет звук нажатия всем кнопкам внутри Canvas.
public class ButtonSounds : MonoBehaviour
{
    private void Awake()
    {
        foreach (Button button in GetComponentsInChildren<Button>(true))
            button.onClick.AddListener(() => GameSounds.Play(SoundType.ButtonClick));
    }
}
