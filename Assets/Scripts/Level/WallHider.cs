using System.Collections.Generic;
using UnityEngine;

// Делает прозрачными предметы и углы стен,
// которые закрывают игрока от камеры. Висит на камере.
// Прозрачностью стен всей комнаты занимается RoomVisibility.
public class WallHider : MonoBehaviour
{
    [SerializeField] private Transform player;
    [SerializeField] private float checkDistance = 12f;
    [Tooltip("Половина ширины игрока: проверяем и его края.")]
    [SerializeField] private float playerHalfWidth = 0.4f;

    private static readonly float[] CheckHeights = { 0.15f, 1f, 1.75f };

    // Общий массив для всех лучей: память не выделяется в каждом кадре.
    private readonly RaycastHit[] hits = new RaycastHit[32];
    private readonly HashSet<FadeObject> hidden = new HashSet<FadeObject>();
    private readonly HashSet<FadeObject> blocking = new HashSet<FadeObject>();

    private void LateUpdate()
    {
        blocking.Clear();

        // Лучи к камере от ног, пояса и головы, с левого и правого края.
        Vector3 side = transform.right * playerHalfWidth;

        foreach (float height in CheckHeights)
        {
            Vector3 point = player.position + Vector3.up * height;

            FindBlocking(point - side);
            FindBlocking(point + side);
        }

        hidden.RemoveWhere(item =>
        {
            if (item != null && blocking.Contains(item))
                return false;

            if (item != null)
                item.SetBlocking(false);

            return true;
        });

        foreach (FadeObject item in blocking)
        {
            if (hidden.Add(item))
                item.SetBlocking(true);
        }
    }

    private void FindBlocking(Vector3 from)
    {
        int count = Physics.RaycastNonAlloc(
            from, -transform.forward, hits, checkDistance, ~0,
            QueryTriggerInteraction.Ignore);

        for (int i = 0; i < count; i++)
        {
            FadeObject item =
                hits[i].collider.GetComponentInParent<FadeObject>();

            if (item != null && item.FadeWhenBlocking)
                blocking.Add(item);
        }
    }
}
