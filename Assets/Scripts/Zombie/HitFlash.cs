using UnityEngine;

// Отклик на удар без прерывания: модель врага мелко трясётся.
// Материалы не трогает (свечение убрано: оно портило текстуры).
// Вешается на врага сам (ZombieHealth добавляет его при первом ударе).
public class HitFlash : MonoBehaviour
{
    [SerializeField] private float shakeAmount = 0.035f;
    [SerializeField] private float shakeTime = 0.12f;

    private Transform model;
    private Vector3 shakeOffset;
    private float start = -1f;

    public void Play(Transform shakeTarget)
    {
        RemoveShake();
        model = shakeTarget;
        start = Time.time;
    }

    private void LateUpdate()
    {
        if (start < 0f)
            return;

        // Тряска поверх анимации: в LateUpdate сдвиг снимается и ставится заново.
        RemoveShake();
        float t = Time.time - start;
        if (model == null || t >= shakeTime)
        {
            start = -1f;
            return;
        }

        float k = 1f - t / shakeTime;
        shakeOffset = Random.insideUnitSphere * shakeAmount * k;
        shakeOffset.y *= 0.3f;
        model.position += shakeOffset;
    }

    private void RemoveShake()
    {
        if (model != null)
            model.position -= shakeOffset;
        shakeOffset = Vector3.zero;
    }

    private void OnDisable()
    {
        RemoveShake();
    }
}
