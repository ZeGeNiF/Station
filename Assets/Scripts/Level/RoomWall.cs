using UnityEngine;

// Стена или дверь между двумя комнатами.
// Камера смотрит под углом, поэтому одну комнату стена закрывает,
// а для другой служит обычной дальней стеной.
[RequireComponent(typeof(FadeObject))]
public class RoomWall : MonoBehaviour
{
    [Tooltip("Комната со стороны камеры: видит стену целой. Может быть пусто.")]
    [SerializeField] private RoomArea roomInFront;
    [Tooltip("Комната за стеной: стена для неё становится прозрачной. Может быть пусто.")]
    [SerializeField] private RoomArea roomBehind;

    private FadeObject fade;

    private void Awake()
    {
        fade = GetComponent<FadeObject>();
    }

    public void Refresh(bool instantly)
    {
        bool frontVisible = roomInFront != null && roomInFront.IsVisible;
        bool behindVisible = roomBehind != null && roomBehind.IsVisible;

        fade.SetVisible(frontVisible || behindVisible, instantly);
        fade.SetSeeThrough(behindVisible, instantly);
    }
}
