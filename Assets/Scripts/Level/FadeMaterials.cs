using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

// Создаёт прозрачные копии материалов для плавного исчезновения.
// Объект рисуется в два шага: сначала только глубина всех его частей,
// потом цвет. Поэтому сквозь одну часть не видно другую,
// и предмет из многих деталей тает как одно целое.
public static class FadeMaterials
{
    // Предметы остаются в очереди непрозрачных объектов:
    // так у них сохраняются тень и затемнение на полу вокруг.
    private const int PropQueue = (int)RenderQueue.GeometryLast;
    // Стены рисуются последними, поверх всей комнаты.
    private const int WallQueue = (int)RenderQueue.Transparent;

    private static readonly Dictionary<(Material, bool), Material[]> cache =
        new Dictionary<(Material, bool), Material[]>();

    // Возвращает пару: материал цвета и материал глубины.
    public static Material[] Get(Material normal, bool isWall)
    {
        var key = (normal, isWall);

        if (cache.TryGetValue(key, out Material[] pair) && pair[0] != null)
            return pair;

        int queue = isWall ? WallQueue : PropQueue;

        pair = new[]
        {
            Create(normal, BlendMode.SrcAlpha, BlendMode.OneMinusSrcAlpha, queue),
            Create(normal, BlendMode.Zero, BlendMode.One, queue - 1)
        };

        cache[key] = pair;
        return pair;
    }

    private static Material Create(
        Material normal, BlendMode source, BlendMode destination, int queue)
    {
        Material copy = new Material(normal);

        copy.SetFloat("_Surface", 1f);
        copy.SetFloat("_SrcBlend", (float)source);
        copy.SetFloat("_DstBlend", (float)destination);
        copy.SetFloat("_SrcBlendAlpha", (float)source);
        copy.SetFloat("_DstBlendAlpha", (float)destination);
        copy.SetFloat("_ZWrite", 1f);
        copy.renderQueue = queue;

        return copy;
    }
}
