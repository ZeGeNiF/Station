using UnityEngine;

// Игрок слышит мир с места робота, а не камеры: камера стоит далеко.
// Стороны при этом берутся от камеры: справа на экране — справа в наушниках.
[RequireComponent(typeof(AudioListener))]
public class PlayerListener : MonoBehaviour
{
    [SerializeField] private Transform cameraTransform;

    private void LateUpdate()
    {
        transform.rotation =
            Quaternion.Euler(0f, cameraTransform.eulerAngles.y, 0f);
    }
}
