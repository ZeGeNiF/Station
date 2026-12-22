using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

// Голова не отрывается, но на нуле у робота сбоит зрение:
// по экрану бегут полосы-артефакты, а картинка время от времени
// подвисает (мир застывает на кадре, хотя игра идёт дальше).
// Аптечка чинит голову — эффекты пропадают.
[RequireComponent(typeof(PlayerHealth))]
public class HeadDamageEffects : MonoBehaviour
{
    [Header("Артефакты")]
    [Tooltip("Сколько полос одновременно может быть на экране.")]
    [SerializeField] private int maxStripes = 6;
    [Tooltip("Как часто полосы перескакивают на новое место, сек.")]
    [SerializeField] private float stripeChangeInterval = 0.06f;
    [Tooltip("Доля времени, когда полосы видны.")]
    [Range(0f, 1f)][SerializeField] private float stripeChance = 0.45f;
    [Range(0f, 1f)][SerializeField] private float scanlineAlpha = 0.12f;

    [Header("Подвисания")]
    [SerializeField] private Vector2 freezeInterval = new Vector2(2.5f, 6f);
    [SerializeField] private Vector2 freezeDuration = new Vector2(0.25f, 0.7f);

    private static readonly Color[] StripeColors =
    {
        new Color(0f, 1f, 0.9f, 0.6f),
        new Color(1f, 0.1f, 0.6f, 0.55f),
        new Color(1f, 1f, 1f, 0.45f),
        new Color(0f, 0f, 0f, 0.8f)
    };

    private PlayerHealth health;
    private Camera worldCamera;

    private GameObject root;
    private RawImage frozenFrame;
    private RawImage scanlines;
    private readonly List<RawImage> stripes = new();
    private Texture2D noiseTexture;
    private RenderTexture frozenTexture;

    private float nextStripeChange;
    private float nextFreeze;
    private float freezeEnd;

    public bool IsActive => health != null && !health.IsDead &&
        health.GetHealth(BodyPart.Head) <= 0f;

    private void Awake()
    {
        health = GetComponent<PlayerHealth>();
    }

    private void Start()
    {
        worldCamera = Camera.main;
        BuildOverlay();
        root.SetActive(false);
    }

    private void OnDestroy()
    {
        if (frozenTexture != null)
            frozenTexture.Release();
        if (root != null)
            Destroy(root);
    }

    private void Update()
    {
        // На паузе и в меню экран должен быть чистым.
        bool show = IsActive && Time.timeScale > 0f;

        if (root.activeSelf != show)
        {
            root.SetActive(show);
            if (show)
                ScheduleFreeze();
            else
                frozenFrame.enabled = false;
        }

        if (!show)
            return;

        UpdateStripes();
        UpdateFreeze();
    }

    private void UpdateStripes()
    {
        if (Time.unscaledTime < nextStripeChange)
            return;

        nextStripeChange = Time.unscaledTime + stripeChangeInterval * Random.Range(0.5f, 1.5f);

        bool visible = Random.value < stripeChance;

        foreach (RawImage stripe in stripes)
        {
            bool on = visible && Random.value < 0.6f;
            stripe.enabled = on;
            if (!on)
                continue;

            RectTransform rect = stripe.rectTransform;
            float y = Random.value;
            float height = Random.Range(0.005f, 0.06f);
            float shift = Random.Range(-0.05f, 0.05f);

            rect.anchorMin = new Vector2(shift, y);
            rect.anchorMax = new Vector2(1f + shift, Mathf.Min(1f, y + height));

            stripe.color = StripeColors[Random.Range(0, StripeColors.Length)];
            stripe.uvRect = new Rect(Random.value, Random.value, Random.Range(0.3f, 1.5f), 0.05f);
        }

        scanlines.uvRect = new Rect(0f, Random.value, 1f, Screen.height / 4f);
    }

    private void ScheduleFreeze()
    {
        nextFreeze = Time.time + Random.Range(freezeInterval.x, freezeInterval.y);
    }

    private void UpdateFreeze()
    {
        if (frozenFrame.enabled)
        {
            if (Time.time >= freezeEnd)
            {
                frozenFrame.enabled = false;
                ScheduleFreeze();
            }
            return;
        }

        if (Time.time >= nextFreeze)
            StartFreeze();
    }

    // Снимок мира без интерфейса: HUD остаётся живым поверх застывшей картинки.
    private void StartFreeze()
    {
        if (worldCamera == null)
            worldCamera = Camera.main;
        if (worldCamera == null)
        {
            ScheduleFreeze();
            return;
        }

        if (frozenTexture == null || frozenTexture.width != Screen.width ||
            frozenTexture.height != Screen.height)
        {
            if (frozenTexture != null)
                frozenTexture.Release();
            frozenTexture = new RenderTexture(Screen.width, Screen.height, 24);
        }

        RenderTexture previous = worldCamera.targetTexture;
        worldCamera.targetTexture = frozenTexture;
        worldCamera.Render();
        worldCamera.targetTexture = previous;

        frozenFrame.texture = frozenTexture;
        frozenFrame.enabled = true;
        freezeEnd = Time.time + Random.Range(freezeDuration.x, freezeDuration.y);
    }

    private void BuildOverlay()
    {
        root = new GameObject("HeadDamageOverlay");

        Canvas canvas = root.AddComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        // Под основным интерфейсом: HUD, пауза и экран смерти читаются.
        canvas.sortingOrder = -1;

        noiseTexture = CreateNoiseTexture();

        frozenFrame = CreateLayer("FrozenFrame", null);
        frozenFrame.color = new Color(0.85f, 0.95f, 0.95f, 1f);
        frozenFrame.enabled = false;

        for (int i = 0; i < maxStripes; i++)
        {
            RawImage stripe = CreateLayer("Stripe" + i, noiseTexture);
            stripe.enabled = false;
            stripes.Add(stripe);
        }

        scanlines = CreateLayer("Scanlines", CreateScanlineTexture());
        scanlines.color = new Color(0f, 0f, 0f, scanlineAlpha);
    }

    private RawImage CreateLayer(string name, Texture texture)
    {
        GameObject layer = new GameObject(name, typeof(RectTransform));
        layer.transform.SetParent(root.transform, false);

        RectTransform rect = (RectTransform)layer.transform;
        rect.anchorMin = Vector2.zero;
        rect.anchorMax = Vector2.one;
        rect.offsetMin = Vector2.zero;
        rect.offsetMax = Vector2.zero;

        RawImage image = layer.AddComponent<RawImage>();
        image.texture = texture;
        image.raycastTarget = false;
        return image;
    }

    private static Texture2D CreateNoiseTexture()
    {
        const int width = 128;
        const int height = 8;

        Texture2D texture = new Texture2D(width, height, TextureFormat.RGBA32, false)
        {
            filterMode = FilterMode.Point,
            wrapMode = TextureWrapMode.Repeat,
            name = "HeadNoise"
        };

        Color[] pixels = new Color[width * height];
        for (int i = 0; i < pixels.Length; i++)
        {
            float v = Random.value;
            pixels[i] = new Color(1f, 1f, 1f, v > 0.35f ? v : 0f);
        }

        texture.SetPixels(pixels);
        texture.Apply();
        return texture;
    }

    private static Texture2D CreateScanlineTexture()
    {
        Texture2D texture = new Texture2D(1, 4, TextureFormat.RGBA32, false)
        {
            filterMode = FilterMode.Point,
            wrapMode = TextureWrapMode.Repeat,
            name = "HeadScanlines"
        };

        texture.SetPixels(new[] { Color.white, Color.white, Color.clear, Color.clear });
        texture.Apply();
        return texture;
    }
}
