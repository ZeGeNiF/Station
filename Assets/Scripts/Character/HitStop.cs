using System.Collections;
using UnityEngine;

// Короткая заморозка кадра при попадании: и бьющий, и получивший удар
// на несколько миллисекунд замирают, удар ощущается весомее.
public class HitStop : MonoBehaviour
{
    // Насколько медленно идёт время во время заморозки (0 ломает ввод и физику).
    private const float FrozenScale = 0.02f;

    private static HitStop instance;
    private float until;
    private bool active;

    public static void Do(float seconds)
    {
        if (seconds <= 0f)
            return;
        // На паузе и в замедлении не вмешиваемся.
        if (instance == null || !instance.active)
        {
            if (!Mathf.Approximately(Time.timeScale, 1f))
                return;
        }

        if (instance == null)
        {
            var go = new GameObject("HitStop");
            DontDestroyOnLoad(go);
            instance = go.AddComponent<HitStop>();
        }

        instance.until = Mathf.Max(instance.until, Time.unscaledTime + seconds);
        if (!instance.active)
            instance.StartCoroutine(instance.Freeze());
    }

    private IEnumerator Freeze()
    {
        active = true;
        Time.timeScale = FrozenScale;
        while (Time.unscaledTime < until)
            yield return null;
        // Если за это время игру поставили на паузу, время не трогаем.
        if (Mathf.Approximately(Time.timeScale, FrozenScale))
            Time.timeScale = 1f;
        active = false;
    }
}
