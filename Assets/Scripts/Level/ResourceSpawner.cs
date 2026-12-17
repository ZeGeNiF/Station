using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Pool;
using TMPro;

// Процедурная расстановка ресурсов.
// Seed решает, КАКИЕ точки сработают и какой бросок выпадет на каждой.
// Большая часть предметов лежит на уровне с самого начала.
// Остальные точки ситуативные: предмет на них выбирается по состоянию
// игрока в момент, когда комната впервые открывается, то есть ещё в темноте.
public class ResourceSpawner : MonoBehaviour
{
    private class SpawnPoint
    {
        public Transform transform;
        public RoomArea room;
        public float medkitRoll;
        public float detailRoll;
        public float angle;
    }

    [Header("Генератор")]
    [Tooltip("0 — новый случайный seed при каждом запуске.")]
    [SerializeField] private int seed = 0;
    [SerializeField] private int pointsToUse = 14;
    [Tooltip("Сколько точек из них ждут игрока и зависят от его состояния.")]
    [SerializeField] private int situationalPoints = 4;
    [SerializeField] private float minDistance = 5f;

    [Header("Точки")]
    [Tooltip("Дочерние объекты этого объекта — возможные места ресурсов.")]
    [SerializeField] private Transform pointsRoot;

    [Header("Шанс ремонтного набора")]
    [Range(0f, 1f)][SerializeField] private float chanceWhenHealthy = 0.1f;
    [Range(0f, 1f)][SerializeField] private float chanceWhenDamaged = 0.9f;
    [Tooltip("Во сколько раз реже набор выпадает из врага.")]
    [SerializeField] private float lootChanceMultiplier = 0.5f;

    [Header("Префабы")]
    [SerializeField] private GameObject medkitPrefab;
    [SerializeField] private GameObject scrapPrefab;
    [SerializeField] private GameObject chipPrefab;

    [Header("Интерфейс")]
    [SerializeField] private TMP_Text seedText;

    private readonly List<SpawnPoint> points = new List<SpawnPoint>();
    private readonly List<SpawnPoint> waitingPoints = new List<SpawnPoint>();
    private RoomArea[] rooms;
    private Transform player;
    private PlayerHealth playerHealth;
    private MedkitInventory medkits;
    private System.Random lootRandom;

    // Подобранные предметы не удаляются, а ждут здесь следующего появления.
    private readonly Dictionary<GameObject, ObjectPool<ResourcePickup>> pools =
        new Dictionary<GameObject, ObjectPool<ResourcePickup>>();

    public int UsedSeed { get; private set; }

    private void Start()
    {
        rooms = FindObjectsByType<RoomArea>(FindObjectsSortMode.None);

        GameObject playerObject = GameObject.FindGameObjectWithTag("Player");

        if (playerObject != null)
        {
            player = playerObject.transform;
            playerHealth = playerObject.GetComponent<PlayerHealth>();
            medkits = playerObject.GetComponent<MedkitInventory>();
        }

        UsedSeed = seed != 0 ? seed : Random.Range(1, 1000000);
        lootRandom = new System.Random(UsedSeed + 1);

        ChoosePoints(UsedSeed);
        PlaceResources();

        if (seedText != null)
            seedText.text = "Seed: " + UsedSeed;
    }

    private void Update()
    {
        for (int i = waitingPoints.Count - 1; i >= 0; i--)
        {
            SpawnPoint point = waitingPoints[i];

            if (point.room == null || !point.room.IsVisible)
                continue;

            waitingPoints.RemoveAt(i);
            SpawnAtPoint(point, MedkitChance());
        }
    }

    private void ChoosePoints(int usedSeed)
    {
        System.Random random = new System.Random(usedSeed);
        List<Transform> candidates = new List<Transform>();

        foreach (Transform point in pointsRoot)
            candidates.Add(point);

        points.Clear();

        // Берём точки в случайном порядке и пропускаем те,
        // что стоят слишком близко к уже выбранным.
        while (candidates.Count > 0 && points.Count < pointsToUse)
        {
            int index = random.Next(candidates.Count);
            Transform candidate = candidates[index];
            candidates.RemoveAt(index);

            if (IsTooClose(candidate.position))
                continue;

            points.Add(new SpawnPoint
            {
                transform = candidate,
                room = FindRoom(candidate.position),
                medkitRoll = (float)random.NextDouble(),
                detailRoll = (float)random.NextDouble(),
                angle = (float)random.NextDouble() * 360f
            });
        }
    }

