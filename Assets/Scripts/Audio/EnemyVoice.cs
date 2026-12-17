using UnityEngine;

// Голос врага. У крупных врагов он ниже, у быстрых выше.
public class EnemyVoice : MonoBehaviour
{
    [Range(0.5f, 1.5f)]
    [SerializeField] private float pitch = 1f;

    public void Notice() => Say(SoundType.EnemyNotice);

    public void Attack() => Say(SoundType.EnemyAttack);

    public void Death() => Say(SoundType.EnemyDeath);

    private void Say(SoundType type)
    {
        GameSounds.PlayAt(type, transform.position + Vector3.up, pitch);
    }
}
