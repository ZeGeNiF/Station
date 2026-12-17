using System.Collections.Generic;
using UnityEngine;

// Комната уровня. Границы задают Box Collider на этом же объекте
// (для Г-образной комнаты их два). Всё, что лежит внутри объекта
// и имеет FadeObject, видно только вместе с комнатой.
public class RoomArea : MonoBehaviour
{
    private BoxCollider[] boxes;
    private readonly List<FadeObject> contents = new List<FadeObject>();

    public bool IsVisible { get; private set; }

    private void Awake()
    {
        boxes = GetComponents<BoxCollider>();
        contents.AddRange(GetComponentsInChildren<FadeObject>(true));
    }

    public bool Contains(Vector3 position)
    {
        foreach (BoxCollider box in boxes)
        {
            Vector3 local = transform.InverseTransformPoint(position) - box.center;
            Vector3 half = box.size * 0.5f;

            if (Mathf.Abs(local.x) <= half.x && Mathf.Abs(local.z) <= half.z)
                return true;
        }

        return false;
    }

    public void SetVisible(bool value, bool instantly = false)
    {
        if (IsVisible == value && !instantly)
            return;

        IsVisible = value;
        contents.RemoveAll(item => item == null);

        foreach (FadeObject item in contents)
            item.SetVisible(value, instantly);
    }

    // Добавляет предмет, который появился во время игры.
    public void Add(FadeObject item, bool showAtOnce)
    {
        contents.Add(item);

        item.SetVisible(showAtOnce && IsVisible, true);
        item.SetVisible(IsVisible);
    }

    // Предмет подобран и вернулся в пул.
    public void Remove(FadeObject item)
    {
        contents.Remove(item);
    }
}