    private void PlaceResources()
    {
        int readyPoints = points.Count - situationalPoints;
        string log = "Seed: " + UsedSeed + ". Точки ресурсов:";

        for (int i = 0; i < points.Count; i++)
        {
            log += " " + points[i].transform.name;

            if (i < readyPoints)
            {
                SpawnAtPoint(points[i], chanceWhenHealthy);
            }
            else
            {
                waitingPoints.Add(points[i]);
                log += "(ждёт игрока)";
            }
        }

        Debug.Log(log);
    }

    private bool IsTooClose(Vector3 position)
    {
        foreach (SpawnPoint point in points)
        {
            if (Vector3.Distance(position, point.transform.position) < minDistance)
                return true;
        }

        return false;
    }

    private RoomArea FindRoom(Vector3 position)
    {
        foreach (RoomArea room in rooms)
        {
            if (room.Contains(position))
                return room;
        }

        return null;
    }

    private void SpawnAtPoint(SpawnPoint point, float medkitChance)
    {
        Spawn(ChoosePrefab(point, medkitChance), point.transform.position,
            point.angle, point.room, false);
    }

    private GameObject ChoosePrefab(SpawnPoint point, float medkitChance)
    {
        if (point.medkitRoll < medkitChance)
            return medkitPrefab;

        return point.detailRoll < 0.6f ? scrapPrefab : chipPrefab;
    }

    // Чем сильнее повреждён робот, тем выше шанс ремонтного набора.
    private float MedkitChance()
    {
        if (medkits != null && medkits.IsFull)
            return 0f;

        // Половина потерянной прочности уже даёт максимальный шанс.
        float damage = playerHealth != null
            ? 1f - playerHealth.HealthPercent : 0f;

        return Mathf.Lerp(chanceWhenHealthy, chanceWhenDamaged, damage * 2f);
    }

    // Награда за убитого врага.
    public void DropLoot(Vector3 position, RoomArea room, int scrap, int chips)
    {
        for (int i = 0; i < scrap; i++)
            DropOne(scrapPrefab, position, room);

        for (int i = 0; i < chips; i++)
            DropOne(chipPrefab, position, room);

        if (lootRandom.NextDouble() < MedkitChance() * lootChanceMultiplier)
            DropOne(medkitPrefab, position, room);
    }

    private void DropOne(GameObject prefab, Vector3 position, RoomArea room)
    {
        float angle = (float)lootRandom.NextDouble() * 360f;
        Vector3 offset = Quaternion.Euler(0f, angle, 0f) * Vector3.forward * 0.7f;

        ResourcePickup item = Spawn(prefab, position + offset, angle, room, true);
        item.FlyTo(player);
    }

    private ResourcePickup Spawn(GameObject prefab, Vector3 position,
        float angle, RoomArea room, bool showAtOnce)
    {
        ObjectPool<ResourcePickup> pool = GetPool(prefab);
        ResourcePickup item = pool.Get();
        FadeObject fade = item.GetComponent<FadeObject>();

        item.transform.SetPositionAndRotation(
            position, Quaternion.Euler(0f, angle, 0f));
        item.gameObject.SetActive(true);

        item.Prepare(picked =>
        {
            if (room != null)
                room.Remove(fade);

            pool.Release(picked);
        });

        if (room != null)
            room.Add(fade, showAtOnce);

        return item;
    }

    private ObjectPool<ResourcePickup> GetPool(GameObject prefab)
    {
        if (pools.TryGetValue(prefab, out ObjectPool<ResourcePickup> pool))
            return pool;

        pool = new ObjectPool<ResourcePickup>(
            () => Instantiate(prefab, transform).GetComponent<ResourcePickup>(),
            actionOnRelease: item => item.gameObject.SetActive(false));

        pools[prefab] = pool;
        return pool;
    }

    private void OnDrawGizmos()
    {
        if (pointsRoot == null)
            return;

        Gizmos.color = Color.cyan;

        foreach (Transform point in pointsRoot)
            Gizmos.DrawWireSphere(point.position, 0.4f);
    }
}
