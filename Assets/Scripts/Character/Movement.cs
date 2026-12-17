using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Rigidbody), typeof(CapsuleCollider))]
public class Movement : MonoBehaviour
{

    PlayerInput playerInput;
    InputAction moveAction;
    Animator animator;
    PlayerAim playerAim;
    Rigidbody body;
    CapsuleCollider capsule;

    [SerializeField] float speed = 5f;
    [SerializeField] float rotationSpeed = 15f;
    [SerializeField] Transform cameraTransform;

    [Header("Поверхности")]
    [Tooltip("Подниматься можно только по склону не круче этого угла.")]
    [SerializeField] float maxSlopeAngle = 45f;
    [Tooltip("Перепад высоты, с которого можно сойти без зоны DropZone.")]
    [SerializeField] float maxStepDown = 0.4f;

    const float Skin = 0.03f;
    const float GroundCheckDistance = 0.12f;

    Vector3 rootMotion;

    void Awake()
    {
        body = GetComponent<Rigidbody>();
        capsule = GetComponent<CapsuleCollider>();

        // Столкновения не должны ронять и разворачивать персонажа.
        body.constraints = RigidbodyConstraints.FreezeRotation;

        // Без трения персонаж скользит вдоль стен, а не липнет к ним.
        capsule.sharedMaterial = new PhysicsMaterial("PlayerNoFriction")
        {
            dynamicFriction = 0f,
            staticFriction = 0f,
            frictionCombine = PhysicsMaterialCombine.Minimum
        };
    }

    void Start()
    {
        playerInput = GetComponent<PlayerInput>();
        animator = GetComponent<Animator>();

        moveAction = playerInput.actions.FindAction("Move");

        if (cameraTransform == null && Camera.main != null)
        { 
            cameraTransform = Camera.main.transform;
        }

        playerAim = GetComponent<PlayerAim>();
    }

    private void FixedUpdate()
    {
        MovePlayer();
    }

    void Update()
    {
        UpdateAnimation();
    }

    // Шаги из самих анимаций (например, выпад при ударе) тоже проходят
    // через проверку столкновений, иначе они заводят персонажа в стену.
    void OnAnimatorMove()
    {
        if (animator == null)
            return;

        rootMotion += animator.deltaPosition;
        transform.rotation = animator.deltaRotation * transform.rotation;
    }

    void OnDisable()
    {
        body.useGravity = true;
    }

    void MovePlayer()
    {
        Vector3 input = moveAction.ReadValue<Vector3>();

        //направление движения относильно от камеры
        Vector3 forward = cameraTransform.forward;
        Vector3 right = cameraTransform.right;

        forward.y = 0f;
        right.y = 0f;

        forward.Normalize();
        right.Normalize();

        Vector3 direction = forward * input.z + right * input.x;
        direction = Vector3.ClampMagnitude(direction, 1f);

        //Движения персонажа
        Vector3 velocity = direction * speed + rootMotion / Time.fixedDeltaTime;
        velocity.y = 0f;
        rootMotion = Vector3.zero;

        ApplyVelocity(velocity);

        //Поворот в направления движения
        if ((playerAim == null || !playerAim.IsAiming) 
            && direction.sqrMagnitude > 0.01f)
        {
            Quaternion targetRotation = Quaternion.LookRotation(direction);

            transform.rotation = Quaternion.Slerp(
                transform.rotation,
                targetRotation,
                rotationSpeed * Time.deltaTime
            );
        }
    }

    void ApplyVelocity(Vector3 velocity)
    {
        bool grounded = FindGround(out RaycastHit ground);

        velocity = SlideAlongObstacles(velocity);

        if (grounded)
        {
            velocity = StopAtEdge(velocity);

            // Идём вдоль склона и прижимаемся к полу.
            velocity = Vector3.ProjectOnPlane(velocity, ground.normal);
            velocity.y -= Mathf.Max(ground.distance - Skin, 0f) * 10f;
        }
        else
        {
            // В воздухе работает только падение, вверх не выталкивает.
            velocity.y = Mathf.Min(body.linearVelocity.y, 0f);
        }

        body.useGravity = !grounded;
        body.linearVelocity = velocity;
    }

