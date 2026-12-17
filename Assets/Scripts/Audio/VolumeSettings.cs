using UnityEngine;
using UnityEngine.Audio;
using UnityEngine.UI;

// Ползунки громкости. Значения сохраняются между запусками игры.
// Скрипт висит на включённом объекте, чтобы громкость
// применялась сразу, а не после открытия настроек.
public class VolumeSettings : MonoBehaviour
{
    private const string MusicParameter = "MusicVolume";
    private const string EffectsParameter = "EffectsVolume";

    [SerializeField] private AudioMixer mixer;
    [SerializeField] private Slider musicSlider;
    [SerializeField] private Slider effectsSlider;
    [Range(0f, 1f)]
    [SerializeField] private float defaultVolume = 0.8f;

    // В Awake микшер ещё не принимает значения, поэтому Start.
    private void Start()
    {
        SetupSlider(musicSlider, MusicParameter);
        SetupSlider(effectsSlider, EffectsParameter);
    }

    private void SetupSlider(Slider slider, string parameter)
    {
        float value = PlayerPrefs.GetFloat(parameter, defaultVolume);

        slider.SetValueWithoutNotify(value);
        Apply(parameter, value);

        slider.onValueChanged.AddListener(newValue =>
        {
            Apply(parameter, newValue);
            PlayerPrefs.SetFloat(parameter, newValue);

            // Пример эффекта, чтобы громкость можно было оценить на слух.
            if (parameter == EffectsParameter)
                GameSounds.Play(SoundType.Pickup);
        });
    }

    // Слух воспринимает громкость нелинейно, поэтому
    // положение ползунка переводится в децибелы.
    private void Apply(string parameter, float value)
    {
        mixer.SetFloat(parameter, Mathf.Log10(Mathf.Max(value, 0.0001f)) * 20f);
    }
}
