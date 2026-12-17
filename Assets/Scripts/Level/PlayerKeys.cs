using System.Collections.Generic;
using UnityEngine;
using TMPro;

public enum KeyType
{
    None,
    StaffKey,
    BossKey
}

// Ключ-карты игрока. Висит на объекте Player.
public class PlayerKeys : MonoBehaviour
{
    [SerializeField] private TMP_Text keysText;

    private readonly List<KeyType> keys = new List<KeyType>();

    private void Start()
    {
        UpdateUI();
    }

    public bool HasKey(KeyType key)
    {
        return key == KeyType.None || keys.Contains(key);
    }

    public void AddKey(KeyType key)
    {
        if (HasKey(key))
            return;

        keys.Add(key);
        UpdateUI();
    }

    // Ключ одноразовый: после двери он пропадает и из списка на экране.
    public void UseKey(KeyType key)
    {
        keys.Remove(key);
        UpdateUI();
    }

    public static string GetName(KeyType key)
    {
        switch (key)
        {
            case KeyType.StaffKey: return "ключ-карта персонала";
            case KeyType.BossKey: return "ключ-карта охраны";
            default: return "";
        }
    }

    private void UpdateUI()
    {
        if (keysText == null)
            return;

        string text = "";

        foreach (KeyType key in keys)
            text += "- " + GetName(key) + "\n";

        keysText.text = text;
    }
}
