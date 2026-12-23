using System.Collections.Generic;
using UnityEngine;

// Показывает только ту комнату, где стоит игрок.
// В открытом дверном проёме видны обе соседние комнаты.
public class RoomVisibility : MonoBehaviour
{
    [SerializeField] private Transform player;

    [Tooltip("Длительность исчезновения в секундах, общая для всех объектов.")]
    [SerializeField] private float fadeTime = 0.45f;

    public static float FadeTime { get; private set; } = 0.45f;

    private readonly HashSet<RoomArea> shownRooms = new HashSet<RoomArea>();
    private RoomArea[] rooms;
    private RoomWall[] walls;
    private Door[] doors;
    private CellZone[] cells;

    private void Awake()
    {
        FadeTime = Mathf.Max(fadeTime, 0.01f);

        rooms = FindObjectsByType<RoomArea>(FindObjectsSortMode.None);
        walls = FindObjectsByType<RoomWall>(FindObjectsSortMode.None);
        doors = FindObjectsByType<Door>(FindObjectsSortMode.None);
        cells = FindObjectsByType<CellZone>(FindObjectsSortMode.None);
    }

    private void Start()
    {
        Refresh(true);
    }

    private void Update()
    {
        Refresh(false);
    }

    private void Refresh(bool instantly)
    {
        shownRooms.Clear();

        foreach (RoomArea room in rooms)
        {
            if (room.Contains(player.position))
                shownRooms.Add(room);
        }

        foreach (Door door in doors)
        {
            if (!door.IsInDoorway(player.position))
                continue;

            foreach (RoomArea room in door.Rooms)
                shownRooms.Add(room);
        }

        // Игрок между комнатами (или в пристройке): комнаты оставляем как были.
        if (shownRooms.Count > 0)
        {
            foreach (RoomArea room in rooms)
                room.SetVisible(shownRooms.Contains(room), instantly);
        }

        foreach (RoomWall wall in walls)
            wall.Refresh(instantly, player.position);

        // Враги внутри камеры видны, только если игрок тоже в ней.
        foreach (ZombieHealth enemy in ZombieHealth.All)
        {
            bool covered = false;
            foreach (CellZone cell in cells)
                covered |= cell.Hides(enemy.transform.position) && !cell.Contains(player.position);
            enemy.SetCovered(covered);
        }
    }
}
