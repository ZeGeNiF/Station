using UnityEngine;

// Бой в комнате. Висит на том же объекте, что и EnemyRoom,
// враги лежат внутри этого объекта.
// Событие 1: игрок вошёл — двери запираются.
// Событие 2: все враги (или босс) побеждены — двери открываются.
[RequireComponent(typeof(EnemyRoom))]
public class RoomEncounter : MonoBehaviour
{
    [Header("Двери")]
    [SerializeField] private Door[] doorsToSeal;
    [SerializeField] private Door doorToUnlock;
    [Tooltip("Насколько глубоко нужно зайти, чтобы двери заперлись.")]
    [SerializeField] private float enterDepth = 2f;

    [Header("Босс")]
    [Tooltip("Если назначен, бой заканчивается его смертью.")]
    [SerializeField] private ZombieHealth boss;

    [Header("Сообщения")]
    [SerializeField] private string startMessage;
    [SerializeField] private string clearMessage;

    private EnemyRoom room;
    private BoxCollider box;
    private ZombieHealth[] enemies;
    private bool started;
    private bool hasBoss;

    public bool IsCleared { get; private set; }
    public bool IsStarted => started;

    private void Awake()
    {
        room = GetComponent<EnemyRoom>();
        box = GetComponent<BoxCollider>();
        enemies = GetComponentsInChildren<ZombieHealth>();
        hasBoss = boss != null;
    }

    private void Update()
    {
        if (IsCleared)
            return;

        if (!started && room.PlayerInside && IsDeepInside(room.Player.position))
            StartFight();

        if (IsFightWon())
            FinishFight();
    }

    private void StartFight()
    {
        started = true;

        foreach (Door door in doorsToSeal)
            door.Seal(true);

        if (doorsToSeal.Length > 0)
            GameSounds.Play(SoundType.Alarm);

        LevelMessages.Show(startMessage);
    }

    private void FinishFight()
    {
        IsCleared = true;

        foreach (Door door in doorsToSeal)
            door.Seal(false);

        if (doorToUnlock != null)
            doorToUnlock.Unlock();

        LevelMessages.Show(clearMessage);
    }

    private bool IsFightWon()
    {
        if (hasBoss)
        {
            if (boss != null && !boss.IsDead)
                return false;

            // После босса добить и тех, кто пришёл ему на подмогу.
            foreach (ZombieHealth enemy in GetComponentsInChildren<ZombieHealth>())
            {
                if (!enemy.IsDead)
                    return false;
            }
            return true;
        }

        foreach (ZombieHealth enemy in enemies)
        {
            if (enemy != null && !enemy.IsDead)
                return false;
        }

        return true;
    }

    private bool IsDeepInside(Vector3 position)
    {
        Vector3 local = transform.InverseTransformPoint(position) - box.center;
        Vector3 half = box.size * 0.5f;

        return Mathf.Abs(local.x) < half.x - enterDepth &&
               Mathf.Abs(local.z) < half.z - enterDepth;
    }
}
