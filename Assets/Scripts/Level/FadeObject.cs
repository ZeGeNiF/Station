using UnityEngine;
using UnityEngine.Rendering;

// Плавно показывает и прячет объект целиком, со всеми его частями.
// Тень объекта остаётся на месте, даже когда он стал прозрачным.
// Update работает только во время перехода, потом компонент засыпает.
public class FadeObject : MonoBehaviour
{
    [Tooltip("Насколько видна стена, за которой находится комната игрока.")]
    [Range(0f, 1f)][SerializeField] private float seeThroughAlpha = 0.12f;
    [Tooltip("Насколько виден предмет, который закрыл самого игрока.")]
    [Range(0f, 1f)][SerializeField] private float blockingAlpha = 0.3f;
    [Tooltip("Становиться прозрачным, если объект закрывает игрока.")]
    [SerializeField] private bool fadeWhenBlocking = false;
    [Tooltip("Оставлять тень, когда комната объекта скрыта.")]
    [SerializeField] private bool keepShadow = true;

    private static readonly int BaseColor = Shader.PropertyToID("_BaseColor");
    private static readonly int EmissionColor = Shader.PropertyToID("_EmissionColor");

    private Renderer[] renderers;
    private Material[][] normalMaterials;
    private Material[][] fadedMaterials;
    private ShadowCastingMode[] shadowModes;
    private MaterialPropertyBlock block;

    private bool visible = true;
    private bool seeThrough;
    private bool blocking;

    // Ход переходов от 0 до 1. У всех объектов они длятся одинаково,
    // поэтому стена, дверь и предметы меняются одновременно.
    private float visibleProgress = 1f;
    private float throughProgress;
    private float blockingProgress;
    private float appliedAlpha = 1f;

    public bool FadeWhenBlocking => fadeWhenBlocking;

    private void Awake()
    {
        Init();
        enabled = false;
    }

    // Объект мог быть выключен до своего Awake (узник камеры), поэтому готовимся по требованию.
    private void Init()
    {
        if (renderers != null)
            return;
        bool isWall = GetComponent<RoomWall>() != null;

        block = new MaterialPropertyBlock();
        renderers = GetComponentsInChildren<Renderer>(true);
        normalMaterials = new Material[renderers.Length][];
        fadedMaterials = new Material[renderers.Length][];
        shadowModes = new ShadowCastingMode[renderers.Length];

        for (int i = 0; i < renderers.Length; i++)
        {
            normalMaterials[i] = renderers[i].sharedMaterials;
            fadedMaterials[i] = FadeMaterials.Get(renderers[i].sharedMaterial, isWall);
            shadowModes[i] = renderers[i].shadowCastingMode;
        }
    }

    // Комната объекта видна или скрыта.
    public void SetVisible(bool value, bool instantly = false)
    {
        Init();
        Change(ref visible, value);

        if (instantly)
        {
            visibleProgress = value ? 1f : 0f;
            Apply(GetAlpha());
        }
    }

    // Стена стоит между камерой и комнатой игрока.
    public void SetSeeThrough(bool value, bool instantly = false)
    {
        Init();
        Change(ref seeThrough, value);

        if (instantly)
        {
            throughProgress = value ? 1f : 0f;
            Apply(GetAlpha());
        }
    }

    // Предмет закрывает самого игрока.
    public void SetBlocking(bool value)
    {
        Init();
        Change(ref blocking, value);
    }

    // Будит компонент, только если состояние действительно изменилось.
    private void Change(ref bool state, bool value)
    {
        if (state == value)
            return;

        state = value;
        enabled = true;
    }

    private void Update()
    {
        float step = Time.deltaTime / RoomVisibility.FadeTime;

        bool finished = Move(ref visibleProgress, visible, step) &
                        Move(ref throughProgress, seeThrough, step) &
                        Move(ref blockingProgress, blocking, step);

        float alpha = GetAlpha();

        if (!Mathf.Approximately(alpha, appliedAlpha))
            Apply(alpha);

        if (finished)
            enabled = false;
    }

    // Двигает переход к цели и сообщает, дошёл ли он до конца.
    private static bool Move(ref float progress, bool state, float step)
    {
        float goal = state ? 1f : 0f;
        progress = Mathf.MoveTowards(progress, goal, step);

        return progress == goal;
    }

    private float GetAlpha()
    {
        float through = Mathf.SmoothStep(1f, seeThroughAlpha, throughProgress);
        float block = Mathf.SmoothStep(1f, blockingAlpha, blockingProgress);

        return Mathf.SmoothStep(0f, 1f, visibleProgress) *
               Mathf.Min(through, block);
    }

    private void Apply(float alpha)
    {
        appliedAlpha = alpha;

        for (int i = 0; i < renderers.Length; i++)
        {
            if (renderers[i] != null)
                ApplyToRenderer(i, alpha);
        }
    }

    private void ApplyToRenderer(int index, float alpha)
    {
        Renderer item = renderers[index];
        bool hidden = alpha < 0.001f;
        bool castsShadow = shadowModes[index] != ShadowCastingMode.Off;

        // Скрытый предмет не рисуется, но его тень никуда не пропадает.
        item.enabled = !hidden || (keepShadow && castsShadow);
        item.shadowCastingMode = hidden && keepShadow && castsShadow
            ? ShadowCastingMode.ShadowsOnly
            : shadowModes[index];

        if (hidden || alpha > 0.999f)
        {
            item.sharedMaterials = normalMaterials[index];
            item.SetPropertyBlock(null, 0);
            return;
        }

        item.sharedMaterials = fadedMaterials[index];

        Material normal = normalMaterials[index][0];
        Color color = normal.GetColor(BaseColor);
        color.a = alpha;

        // Светящиеся полосы ярче остальных частей, поэтому их свечение
        // гасим отдельно, иначе они исчезают заметно позже.
        block.SetColor(BaseColor, color);
        block.SetColor(EmissionColor, normal.GetColor(EmissionColor) * alpha);
        item.SetPropertyBlock(block, 0);
    }
}
