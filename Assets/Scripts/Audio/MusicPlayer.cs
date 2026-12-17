using UnityEngine;
using UnityEngine.Audio;

public enum MusicState
{
    Menu,
    Explore,
    Fight,
    Boss
}

// Музыка по слоям: у каждого состояния игры свой трек.
// При смене состояния один слой плавно уступает место другому.
public class MusicPlayer : MonoBehaviour
{
    [Header("Музыка")]
    [SerializeField] private AudioMixerGroup musicGroup;
    [SerializeField] private MusicLayer[] layers;
    [Tooltip("За сколько секунд появляется напряжённый слой.")]
    [SerializeField] private float fadeToFight = 1.5f;
    [Tooltip("За сколько секунд музыка успокаивается.")]
    [SerializeField] private float fadeToCalm = 4f;

    [Header("Гул станции: звучит под музыкой на всём уровне")]
    [SerializeField] private AudioSource ambience;
    [Range(0f, 1f)]
    [SerializeField] private float ambienceVolume = 0.5f;

    private MusicState state;

    public static MusicPlayer Instance { get; private set; }

    public MusicState State => state;

    private void Awake()
    {
        // Копию из новой сцены удаляет GameSounds на этом же объекте.
        if (Instance != null)
            return;

        Instance = this;

        foreach (MusicLayer layer in layers)
            layer.Create(gameObject, musicGroup);

        ambience.volume = 0f;
        ambience.loop = true;
        ambience.Play();
    }

    private void Update()
    {
        if (Instance != this)
            return;

        // На паузе время игры стоит, а музыка должна меняться плавно.
        float deltaTime = Mathf.Min(Time.unscaledDeltaTime, 0.1f);
        bool tense = state == MusicState.Fight || state == MusicState.Boss;
        float fadeTime = tense ? fadeToFight : fadeToCalm;

        foreach (MusicLayer layer in layers)
            layer.Update(layer.State == state, fadeTime, deltaTime);

        ambience.volume = Mathf.MoveTowards(
            ambience.volume,
            state == MusicState.Menu ? 0f : ambienceVolume,
            ambienceVolume * deltaTime / fadeToCalm);
    }

    public void SetState(MusicState newState)
    {
        if (state == newState)
            return;

        state = newState;
        Debug.Log("Музыка: " + state);
    }
}
