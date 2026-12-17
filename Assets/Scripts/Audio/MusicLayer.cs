using System;
using UnityEngine;
using UnityEngine.Audio;

// Один слой музыки. Плавно появляется и затихает,
// а при повторе трек сам перетекает в своё начало.
[Serializable]
public class MusicLayer
{
    private const float LoopFadeTime = 4f;

    [SerializeField] private MusicState state;
    [SerializeField] private AudioClip clip;
    [Range(0f, 1f)]
    [SerializeField] private float volume = 0.4f;
    [Tooltip("С какой секунды начинать трек.")]
    [SerializeField] private float startTime;
    [Tooltip("За сколько секунд до конца запускать повтор. " +
             "0 — трек уже зациклен без паузы.")]
    [SerializeField] private float loopOverlap;
    [Tooltip("Каждый раз начинать заново, а не с места остановки.")]
    [SerializeField] private bool restart;

    private AudioSource current;
    private AudioSource next;
    private float weight;
    private float loopFade = 1f;

    public MusicState State => state;

    public void Create(GameObject owner, AudioMixerGroup group)
    {
        current = AddSource(owner, group);
        next = AddSource(owner, group);
    }

    public void Update(bool active, float fadeTime, float deltaTime)
    {
        if (clip == null || (!active && weight <= 0f))
            return;

        if (active && !current.isPlaying)
            StartPlaying();

        weight = Mathf.MoveTowards(
            weight, active ? 1f : 0f, deltaTime / Mathf.Max(fadeTime, 0.01f));
        loopFade = Mathf.MoveTowards(loopFade, 1f, deltaTime / LoopFadeTime);

        if (loopOverlap > 0f && current.time >= clip.length - loopOverlap)
            StartLoop();

        // По синусу громкость двух слоёв в середине перехода не проваливается.
        float layerVolume = volume * Mathf.Sin(weight * Mathf.PI * 0.5f);

        current.volume = layerVolume * Mathf.Sin(loopFade * Mathf.PI * 0.5f);
        next.volume = layerVolume;

        if (weight <= 0f)
        {
            current.Pause();
            next.Stop();
        }
    }

    private void StartPlaying()
    {
        if (restart || current.time <= 0f)
            current.time = startTime;

        loopFade = 1f;
        current.volume = 0f;
        current.Play();
    }

    // Конец трека доигрывает в одном источнике,
    // а начало уже звучит в другом.
    private void StartLoop()
    {
        (current, next) = (next, current);

        loopFade = 0f;
        current.volume = 0f;
        current.time = startTime;
        current.Play();
    }

    private AudioSource AddSource(GameObject owner, AudioMixerGroup group)
    {
        AudioSource source = owner.AddComponent<AudioSource>();

        source.clip = clip;
        source.playOnAwake = false;
        source.loop = loopOverlap <= 0f;
        source.outputAudioMixerGroup = group;
        source.priority = 0;
        source.volume = 0f;

        return source;
    }
}
