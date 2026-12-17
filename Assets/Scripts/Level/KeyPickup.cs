using UnityEngine;

// Ключ-карта, которую игрок подбирает касанием. Лежит на месте.
public class KeyPickup : MonoBehaviour
{
    [SerializeField] private KeyType key = KeyType.StaffKey;

    private void OnTriggerEnter(Collider other)
    {
        if (!other.CompareTag("Player"))
            return;

        PlayerKeys playerKeys = other.GetComponent<PlayerKeys>();

        if (playerKeys == null)
            return;

        playerKeys.AddKey(key);
        LevelMessages.Show("Найдена " + PlayerKeys.GetName(key));
        GameSounds.Play(SoundType.KeyPickup);
        Destroy(gameObject);
    }
}
