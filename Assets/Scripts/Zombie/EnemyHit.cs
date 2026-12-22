using System;
using UnityEngine;

// Куда приходится удар врага. Не в ближайший хитбокс, а случайно,
// по весам атаки: удар сверху чаще бьёт голову, захват ног — ноги и т. д.
[Serializable]
public struct HitWeights
{
    public float head;
    public float torso;
    [Tooltip("На обе руки вместе: какая именно — случайно.")]
    public float arms;
    [Tooltip("На обе ноги вместе: какая именно — случайно.")]
    public float legs;

    public HitWeights(float head, float torso, float arms, float legs)
    {
        this.head = head;
        this.torso = torso;
        this.arms = arms;
        this.legs = legs;
    }
}

public static class EnemyHit
{
    // Выбирает часть тела по весам среди тех, что у робота есть.
    // Если не подходит ничего, удар идёт в корпус.
    public static BodyPart Pick(HitWeights w, PlayerHealth player)
    {
        float head = player.HasPart(BodyPart.Head) ? Mathf.Max(0f, w.head) : 0f;
        float torso = Mathf.Max(0f, w.torso);
        BodyPart arm = PickSide(player, BodyPart.LeftArm, BodyPart.RightArm, out bool hasArm);
        BodyPart leg = PickSide(player, BodyPart.LeftLeg, BodyPart.RightLeg, out bool hasLeg);
        float arms = hasArm ? Mathf.Max(0f, w.arms) : 0f;
        float legs = hasLeg ? Mathf.Max(0f, w.legs) : 0f;

        float total = head + torso + arms + legs;
        if (total <= 0f)
            return BodyPart.Torso;

        float r = UnityEngine.Random.value * total;
        if ((r -= head) < 0f) return BodyPart.Head;
        if ((r -= torso) < 0f) return BodyPart.Torso;
        if ((r -= arms) < 0f) return arm;
        return legs > 0f ? leg : BodyPart.Torso;
    }

    private static BodyPart PickSide(PlayerHealth player, BodyPart left, BodyPart right, out bool any)
    {
        bool l = player.HasPart(left);
        bool r = player.HasPart(right);
        any = l || r;
        if (l && r)
            return UnityEngine.Random.value < 0.5f ? left : right;
        return l ? left : right;
    }

    // Робот в досягаемости: не дальше reach и не дальше angle градусов от взгляда врага.
    public static bool InReach(Transform attacker, Transform player, float reach, float angle)
    {
        Vector3 to = player.position - attacker.position;
        to.y = 0f;
        if (to.magnitude > reach)
            return false;
        return to.sqrMagnitude < 0.0001f || Vector3.Angle(attacker.forward, to) <= angle;
    }

    // Робот прямо на пути рывка: впереди не дальше front и не дальше halfWidth в сторону.
    public static bool InDashPath(Vector3 attacker, Vector3 direction, Vector3 player, float front, float halfWidth)
    {
        Vector3 rel = player - attacker;
        rel.y = 0f;
        direction.y = 0f;
        direction.Normalize();
        float along = Vector3.Dot(rel, direction);
        float side = (rel - direction * along).magnitude;
        return along >= -0.1f && along <= front && side <= halfWidth;
    }
}
