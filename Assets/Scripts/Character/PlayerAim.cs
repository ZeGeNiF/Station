
using UnityEngine;
using UnityEngine.InputSystem;
using System.Collections.Generic;

public class PlayerAim : MonoBehaviour
{
    [Header("Настройки прицеливания")]
    [SerializeField] private float aimRange = 8f;
    [SerializeField] private float rotationSpeed = 8f;
    [Tooltip("Через сколько секунд после выхода из комнаты врага прицел снимается.")]
    [SerializeField] private float leaveDelay = 0.5f;

    private ZombieHealth currentTarget;
    private bool isAiming;
    private bool aimButtonHeld;
    private float lostTime;

    private readonly List<ZombieHealth> targets = new();

    public bool IsAiming => isAiming;
    public ZombieHealth CurrentTarget => currentTarget;

    private void Update()
    {
        // Прицел (по умолчанию СКМ). По умолчанию — переключение нажатием,
        // в настройках можно выбрать удержание.
        bool pressed = GameControls.Pressed(GameAction.Aim);
        bool released = GameControls.Released(GameAction.Aim);
        bool toggleMode = ControlSettings.AimToggle;

        if (pressed)
        {
            if (toggleMode && aimButtonHeld)
            {
                aimButtonHeld = false;
                StopAiming();
                return;
            }

            RefreshTargets();
            SetTarget(FindNearestEnemy());

            // В режиме переключения без врагов рядом прицел не включается.
            aimButtonHeld = !toggleMode || currentTarget != null;
        }

        if (released && !toggleMode)
        {
            aimButtonHeld = false;
            StopAiming();
            return;
        }

        if (!aimButtonHeld)
            return;

        RefreshTargets();

        // Живая цель держится, как бы далеко робот ни отошёл: сменить или снять её
        // может только игрок. Сама она теряется, лишь когда робот ушёл из её комнаты.
        bool lost = currentTarget != null && !currentTarget.IsDead && !SameRoom(currentTarget);
        lostTime = lost ? lostTime + Time.deltaTime : 0f;

        // Цель убита — прицел переходит на ближайшего из оставшихся в бою.
        if (currentTarget == null || currentTarget.IsDead || lostTime >= leaveDelay)
        {
            lostTime = 0f;
            SetTarget(lost ? null : FindNearestEnemy());

            // Бой кончился или робот ушёл — включённый прицел гаснет сам.
            if (toggleMode && currentTarget == null)
            {
                aimButtonHeld = false;
                StopAiming();
                return;
            }
        }

        HandleScrollInput();

        if (isAiming && currentTarget != null)
            RotateTowardsTarget();
    }


    private void HandleScrollInput()
    {
        // По умолчанию колёсико вперёд — следующая цель, назад — предыдущая.
        if (GameControls.Pressed(GameAction.NextTarget))
            SwitchTarget(true);
        else if (GameControls.Pressed(GameAction.PrevTarget))
            SwitchTarget(false);
    }


    private void RefreshTargets()
    {
        ZombieHealth[] enemies =
            FindObjectsByType<ZombieHealth>(
                FindObjectsSortMode.None
            );

        targets.Clear();

        foreach (ZombieHealth enemy in enemies)
        {
            if (enemy == null || enemy.IsDead)
                continue;

            // Нынешняя цель всегда в списке, иначе колёсико её бы потеряло.
            if (enemy == currentTarget)
            {
                targets.Add(enemy);
                continue;
            }

            // Врагов за стеной и в тёмной камере прицел не видит.
            if (enemy.Covered || !SameRoom(enemy))
                continue;

            float distance = Vector3.Distance(
                transform.position,
                enemy.transform.position
            );

            // Кто уже дерётся с роботом, доступен на любом расстоянии.
            if (distance <= aimRange || enemy.TryGetComponent(out RoomEnemy fighter) && fighter.IsChasing)
                targets.Add(enemy);
        }

        targets.Sort((a, b) =>
        {
            float distanceA = Vector3.Distance(
                transform.position, a.transform.position
            );

            float distanceB = Vector3.Distance(
                transform.position, b.transform.position
            );

            return distanceA.CompareTo(distanceB);
        });
    }

    private bool SameRoom(ZombieHealth enemy) =>
        !enemy.TryGetComponent(out RoomEnemy roomEnemy) || roomEnemy.SameRoom(transform.position);

    private ZombieHealth FindNearestEnemy()
    {
        return targets.Count > 0 ? targets[0] : null;
    }

    private void SwitchTarget(bool next)
    {
        if (targets.Count == 0)
        {
            SetTarget(null);
            return;
        }

        if (targets.Count == 1)
        {
            SetTarget(targets[0]);
            return;
        }

        int index = targets.IndexOf(currentTarget);

        if (index < 0)
        {
            SetTarget(FindNearestEnemy());
            return;
        }

        index = next
            ? (index + 1) % targets.Count
            : (index - 1 + targets.Count) % targets.Count;

        SetTarget(targets[index]);
    }

    private void SetTarget(ZombieHealth newTarget)
    {
        if (currentTarget == newTarget)
        {
            isAiming = currentTarget != null;
            return;
        }

        if (currentTarget != null)
        {
            TargetMarker oldMarker =
                currentTarget.GetComponentInParent<TargetMarker>();

            if (oldMarker != null)
                oldMarker.SetSelected(false);
        }

        currentTarget = newTarget;
        isAiming = currentTarget != null;

        if (currentTarget != null)
        {
            TargetMarker newMarker =
                currentTarget.GetComponentInParent<TargetMarker>();

            if (newMarker != null)
                newMarker.SetSelected(true);
        }
    }

    private void RotateTowardsTarget()
    {
        // Клещ на ноге поворачивается вместе с роботом: поворот к нему крутил бы робота без конца.
        if (OnRobot(currentTarget))
            return;

        Vector3 direction =
            currentTarget.transform.position - transform.position;

        direction.y = 0f;

        if (direction.sqrMagnitude < 0.001f)
            return;

        Quaternion targetRotation =
            Quaternion.LookRotation(direction);

        transform.rotation = Quaternion.Slerp(
            transform.rotation,
            targetRotation,
            rotationSpeed * Time.deltaTime
        );
    }

    // Враг висит на самом роботе (Клещ на ноге).
    public static bool OnRobot(ZombieHealth enemy)
    {
        return enemy != null && enemy.TryGetComponent(out TickAttacks tick) && tick.IsLatched;
    }

    private void StopAiming()
    {
        SetTarget(null);
        targets.Clear();
    }

    private void OnDisable()
    {
        if (currentTarget != null)
        {
            TargetMarker marker =
                currentTarget.GetComponentInParent<TargetMarker>();

            if (marker != null)
                marker.SetSelected(false);
        }

        currentTarget = null;
        isAiming = false;
        aimButtonHeld = false;
        targets.Clear();
    }
}
