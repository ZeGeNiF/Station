using UnityEngine;

// Нагрузка для тестовой сцены «Грузовой отсек».
// Заполняет отсек предметами, светом и врагами. Расстановка всегда
// одинаковая, поэтому замеры до и после оптимизации можно сравнивать.
public class CargoLoad : MonoBehaviour
{
    [Header("Предметы")]
    [SerializeField] private GameObject[] cargoPrefabs;
    [SerializeField] private int cargoCount = 4600;
    [SerializeField] private float cargoStep = 2.1f;
    [Tooltip("Половина стороны площадки в центре, где нет предметов.")]
    [SerializeField] private float arenaHalfSize = 11f;

    [Header("Враги")]
    [SerializeField] private GameObject[] enemyPrefabs;
    [SerializeField] private int enemyCount = 260;
    [SerializeField] private Transform enemyParent;

    [Header("Свет")]
    [SerializeField] private int lightCount = 36;
    [SerializeField] private float lightRange = 13f;

    [Header("Поток ресурсов")]
    [SerializeField] private ResourceSpawner spawner;
    [SerializeField] private RoomArea room;
    [SerializeField] private float dropInterval = 0.1f;
    [SerializeField] private int scrapPerDrop = 4;
    [SerializeField] private int chipsPerDrop = 2;

    [Header("Цель, за которой бегут враги")]
    [SerializeField] private Transform target;
    [SerializeField] private float targetRadius = 7.5f;
    [SerializeField] private float targetSpeed = 3.2f;

    private System.Random random;
    private float nextDropTime;
    private float targetAngle;

    private void Start()
    {
        random = new System.Random(242);

        PlaceCargo();
        PlaceEnemies();
        PlaceLights();
    }

    private void Update()
    {
        // Цель ходит по кругу, поэтому врагам всё время нужен новый путь.
        targetAngle += targetSpeed / targetRadius * Time.deltaTime;
        target.position = new Vector3(
            Mathf.Cos(targetAngle), 0f, Mathf.Sin(targetAngle)) * targetRadius;

        if (Time.time < nextDropTime)
            return;

        nextDropTime = Time.time + dropInterval;
        spawner.DropLoot(RandomPoint(), room, scrapPerDrop, chipsPerDrop);
    }

    // Предметы стоят рядами вокруг центральной площадки, от центра к краям.
    private void PlaceCargo()
    {
        int placed = 0;

        for (int ring = 0; placed < cargoCount; ring++)
        {
            float half = arenaHalfSize + 1f + ring * cargoStep;
            int perSide = Mathf.FloorToInt(half * 2f / cargoStep);

            for (int i = 0; i < perSide * 4 && placed < cargoCount; i++)
            {
                float along = -half + (i % perSide) * cargoStep;
                Quaternion side = Quaternion.Euler(0f, i / perSide * 90f, 0f);

                GameObject cargo = Instantiate(
                    cargoPrefabs[random.Next(cargoPrefabs.Length)],
                    side * new Vector3(along, 0f, half),
                    side, room.transform);

                room.Add(cargo.GetComponent<FadeObject>(), true);
                placed++;
            }
        }
    }

    private void PlaceEnemies()
    {
        for (int i = 0; i < enemyCount; i++)
        {
            Instantiate(enemyPrefabs[i % enemyPrefabs.Length],
                RandomPoint(), Quaternion.identity, enemyParent);
        }
    }

    private void PlaceLights()
    {
        int side = Mathf.CeilToInt(Mathf.Sqrt(lightCount));

        for (int i = 0; i < lightCount; i++)
        {
            Light lamp = new GameObject("Cargo Light " + i).AddComponent<Light>();
            lamp.transform.SetParent(transform);
            lamp.transform.position = new Vector3(
                (i % side - (side - 1) * 0.5f) * 8f, 3f,
                (i / side - (side - 1) * 0.5f) * 8f);
            lamp.type = LightType.Point;
            lamp.range = lightRange;
            lamp.intensity = 2f;
            lamp.color = i % 3 == 0
                ? new Color(1f, 0.72f, 0.45f) : new Color(0.6f, 0.8f, 1f);
        }
    }

    private Vector3 RandomPoint()
    {
        float size = arenaHalfSize - 1f;

        return new Vector3(
            ((float)random.NextDouble() * 2f - 1f) * size, 0f,
            ((float)random.NextDouble() * 2f - 1f) * size);
    }
}