    // Пол под ногами, на котором можно стоять.
    bool FindGround(out RaycastHit hit)
    {
        GetCapsule(out _, out Vector3 bottom, out float radius);

        return Physics.SphereCast(
                   bottom, radius, Vector3.down, out hit,
                   GroundCheckDistance + Skin, ~0,
                   QueryTriggerInteraction.Ignore)
               && IsWalkable(hit.normal);
    }

    // Убирает движение внутрь препятствий: вместо того чтобы залезать
    // на стол или ящик, персонаж скользит вдоль него.
    Vector3 SlideAlongObstacles(Vector3 velocity)
    {
        GetCapsule(out Vector3 top, out Vector3 bottom, out float radius);

        for (int i = 0; i < 3; i++)
        {
            float distance = velocity.magnitude * Time.fixedDeltaTime;

            if (distance < 0.0001f)
                return Vector3.zero;

            if (!Physics.CapsuleCast(
                    bottom, top, radius, velocity.normalized,
                    out RaycastHit hit, distance + Skin * 2f, ~0,
                    QueryTriggerInteraction.Ignore)
                || IsWalkable(hit.normal))
            {
                return velocity;
            }

            Vector3 normal = new Vector3(hit.normal.x, 0f, hit.normal.z);

            if (normal.sqrMagnitude < 0.0001f)
                return velocity;

            velocity = Vector3.ProjectOnPlane(velocity, normal.normalized);
        }

        // Угол: двигаться некуда.
        return Vector3.zero;
    }

    // Не даёт шагнуть туда, где нет пола. Вдоль края идти можно.
    Vector3 StopAtEdge(Vector3 velocity)
    {
        if (HasFloorAhead(velocity))
            return velocity;

        Vector3 alongX = new Vector3(velocity.x, 0f, 0f);
        Vector3 alongZ = new Vector3(0f, 0f, velocity.z);

        if (alongX.sqrMagnitude > 0.01f && HasFloorAhead(alongX))
            return alongX;

        if (alongZ.sqrMagnitude > 0.01f && HasFloorAhead(alongZ))
            return alongZ;

        return Vector3.zero;
    }

    bool HasFloorAhead(Vector3 velocity)
    {
        if (velocity.sqrMagnitude < 0.0001f)
            return true;

        Vector3 point = transform.position +
            velocity * Time.fixedDeltaTime +
            velocity.normalized * capsule.radius;

        const float startHeight = 0.5f;

        if (Physics.Raycast(
                point + Vector3.up * startHeight, Vector3.down,
                startHeight + maxStepDown, ~0,
                QueryTriggerInteraction.Ignore))
        {
            return true;
        }

        foreach (Collider zone in Physics.OverlapSphere(
                     point, 0.1f, ~0, QueryTriggerInteraction.Collide))
        {
            if (zone.GetComponent<DropZone>() != null)
                return true;
        }

        return false;
    }

    bool IsWalkable(Vector3 normal)
    {
        return Vector3.Angle(normal, Vector3.up) <= maxSlopeAngle;
    }

    // Капсула персонажа, чуть уменьшенная, чтобы не задевать пол и стены,
    // рядом с которыми он уже стоит.
    void GetCapsule(out Vector3 top, out Vector3 bottom, out float radius)
    {
        radius = capsule.radius - Skin;

        Vector3 center = transform.TransformPoint(capsule.center);
        Vector3 offset = Vector3.up * (capsule.height * 0.5f - capsule.radius);

        top = center + offset;
        bottom = center - offset;
    }

    void UpdateAnimation()
    {
        Vector3 input = moveAction.ReadValue<Vector3>();
        input.y = 0f;

        float animationSpeed = input.sqrMagnitude > 0.01f ? 0.4f : 0f;

        animator.SetFloat(
            "Speed",
            animationSpeed,
            0.03f,
            Time.deltaTime
            );
    }
}
