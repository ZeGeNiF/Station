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

    [Tooltip("Часть пристройки: видна, только пока игрок внутри неё.")]
    [SerializeField] private CellZone cell;
    [Tooltip("Ближняя к камере стена пристройки: изнутри остаётся прозрачной.")]
    [SerializeField] private bool nearSide;

    private FadeObject fade;
    private bool wasInside;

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

        // Пристройку видно только изнутри, и появляется она быстро, но плавно.
        if (cell != null)
        {
            bool inside = cell.Contains(player);
            if (inside == wasInside && !instantly)
                return;
            wasInside = inside;
            cell.SetLit(inside);
            fade.SetFadeTime(cell.FadeTime);
            fade.SetVisible(inside, instantly);
            fade.SetSeeThrough(nearSide, true);
            return;
        }

        fade.SetVisible(visible, instantly);
        fade.SetSeeThrough(through, instantly);
    }
}
