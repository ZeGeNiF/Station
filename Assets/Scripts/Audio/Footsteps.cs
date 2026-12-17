using UnityEngine;

// Звук шага, когда стопа робота касается пола.
public class Footsteps : MonoBehaviour
{
    [Tooltip("Ниже этой высоты стопа стоит на полу.")]
    [SerializeField] private float stepHeight = 0.18f;
    [Tooltip("Выше этой высоты стопа поднята, и возможен новый шаг.")]
    [SerializeField] private float liftHeight = 0.3f;

    private Transform leftFoot;
    private Transform rightFoot;
    private bool leftLifted;
    private bool rightLifted;

    private void Start()
    {
        Animator animator = GetComponent<Animator>();

        leftFoot = animator.GetBoneTransform(HumanBodyBones.LeftFoot);
        rightFoot = animator.GetBoneTransform(HumanBodyBones.RightFoot);
    }

    private void LateUpdate()
    {
        CheckFoot(leftFoot, ref leftLifted);
        CheckFoot(rightFoot, ref rightLifted);
    }

    private void CheckFoot(Transform foot, ref bool lifted)
    {
        float height = foot.position.y - transform.position.y;

        if (height > liftHeight)
        {
            lifted = true;
        }
        else if (lifted && height < stepHeight)
        {
            lifted = false;
            GameSounds.Play(SoundType.Footstep);
        }
    }
}
