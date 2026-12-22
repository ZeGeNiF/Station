using TMPro;
using UnityEngine;
using UnityEngine.UI;

// Полоска здоровья босса внизу экрана. Появляется, когда босс начинает бой,
// плавно уменьшается (светлый «след» догоняет урон), исчезает при смерти
// босса, смерти робота или если бой прервался.
[RequireComponent(typeof(ZombieHealth))]
public class BossHealthBar : MonoBehaviour
{
    [SerializeField] private string bossName = "РЕГУЛЯТОР";
    [Tooltip("Отметки на полоске (доля здоровья), например момент подкрепления.")]
    [SerializeField] private float[] marks = { 0.5f };
    [SerializeField] private Color fillColor = new Color(0.72f, 0.12f, 0.1f);
    [SerializeField] private Color trailColor = new Color(1f, 0.85f, 0.6f);
    [Tooltip("Через сколько секунд след начинает догонять урон.")]
    [SerializeField] private float trailDelay = 0.4f;
    [SerializeField] private float trailSpeed = 0.5f;
    [SerializeField] private float fadeSpeed = 3f;
    [Tooltip("Если босс столько секунд не преследует робота, полоска прячется.")]
    [SerializeField] private float hideAfterCalm = 4f;

    private ZombieHealth health;
    private RoomEnemy roomEnemy;
    private PlayerHealth player;

    private GameObject hud;
    private CanvasGroup group;
    private RectTransform fill;
    private RectTransform trail;
    private float shown;
    private float trailValue = 1f;
    private float lastDamageTime;
    private float lastChaseTime = -100f;
    private bool started;

    private void Awake()
    {
        health = GetComponent<ZombieHealth>();
        roomEnemy = GetComponent<RoomEnemy>();
        health.Damaged += OnDamaged;
    }

    private void OnDestroy()
    {
        if (health != null)
            health.Damaged -= OnDamaged;
        if (hud != null)
            Destroy(hud);
    }

    private void OnDisable()
    {
        if (hud != null)
            hud.SetActive(false);
    }

    private void OnEnable()
    {
        if (hud != null)
            hud.SetActive(true);
    }

    private void OnDamaged(float amount)
    {
        lastDamageTime = Time.time;
        started = true;
        lastChaseTime = Time.time;
    }

    private void Update()
    {
        if (player == null)
            player = FindFirstObjectByType<PlayerHealth>();

        bool chasing = roomEnemy != null && roomEnemy.IsChasing;
        if (chasing)
        {
            started = true;
            lastChaseTime = Time.time;
        }

        bool visible = started && !health.IsDead && (player == null || !player.IsDead) &&
            Time.time - lastChaseTime < hideAfterCalm;

        float target = visible ? 1f : 0f;
        shown = Mathf.MoveTowards(shown, target, fadeSpeed * Time.deltaTime);
        if (shown <= 0f && hud == null)
            return;

        if (hud == null)
            BuildHud();

        float value = health.MaxHealth > 0f ? health.Health / health.MaxHealth : 0f;
        if (Time.time - lastDamageTime > trailDelay)
            trailValue = Mathf.MoveTowards(trailValue, value, trailSpeed * Time.deltaTime);
        trailValue = Mathf.Max(trailValue, value);

        fill.anchorMax = new Vector2(value, 1f);
        trail.anchorMax = new Vector2(trailValue, 1f);
        group.alpha = shown;
    }

    private void BuildHud()
    {
        hud = new GameObject("BossHud", typeof(Canvas), typeof(CanvasScaler), typeof(CanvasGroup));
        var canvas = hud.GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        canvas.sortingOrder = 40;
        var scaler = hud.GetComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1920f, 1080f);
        scaler.matchWidthOrHeight = 0.5f;
        group = hud.GetComponent<CanvasGroup>();
        group.interactable = false;
        group.blocksRaycasts = false;
        group.alpha = 0f;

        // Рамка: тёмная подложка с тонкой светлой каймой — не как у робота.
        var border = Rect("Border", hud.transform, new Color(0.85f, 0.8f, 0.7f, 0.8f));
        border.anchorMin = border.anchorMax = new Vector2(0.5f, 0f);
        border.pivot = new Vector2(0.5f, 0f);
        border.anchoredPosition = new Vector2(0f, 70f);
        border.sizeDelta = new Vector2(1100f, 24f);

        var back = Rect("Back", border, new Color(0.05f, 0.04f, 0.04f, 0.9f));
        Stretch(back, 2f);

        trail = Rect("Trail", back, trailColor);
        Stretch(trail, 2f);
        trail.anchorMax = new Vector2(1f, 1f);

        fill = Rect("Fill", back, fillColor);
        Stretch(fill, 2f);

        foreach (float m in marks)
        {
            var mark = Rect("Mark", back, new Color(0.9f, 0.9f, 0.9f, 0.85f));
            mark.anchorMin = new Vector2(m, 0f);
            mark.anchorMax = new Vector2(m, 1f);
            mark.sizeDelta = new Vector2(3f, 0f);
            mark.anchoredPosition = Vector2.zero;
        }

        var text = new GameObject("Name", typeof(RectTransform), typeof(TextMeshProUGUI));
        var textRect = text.GetComponent<RectTransform>();
        textRect.SetParent(border, false);
        textRect.anchorMin = new Vector2(0f, 1f);
        textRect.anchorMax = new Vector2(1f, 1f);
        textRect.pivot = new Vector2(0.5f, 0f);
        textRect.anchoredPosition = new Vector2(0f, 6f);
        textRect.sizeDelta = new Vector2(0f, 44f);
        var label = text.GetComponent<TextMeshProUGUI>();
        TMP_Text any = FindFirstObjectByType<TMP_Text>(FindObjectsInactive.Include);
        label.font = any != null ? any.font : TMP_Settings.defaultFontAsset;
        label.text = bossName;
        label.fontSize = 32f;
        label.characterSpacing = 12f;
        label.alignment = TextAlignmentOptions.Center;
        label.color = new Color(0.92f, 0.88f, 0.8f);
        label.outlineWidth = 0.2f;
    }

    private static RectTransform Rect(string name, Transform parent, Color color)
    {
        var go = new GameObject(name, typeof(RectTransform), typeof(Image));
        var rect = go.GetComponent<RectTransform>();
        rect.SetParent(parent, false);
        go.GetComponent<Image>().color = color;
        return rect;
    }

    private static void Stretch(RectTransform rect, float inset)
    {
        rect.anchorMin = Vector2.zero;
        rect.anchorMax = Vector2.one;
        rect.offsetMin = new Vector2(inset, inset);
        rect.offsetMax = new Vector2(-inset, -inset);
    }
}
