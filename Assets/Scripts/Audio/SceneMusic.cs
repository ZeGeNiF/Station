using UnityEngine;

// Решает, какая музыка нужна сейчас.
// Враг заметил игрока — бой, рядом живой босс — музыка босса,
// иначе спокойный слой сцены.
public class SceneMusic : MonoBehaviour
{
    [SerializeField] private MusicState calmState = MusicState.Explore;
    [SerializeField] private RoomEnemy boss;
    [Tooltip("Сколько секунд после боя ждать, прежде чем музыка успокоится.")]
    [SerializeField] private float calmDelay = 2f;

    private RoomEnemy[] enemies;
    private float calmTime;

    private void Start()
    {
        enemies = FindObjectsByType<RoomEnemy>(FindObjectsSortMode.None);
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

        foreach (RoomEnemy enemy in enemies)
        {
            if (enemy != null && enemy.IsChasing)
                return MusicState.Fight;
        }

        return calmState;
    }
}
