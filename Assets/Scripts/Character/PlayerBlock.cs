using UnityEngine;
using UnityEngine.InputSystem;

// Блок на удерживаемый Shift. Руки поднимаются и закрывают
// корпус и голову: удар по ним уходит в руку и ослабевает.
// С одной рукой защита хуже, без рук блока нет.
[RequireComponent(typeof(PlayerHealth))]
public class PlayerBlock : MonoBehaviour
{
    [Header("Урон в блоке")]
    [Tooltip("Доля урона, которую получает рука, принявшая удар.")]
    [Range(0f, 1f)][SerializeField] private float armDamageFactor = 0.3f;
    [Tooltip("Доля урона, которая всё же проходит в корпус или голову, если рука одна.")]
    [Range(0f, 1f)][SerializeField] private float oneArmBodyFactor = 0.4f;

    [Header("Движение в блоке")]
    [Range(0f, 1f)][SerializeField] private float moveSpeedFactor = 0.4f;

    [Header("Удар в блок")]
    [Tooltip("Сколько после удара в блок нельзя двигаться и бить, сек.")]
    [SerializeField] private float blockStun = 0.15f;
    [Tooltip("Насколько корпус и голова отклоняются назад от удара, градусы.")]
    [SerializeField] private float flinchAngle = 9f;
    [SerializeField] private float flinchDuration = 0.18f;

    [Header("Отталкивание сильным ударом")]
    [Tooltip("За сколько секунд робот проезжает назад всё расстояние отталкивания.")]
    [SerializeField] private float pushDuration = 0.35f;

    [Header("Анимация")]
    [SerializeField] private string blockLayer = "Block";
    [SerializeField] private float raiseSpeed = 14f;

    private PlayerHealth health;
    private PlayerDodge dodge;
    private PlayerGrab grab;
    private PlayerKnockdown knockdown;
    private Animator animator;
    private Transform spine;
    private Transform chest;
    private Transform head;
    private int layerIndex = -1;
    private bool blocking;

    private float stunEnd;
    private float flinchStart = -1f;
    private float pushStart;
    private float pushEnd;
    private Vector3 pushVelocity;

    public bool IsBlocking => blocking;
    public float MoveSpeedFactor => moveSpeedFactor;

    // Короткий стан после удара в блок или отталкивания:
    // нельзя двигаться, бить и опускать блок.
    public bool IsStunned => Time.time < stunEnd;

    // Скорость, с которой робота сейчас отталкивает назад
    // (к концу отталкивания она затухает).
    public Vector3 PushVelocity
    {
        get
        {
            if (Time.time >= pushEnd)
                return Vector3.zero;

            float t = (Time.time - pushStart) / (pushEnd - pushStart);
            // Сначала резко, потом скользит и останавливается.
            return pushVelocity * 2f * (1f - t);
        }
    }

    private void Awake()
    {
        health = GetComponent<PlayerHealth>();
        dodge = GetComponent<PlayerDodge>();
        grab = GetComponent<PlayerGrab>();
        knockdown = GetComponent<PlayerKnockdown>();
        animator = GetComponent<Animator>();

        if (animator != null)
        {
            layerIndex = animator.GetLayerIndex(blockLayer);

            if (animator.isHuman)
            {
                spine = animator.GetBoneTransform(HumanBodyBones.Spine);
                chest = animator.GetBoneTransform(HumanBodyBones.Chest);
                head = animator.GetBoneTransform(HumanBodyBones.Head);
            }
        }
    }

    // Вызывается, когда удар пришёлся в блок.
    // knockback — на сколько метров сильный удар отталкивает назад (0 — не отталкивает).
    public void OnBlockedHit(Vector3? attackerPosition, float knockback)
    {
        flinchStart = Time.time;
        stunEnd = Mathf.Max(stunEnd, Time.time + blockStun);

        if (knockback <= 0f || !attackerPosition.HasValue)
            return;

        Push(attackerPosition.Value, knockback);
    }

