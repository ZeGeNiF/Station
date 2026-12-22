using UnityEngine;

// Падение робота от сильного удара: заваливается назад, лежит и встаёт.
// Вздрагивание от обычного удара: корпус дёргается назад, пока оно идёт — робот ничего не делает.
// Пока лежит — не ходит, не бьёт, не блокирует и не уворачивается.
// Своего клипа нет: всё тело поворачивается вокруг ступней поверх анимации.
[DefaultExecutionOrder(200)]
public class PlayerKnockdown : MonoBehaviour
{
    [SerializeField] private float fallTime = 0.3f;
    [SerializeField] private float lieTime = 0.9f;
    [SerializeField] private float riseTime = 0.5f;
    [SerializeField] private float fallAngle = 82f;
    [Tooltip("После подъёма столько секунд снова сбить с ног нельзя.")]
    [SerializeField] private float immunityAfter = 1f;

    [Header("Вздрагивание от удара")]
    [SerializeField] private float flinchTime = 0.32f;
    [SerializeField] private float flinchAngle = 16f;

    private PlayerHealth health;
    private PlayerBlock block;
    private Transform hips;
    private Transform spine;
    private float flinchStart = -1f;
    private Vector3 flinchAxis;
    private float lieFor;
    private float start = -1f;
    private Vector3 fallAxis;
    private float immuneUntil;

    private float Total => fallTime + lieFor + riseTime;

    public bool IsDown => start >= 0f && Time.time < start + Total;

    public bool IsFlinching => flinchStart >= 0f && Time.time < flinchStart + flinchTime;

    // Лежит или вздрагивает: не ходит, не бьёт, не блокирует, не уворачивается.
    // Лёгкое вздрагивание (укус вцепившегося Клеща) только видно, но не мешает действовать.
    public bool IsHelpless => IsDown || (IsFlinching && !lightFlinch);
    private bool lightFlinch;

    private void Awake()
    {
        health = GetComponent<PlayerHealth>();
        block = GetComponent<PlayerBlock>();
        var animator = GetComponent<Animator>();
        if (animator != null && animator.isHuman)
            hips = animator.GetBoneTransform(HumanBodyBones.Hips);
        if (animator != null && animator.isHuman)
            spine = animator.GetBoneTransform(HumanBodyBones.Spine);
        lieFor = lieTime;
    }

    // Сбивает с ног и отбрасывает от attackerPosition на pushDistance метров.
    // Возвращает false, если сбить сейчас нельзя.
    // lie — сколько лежать, с (0 — обычное время).
    public bool KnockDown(Vector3 attackerPosition, float pushDistance, float lie = 0f)
    {
        if (health == null || health.IsDead || IsDown || Time.time < immuneUntil)
            return false;

        if (block != null)
        {
            block.FaceAttacker(attackerPosition);
            block.Push(attackerPosition, pushDistance);
        }

        // Падает назад — от врага.
        Vector3 away = transform.position - attackerPosition;
        away.y = 0f;
        if (away.sqrMagnitude < 0.0001f)
            away = -transform.forward;
        fallAxis = Vector3.Cross(Vector3.up, away.normalized);

        lieFor = lie > 0f ? lie : lieTime;
        flinchStart = -1f;
        start = Time.time;
        immuneUntil = start + Total + immunityAfter;
        GameSounds.PlayAt(SoundType.PlayerHurt, transform.position + Vector3.up);
        return true;
    }

    // Обычный удар: короткий рывок корпуса назад от врага. Новый удар начинает его заново.
    public void Flinch(Vector3? attackerPosition, bool light = false)
    {
        if (health == null || health.IsDead || IsDown)
            return;
        // Лёгкий удар не делает лёгким уже идущее тяжёлое вздрагивание.
        lightFlinch = light && (!IsFlinching || lightFlinch);
        Vector3 away = attackerPosition.HasValue ? transform.position - attackerPosition.Value : -transform.forward;
        away.y = 0f;
        if (away.sqrMagnitude < 0.0001f)
            away = -transform.forward;
        flinchAxis = Vector3.Cross(Vector3.up, away.normalized);
        flinchStart = Time.time;
    }

    private void LateUpdate()
    {
        if (IsFlinching && spine != null)
        {
            float f = (Time.time - flinchStart) / flinchTime;
            float jerk = f < 0.25f ? f / 0.25f : 1f - Mathf.SmoothStep(0f, 1f, (f - 0.25f) / 0.75f);
            spine.rotation = Quaternion.AngleAxis(flinchAngle * jerk, flinchAxis) * spine.rotation;
        }

        if (start < 0f || hips == null)
            return;

        float t = Time.time - start;
        if (t >= Total || health.IsDead)
        {
            start = -1f;
            return;
        }

        float k;
        if (t < fallTime)
        {
            // Падение ускоряется к земле.
            float f = t / fallTime;
            k = f * f;
        }
        else if (t < fallTime + lieTime)
        {
            k = 1f;
        }
        else
        {
            k = 1f - Mathf.SmoothStep(0f, 1f, (t - fallTime - lieTime) / riseTime);
        }

        Quaternion r = Quaternion.AngleAxis(fallAngle * k, fallAxis);
        Vector3 pivot = transform.position;
        hips.SetPositionAndRotation(pivot + r * (hips.position - pivot), r * hips.rotation);
    }
}
