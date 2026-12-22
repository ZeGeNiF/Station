using UnityEngine;
using UnityEngine.InputSystem;

// Уклонение на Space: быстрый рывок туда, куда нажато направление
// (или назад от того, куда смотрит робот). Всё время рывка робот неуязвим.
// Рывок прерывает удар и блок; сквозь стены и врагов не проходит,
// потому что двигает его Movement со своей проверкой столкновений.
[RequireComponent(typeof(PlayerHealth))]
public class PlayerDodge : MonoBehaviour
{
    [Header("Рывок")]
    [SerializeField] private float distance = 2.6f;
    [SerializeField] private float duration = 0.28f;
    [Tooltip("Перезарядка после окончания рывка, сек.")]
    [SerializeField] private float cooldown = 0.5f;

    [Header("Без ног")]
    [Tooltip("Доля дальности рывка на одной ноге. Без ног уклониться нельзя.")]
    [Range(0f, 1f)][SerializeField] private float oneLegDistanceFactor = 0.6f;

    [Header("Наклон (пока нет анимации)")]
    [SerializeField] private float leanAngle = 14f;

    private PlayerHealth health;
    private PlayerBlock block;
    private PlayerGrab grab;
    private PlayerKnockdown knockdown;
    private PlayerLegGrab legGrab;
    private RobotCombat combat;
    private Animator animator;
    private InputAction moveAction;
    private Transform cameraTransform;
    private Transform spine;
    private Transform chest;

    private float start = -10f;
    private float end = -10f;
    private float readyTime;
    private Vector3 direction;
    private float speed;

    public bool IsDodging => Time.time < end;

    // Неуязвимость на всё время рывка.
    public bool IsInvulnerable => IsDodging;

    public bool IsReady => !IsDodging && Time.time >= readyTime;

    // Скорость рывка: в начале быстрее, к концу замедляется.
    public Vector3 Velocity
    {
        get
        {
            if (!IsDodging)
                return Vector3.zero;

            float t = (Time.time - start) / duration;
            return direction * speed * 1.5f * (1f - t * t);
        }
    }

    private void Awake()
    {
        health = GetComponent<PlayerHealth>();
        block = GetComponent<PlayerBlock>();
        grab = GetComponent<PlayerGrab>();
        knockdown = GetComponent<PlayerKnockdown>();
        legGrab = GetComponent<PlayerLegGrab>();
        combat = GetComponent<RobotCombat>();
        animator = GetComponent<Animator>();

        if (animator != null && animator.isHuman)
        {
            spine = animator.GetBoneTransform(HumanBodyBones.Spine);
            chest = animator.GetBoneTransform(HumanBodyBones.Chest);
        }
    }

    private void Start()
    {
        PlayerInput playerInput = GetComponent<PlayerInput>();
        if (playerInput != null)
            moveAction = GameControls.Move;

        if (Camera.main != null)
            cameraTransform = Camera.main.transform;
    }

    private void Update()
    {
        if (Time.timeScale == 0f)
            return;

        if (GameControls.Pressed(GameAction.Dodge))
            TryDodge();
    }

    private void TryDodge()
    {
        if (!IsReady || health.IsDead || health.LegCount == 0)
            return;

        // Пока робота отталкивает или он в мини-стане, уклониться нельзя.
        if (block != null && block.IsStunned)
            return;

        // Схваченный робот не может уклониться.
        if (grab != null && grab.IsGrabbed)
            return;

        // Лёжа тоже.
        if (knockdown != null && knockdown.IsHelpless)
            return;

        // С Клещом на ноге тоже.
        if (legGrab != null && legGrab.AnyHeld)
            return;

        direction = InputDirection();
        if (direction.sqrMagnitude < 0.01f)
            direction = -transform.forward;

        direction.y = 0f;
        direction.Normalize();

        float length = distance * (health.LegCount == 1 ? oneLegDistanceFactor : 1f);
        speed = length / duration;

        start = Time.time;
        end = Time.time + duration;
        readyTime = end + cooldown;

        // Уклонение прерывает удар: комбо начнётся заново.
        if (combat != null)
            combat.CancelStrike();
    }

    private Vector3 InputDirection()
    {
        if (moveAction == null || cameraTransform == null)
            return Vector3.zero;

        Vector3 input = GameControls.Move.ReadValue<Vector3>();
        Vector3 forward = cameraTransform.forward;
        Vector3 right = cameraTransform.right;
        forward.y = 0f;
        right.y = 0f;

        return forward.normalized * input.z + right.normalized * input.x;
    }

    // Корпус наклоняется в сторону рывка — временная замена анимации.
    private void LateUpdate()
    {
        if (!IsDodging)
            return;

        float t = (Time.time - start) / duration;
        float k = Mathf.Sin(t * Mathf.PI);

        Vector3 axis = Vector3.Cross(Vector3.up, direction);
        Quaternion lean = Quaternion.AngleAxis(leanAngle * 0.5f * k, axis);

        if (spine != null)
            spine.rotation = lean * spine.rotation;
        if (chest != null)
            chest.rotation = lean * chest.rotation;
    }
}
