using System;
using UnityEngine;

// Какой префаб подбора соответствует руке/ноге с данной модификацией.
// Нужен, чтобы после замены на полу лежала правильная модель.
// Лежит в Resources, поэтому находится без ссылок из сцены.
[CreateAssetMenu(fileName = "LimbPickupCatalog", menuName = "Station/Limb Pickup Catalog")]
public class LimbPickupCatalog : ScriptableObject
{
    [Serializable]
    public struct Entry
    {
        public LimbKind kind;
        public LimbMod mod;
        public LimbPickup prefab;
    }

    [SerializeField] private Entry[] entries = Array.Empty<Entry>();

    private static LimbPickupCatalog instance;

    public static LimbPickupCatalog Instance
    {
        get
        {
            if (instance == null)
                instance = Resources.Load<LimbPickupCatalog>("LimbPickupCatalog");
            return instance;
        }
    }

    public LimbPickup Find(LimbKind kind, LimbMod mod)
    {
        foreach (Entry entry in entries)
        {
            if (entry.kind == kind && entry.mod == mod)
                return entry.prefab;
        }
        return null;
    }
}
