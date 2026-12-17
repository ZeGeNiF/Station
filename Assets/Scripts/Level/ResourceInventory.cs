using UnityEngine;
using TMPro;

// Детали, которые игрок пока только собирает.
public class ResourceInventory : MonoBehaviour
{
    [SerializeField] private TMP_Text scrapText;
    [SerializeField] private TMP_Text chipsText;

    public int Scrap { get; private set; }
    public int Chips { get; private set; }

    private void Start()
    {
        UpdateUI();
    }

    public void AddScrap(int amount)
    {
        Scrap += amount;
        UpdateUI();
    }

    public void AddChips(int amount)
    {
        Chips += amount;
        UpdateUI();
    }

    private void UpdateUI()
    {
        if (scrapText != null)
            scrapText.text = Scrap.ToString();

        if (chipsText != null)
            chipsText.text = Chips.ToString();
    }
}
