using UnityEngine;
using UnityEngine.AI;

// Раздвижная дверь. Зелёная открывается сама, когда игрок рядом.
// Красная закрыта: ей нужен ключ или событие уровня.
public class Door : MonoBehaviour
{
    [Header("Замок")]
    [SerializeField] private KeyType requiredKey = KeyType.None;
    [Tooltip("Дверь открывает только событие уровня, ключа к ней нет.")]
    [SerializeField] private bool lockedByEvent = false;
    [SerializeField] private string lockedMessage = "Дверь заблокирована";

    [Header("Движение створки")]
    [SerializeField] private Transform panel;
    [SerializeField] private Vector3 openOffset = new Vector3(1.8f, 0f, 0f);
    [SerializeField] private float speed = 5f;

    [Header("Индикатор")]
    [Tooltip("Зелёные лампы над дверью и полосы на полу.")]
    [SerializeField] private GameObject[] openLights;
    [Tooltip("Красные лампы над дверью и полосы на полу.")]
    [SerializeField] private GameObject[] lockedLights;

    [Header("Видимость комнат")]
    [Tooltip("Две комнаты, которые соединяет дверь.")]
    [SerializeField] private RoomArea[] rooms;
    [SerializeField] private float doorwayDepth = 1.3f;
    [SerializeField] private float doorwayWidth = 3f;

    private Vector3 closedPosition;
    private bool keyUsed;
    private bool isSealed;
    private bool wasOpen;
    private PlayerKeys playerNearby;
    private NavMeshObstacle blocker;

    public bool IsLocked =>
        isSealed || lockedByEvent || (requiredKey != KeyType.None && !keyUsed);

    public RoomArea[] Rooms => rooms;

    // Игрок стоит в проёме открытой двери.
    public bool IsInDoorway(Vector3 position)
    {
        if (IsLocked)
            return false;

        Vector3 local = transform.InverseTransformPoint(position);

        return Mathf.Abs(local.z) < doorwayDepth &&
               Mathf.Abs(local.x) < doorwayWidth * 0.5f;
    }

    private void Awake()
    {
        closedPosition = panel.localPosition;

        // Запертая дверь вырезает проём из NavMesh: враги не ходят и не таранят сквозь неё.
        blocker = gameObject.AddComponent<NavMeshObstacle>();
        blocker.shape = NavMeshObstacleShape.Box;
        blocker.center = new Vector3(0f, 1.5f, 0f);
        blocker.size = new Vector3(doorwayWidth + 0.4f, 3f, 0.6f);
        blocker.carving = true;
        blocker.carveOnlyStationary = false;
        UpdateIndicators();
    }

    private void Update()
    {
        bool open = playerNearby != null && !IsLocked;

        if (open != wasOpen)
        {
            wasOpen = open;
            PlaySound(open ? SoundType.DoorOpen : SoundType.DoorClose);
        }

        panel.localPosition = Vector3.MoveTowards(
            panel.localPosition,
            open ? closedPosition + openOffset : closedPosition,
            speed * Time.deltaTime);
    }

    // Временно запирает дверь на время боя.
    public void Seal(bool value)
    {
        isSealed = value;
        UpdateIndicators();
    }

    // Открывает дверь, которую держало закрытой событие уровня.
    public void Unlock()
    {
        lockedByEvent = false;
        UpdateIndicators();
        GameSounds.Play(SoundType.DoorUnlocked);
    }

    private void OnTriggerEnter(Collider other)
    {
        if (!other.CompareTag("Player"))
            return;

        playerNearby = other.GetComponent<PlayerKeys>();

        if (playerNearby == null || !IsLocked)
            return;

        if (isSealed || lockedByEvent)
        {
            LevelMessages.Show(lockedMessage);
            PlaySound(SoundType.DoorLocked);
            return;
        }

        if (playerNearby.HasKey(requiredKey))
        {
            keyUsed = true;
            playerNearby.UseKey(requiredKey);
            UpdateIndicators();
            LevelMessages.Show("Дверь открыта, ключ-карта использована");
            PlaySound(SoundType.DoorUnlocked);
        }
        else
        {
            LevelMessages.Show("Нужна " + PlayerKeys.GetName(requiredKey));
            PlaySound(SoundType.DoorLocked);
        }
    }

    private void OnTriggerExit(Collider other)
    {
        if (other.CompareTag("Player"))
            playerNearby = null;
    }

    private void PlaySound(SoundType type)
    {
        GameSounds.PlayAt(type, transform.position + Vector3.up);
    }

    private void UpdateIndicators()
    {
        foreach (GameObject item in openLights)
            item.SetActive(!IsLocked);

        foreach (GameObject item in lockedLights)
            item.SetActive(IsLocked);

        if (blocker != null)
            blocker.enabled = IsLocked;
    }
}