    // Толкает робота от врага на distance метров (и в блоке, и без него).
    // Пока его везёт назад и чуть после, двигаться и уклоняться нельзя.
    public void Push(Vector3 attackerPosition, float distance)
    {
        if (distance <= 0f)
            return;

        flinchStart = Time.time;

        Vector3 away = transform.position - attackerPosition;
        away.y = 0f;
        if (away.sqrMagnitude < 0.0001f)
            away = -transform.forward;

        // Средняя скорость = расстояние / время; затухание учтено в PushVelocity.
        pushVelocity = away.normalized * (distance / pushDuration);
        pushStart = Time.time;
        pushEnd = Time.time + pushDuration;
        stunEnd = Mathf.Max(stunEnd, pushEnd + blockStun);
    }

    // Вздрагивание: корпус и голова на миг уходят назад и возвращаются.
    // Делается поверх анимации, отдельный клип для этого не нужен.
    private void LateUpdate()
    {
        if (flinchStart < 0f)
            return;

        float t = (Time.time - flinchStart) / flinchDuration;
        if (t >= 1f)
        {
            flinchStart = -1f;
            return;
        }

        // Быстро назад, плавно обратно.
        float k = t < 0.25f ? t / 0.25f : 1f - (t - 0.25f) / 0.75f;
        k = Mathf.SmoothStep(0f, 1f, k);

        Vector3 axis = transform.right;
        Lean(spine, axis, -flinchAngle * 0.4f * k);
        Lean(chest, axis, -flinchAngle * 0.4f * k);
        Lean(head, axis, -flinchAngle * 0.6f * k);
    }

    private static void Lean(Transform bone, Vector3 axis, float angle)
    {
        if (bone != null)
            bone.rotation = Quaternion.AngleAxis(angle, axis) * bone.rotation;
    }

    private int ArmCount =>
        (health.HasPart(BodyPart.LeftArm) ? 1 : 0) +
        (health.HasPart(BodyPart.RightArm) ? 1 : 0);

    private void Update()
    {
        bool held = GameControls.Held(GameAction.Block) && Time.timeScale > 0f;

        // Во время стана блок нельзя опустить.
        blocking = (held || (blocking && IsStunned)) && !health.IsDead && ArmCount > 0 &&
            (dodge == null || !dodge.IsDodging) && (grab == null || !grab.IsGrabbed) &&
            (knockdown == null || !knockdown.IsHelpless);

        if (layerIndex >= 0)
        {
            float weight = animator.GetLayerWeight(layerIndex);
            float target = blocking ? 1f : 0f;
            weight = Mathf.MoveTowards(weight, target, raiseSpeed * Time.deltaTime);
            animator.SetLayerWeight(layerIndex, weight);
        }
    }

    // Меняет попадание с учётом блока. Возвращает урон, который
    // остаётся у исходной части; armDamage уходит в закрывшую руку.
    public float Absorb(BodyPart part, float damage, out BodyPart arm, out float armDamage)
    {
        arm = part;
        armDamage = 0f;

        if (!blocking)
            return damage;

        switch (part)
        {
            case BodyPart.LeftArm:
            case BodyPart.RightArm:
                return damage * armDamageFactor;

            case BodyPart.Head:
            case BodyPart.Torso:
                int arms = ArmCount;
                if (arms == 0)
                    return damage;

                arm = health.HasPart(BodyPart.RightArm) ? BodyPart.RightArm : BodyPart.LeftArm;
                if (arms == 2 && Random.value < 0.5f)
                    arm = BodyPart.LeftArm;

                armDamage = damage * armDamageFactor;
                return arms == 2 ? 0f : damage * oneArmBodyFactor;

            default:
                // Ноги блок не закрывает.
                return damage;
        }
    }

    // При ударе в блок робот сразу разворачивается к врагу.
    public void FaceAttacker(Vector3 attackerPosition)
    {
        if (!blocking)
            return;

        Vector3 direction = attackerPosition - transform.position;
        direction.y = 0f;

        if (direction.sqrMagnitude > 0.0001f)
            transform.rotation = Quaternion.LookRotation(direction);
    }
}
