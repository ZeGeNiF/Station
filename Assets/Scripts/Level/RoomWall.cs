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

    [Tooltip("Часть пристройки: пока игрок внутри неё, стена видна целиком.")]
    [SerializeField] private CellZone cell;
    [Tooltip("Ближняя к камере стена пристройки: изнутри остаётся прозрачной.")]
    [SerializeField] private bool nearSide;

    private FadeObject fade;

    private void Awake()
    {
        fade = GetComponent<FadeObject>();
    }

    public void Refresh(bool instantly, Vector3 player)
    {
        bool frontVisible = roomInFront != null && roomInFront.IsVisible;
        bool behindVisible = roomBehind != null && roomBehind.IsVisible;
        bool visible = frontVisible || behindVisible;
        bool through = behindVisible;

        if (cell != null && cell.Contains(player))
        {
            visible = true;
            through = nearSide;
        }

        fade.SetVisible(visible, instantly);
        fade.SetSeeThrough(through, instantly);
    }
}
