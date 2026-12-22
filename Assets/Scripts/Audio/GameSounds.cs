using System;
using UnityEngine;
using UnityEngine.Audio;
using Random = UnityEngine.Random;

public enum SoundType
{
    ButtonClick,
    Pickup,
    KeyPickup,
    Repair,
    Footstep,
    EnemyHit,
    PlayerHurt,
    EnemyNotice,
    EnemyAttack,
    EnemyDeath,
    DoorOpen,
    DoorClose,
    DoorLocked,
    DoorUnlocked,
    Alarm,
    GameOver,
    Finish,
    Explosion,
    BossRoar,
    // Удар по броне босса (звука пока нет).
    ArmorHit
}

// Все звуковые эффекты игры в одном месте.
// Чтобы заменить звук, поменяйте клип в префабе AudioManager.
public class GameSounds : MonoBehaviour
{
    [Serializable]
    private class Sound
    {
        public SoundType type;
        [Tooltip("Если клипов несколько, каждый раз выбирается случайный.")]
        public AudioClip[] clips;
        [Range(0f, 1f)] public float volume = 0.5f;
        [Tooltip("Случайное изменение высоты, чтобы повторы не звучали одинаково.")]
        [Range(0f, 0.3f)] public float pitchSpread = 0.05f;
        [Tooltip("Такой же звук не запустится раньше этого времени.")]
        public float minInterval = 0.05f;

        [NonSerialized] public float nextTime;
        [NonSerialized] public int lastClip = -1;
    }

    [SerializeField] private AudioMixerGroup effectsGroup;
    [SerializeField] private int sourceCount = 16;
    [Tooltip("До этого расстояния звук в мире слышен в полную силу.")]
    [SerializeField] private float nearDistance = 3f;
    [Tooltip("Дальше этого расстояния звук в мире не слышен.")]
    [SerializeField] private float farDistance = 18f;
    [SerializeField] private Sound[] sounds;

    private static GameSounds instance;

    private AudioSource[] sources;

    private void Awake()
    {
        // Объект переходит между сценами, поэтому копия из новой сцены лишняя.
        if (instance != null)
        {
            Destroy(gameObject);
            return;
        }

        instance = this;
        DontDestroyOnLoad(gameObject);

        sources = new AudioSource[sourceCount];

        for (int i = 0; i < sourceCount; i++)
        {
            GameObject item = new GameObject("Sound " + i);
            item.transform.SetParent(transform);

            AudioSource source = item.AddComponent<AudioSource>();
            source.playOnAwake = false;
            source.outputAudioMixerGroup = effectsGroup;
            source.rolloffMode = AudioRolloffMode.Linear;
            source.minDistance = nearDistance;
            source.maxDistance = farDistance;
            source.dopplerLevel = 0f;
            sources[i] = source;
        }
    }

    // Звук без места: интерфейс и сам робот.
    public static void Play(SoundType type)
    {
        if (instance != null)
            instance.PlaySound(type, Vector3.zero, 0f, 1f);
    }

    // Звук в точке мира: слышно, с какой стороны он идёт.
    public static void PlayAt(SoundType type, Vector3 position, float pitch = 1f)
    {
        if (instance != null)
            instance.PlaySound(type, position, 1f, pitch);
    }

    private void PlaySound(
        SoundType type, Vector3 position, float spatialBlend, float pitch)
    {
        Sound sound = Array.Find(sounds, item => item.type == type);

        if (sound == null || sound.clips.Length == 0 ||
            Time.unscaledTime < sound.nextTime)
        {
            return;
        }

        // Все источники заняты: новый звук не обрывает старые.
        AudioSource source = Array.Find(sources, item => !item.isPlaying);

        if (source == null)
            return;

        sound.nextTime = Time.unscaledTime + sound.minInterval;

        source.transform.position = position;
        source.spatialBlend = spatialBlend;
        source.clip = ChooseClip(sound);
        source.volume = sound.volume;
        source.pitch = pitch *
            Random.Range(1f - sound.pitchSpread, 1f + sound.pitchSpread);
        source.Play();
    }

    // Не повторяет один и тот же клип два раза подряд.
    private static AudioClip ChooseClip(Sound sound)
    {
        int index = Random.Range(0, sound.clips.Length);

        if (index == sound.lastClip)
            index = (index + 1) % sound.clips.Length;

        sound.lastClip = index;
        return sound.clips[index];
    }
}
