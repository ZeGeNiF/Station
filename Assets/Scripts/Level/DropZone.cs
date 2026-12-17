using UnityEngine;

// Место, где игроку разрешено спрыгнуть с края.
// Поставь на пустой объект с Box Collider (Is Trigger) так,
// чтобы он накрывал край. Во всех других местах упасть нельзя.
[RequireComponent(typeof(Collider))]
public class DropZone : MonoBehaviour
{
}
