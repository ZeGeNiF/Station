using UnityEngine;
using UnityEngine.InputSystem;
using TMPro;

public class MedkitInventory : MonoBehaviour
{
    [Header("Настройки аптечек")]
    [SerializeField] private int maxMedkits = 3;
    [SerializeField] private int medkits = 0;

    [Header("Интерфейс")]
    [SerializeField] private TMP_Text medkitText;

    [Header("Лечение")]
    [SerializeField] private PlayerHealth playerHealth;

    public bool IsFull => medkits >= maxMedkits;
    public int Count => medkits;

    private RepairMenu repairMenu;

    private void Awake()
    {
        repairMenu = GetComponent<RepairMenu>();
    }

    private void Start()
    {
        medkits = Mathf.Clamp(medkits, 0, maxMedkits);
        UpdateUI();
    }

    void Update()
    {
        if (GameControls.Pressed(GameAction.RepairMenu))
        {
            // Если есть меню ремонта, H открывает его и игрок
            // сам выбирает часть; иначе набор чинит всё сразу.
            if (repairMenu != null)
            {
                if (!RepairMenu.IsOpen)
                    repairMenu.TryOpen();
            }
            else
            {
                UseMedkit();
            }
        }
    }

    public bool AddMedkit()
    {
        if (medkits >= maxMedkits)
        {
            Debug.Log("Инвентарь аптечек полон.");
            return false;
        }

        medkits++;
        UpdateUI();

        Debug.Log("Аптечка подобрана. Колличество: " + medkits);

        return true;
    }

    // Потратить один набор (для меню ремонта).
    public bool UseOne()
    {
        if (medkits <= 0)
            return false;

        medkits--;
        UpdateUI();
        Debug.Log("Ремонтный набор использован. Осталось: " + medkits);
        return true;
    }

    private void UseMedkit()
    {
        if (playerHealth == null)
        {
            Debug.LogWarning("Не назначен PlayerHealth.", this);
            return;
        }

        if (medkits <= 0)
        {
            Debug.Log("Нет аптечек.");
            return;
        }

        if (!playerHealth.HealAllParts())
        {
            Debug.Log("Лечение невозможно: здоровье полное или персонаж погиб.");
            return;
        }

        GameSounds.Play(SoundType.Repair);

        medkits--;
        UpdateUI();

        Debug.Log("Аптечка использована. Осталось: " + medkits);
    }

    private void UpdateUI()
    {
        if (medkitText != null)
        {
            medkitText.text = medkits + "/" + maxMedkits;
        }
    }
}
