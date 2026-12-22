using UnityEngine;

// Решает, какая музыка нужна сейчас.
// Враг заметил игрока — бой, идёт бой с боссом — музыка босса до его конца,
// иначе спокойный слой сцены.
public class SceneMusic : MonoBehaviour
{
    [SerializeField] private MusicState calmState = MusicState.Explore;
    [SerializeField] private RoomEnemy boss;
    [Tooltip("Сколько секунд после боя ждать, прежде чем музыка успокоится.")]
    [SerializeField] private float calmDelay = 2f;

    private RoomEnemy[] enemies;
    private RoomEncounter bossRoom;
    private float calmTime;

    private void Start()
    {
        enemies = FindObjectsByType<RoomEnemy>(FindObjectsSortMode.None);
        if (boss != null)
            bossRoom = boss.GetComponentInParent<RoomEncounter>();
    }

    private void Update()
    {
        if (MusicPlayer.Instance == null)
            return;

        MusicState wanted = ChooseState();

        if (wanted != calmState)
            calmTime = Time.unscaledTime + calmDelay;
        else if (Time.unscaledTime < calmTime)
            return;

        MusicPlayer.Instance.SetState(wanted);
    }

    private MusicState ChooseState()
    {
        if (boss != null && boss.IsChasing)
            return MusicState.Boss;

        // Босс пал, но его подмога ещё жива — музыка босса до конца боя.
        if (bossRoom != null && bossRoom.IsStarted && !bossRoom.IsCleared)
            return MusicState.Boss;

        foreach (RoomEnemy enemy in enemies)
        {
            if (enemy != null && enemy.IsChasing)
                return MusicState.Fight;
        }

        return calmState;
    }
}
