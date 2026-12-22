using System;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

// Захват робота врагом (Сборщик): робот висит перед врагом, не может ходить,
// бить, ставить блок и уклоняться. Частые нажатия ЛКМ / ПКМ вырывают его.
[DefaultExecutionOrder(100)]
[RequireComponent(typeof(PlayerHealth))]
public class PlayerGrab : MonoBehaviour
{
    [Header("Вырывание")]
    [Tooltip("Насколько прогресс вырывания падает сам, в долях за секунду.")]
    [SerializeField] private float progressDecay = 0.15f;

    [Header("Подсказка")]
    [SerializeField] private Color barColor = new Color(0.9f, 0.75f, 0.3f);

    private PlayerHealth health;
    private Rigidbody body;
    private Transform holder;
    private float holdDistance;
    private float lift;
    private float groundY;
    private int pressesNeeded;
    private float progress;
    private Action onEscape;

    private GameObject hud;
    private RectTransform fill;
    private TMP_Text label;

    public bool IsGrabbed => holder != null;

    // От 0 до 1: насколько робот близок к тому, чтобы вырваться.
    public float Progress => progress;

    private void Awake()
    {
        health = GetComponent<PlayerHealth>();
        body = GetComponent<Rigidbody>();
    }

    // Возвращает false, если схватить нельзя (уже схвачен, мёртв).
    // lift — на сколько метров враг поднимает робота над полом.
    public bool TryGrab(Transform by, float distance, int presses, Action escaped, float lift = 0f)
    {
        if (IsGrabbed || health.IsDead || by == null)
            return false;

        // Схватили целиком — Клещи с ног отваливаются.
        if (TryGetComponent(out PlayerLegGrab legGrab))
            legGrab.DropAll();

        holder = by;
        holdDistance = distance;
        this.lift = lift;
        groundY = body != null ? body.position.y : transform.position.y;
        pressesNeeded = Mathf.Max(1, presses);
        progress = 0f;
        onEscape = escaped;

        ShowHud(true);
        UpdateHud();
        return true;
    }

    // Враг отпускает сам (бросок, смерть, его сбили).
    public void Release()
    {
        holder = null;
        onEscape = null;
        ShowHud(false);
    }

    private void Update()
    {
        if (!IsGrabbed)
            return;

        if (health.IsDead || !holder.gameObject.activeInHierarchy)
        {
            Release();
            return;
        }

        if (Time.timeScale > 0f)
        {
            if (GameControls.Pressed(GameAction.ArmAttack) || GameControls.Pressed(GameAction.LegAttack))
                progress += 1f / pressesNeeded;
            else
                progress = Mathf.Max(0f, progress - progressDecay * Time.deltaTime);
        }

        if (progress >= 1f)
        {
            Action escaped = onEscape;
            Release();
            escaped?.Invoke();
            return;
        }

        UpdateHud();
    }

    // Держим робота перед врагом, лицом к нему.
    private void FixedUpdate()
    {
        if (!IsGrabbed)
            return;

        Vector3 forward = holder.forward;
        forward.y = 0f;
        forward.Normalize();

        Vector3 target = holder.position + forward * holdDistance;
        target.y = lift > 0f ? groundY + lift : (body != null ? body.position.y : transform.position.y);

        if (body != null)
        {
            body.linearVelocity = Vector3.zero;
            body.MovePosition(target);
            body.MoveRotation(Quaternion.LookRotation(-forward));
        }
        else
        {
            transform.SetPositionAndRotation(target, Quaternion.LookRotation(-forward));
        }
    }

    private void OnDisable()
    {
        Release();
    }

    private void ShowHud(bool show)
    {
        if (show && hud == null)
            BuildHud();
        if (hud != null)
            hud.SetActive(show);
    }

    private void UpdateHud()
    {
        if (fill != null)
            fill.anchorMax = new Vector2(Mathf.Clamp01(progress), 1f);
        if (label != null)
            label.text = GameControls.KeyName(GameAction.ArmAttack) + " / " +
                GameControls.KeyName(GameAction.LegAttack) + " — вырваться!";
    }

    private void BuildHud()
    {
        hud = new GameObject("GrabHud", typeof(Canvas), typeof(CanvasScaler));
        var canvas = hud.GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        canvas.sortingOrder = 50;
        var scaler = hud.GetComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1920f, 1080f);
        scaler.matchWidthOrHeight = 0.5f;

        var frame = new GameObject("Frame", typeof(RectTransform), typeof(Image));
        var frameRect = frame.GetComponent<RectTransform>();
        frameRect.SetParent(hud.transform, false);
        frameRect.anchorMin = frameRect.anchorMax = new Vector2(0.5f, 0.32f);
        frameRect.sizeDelta = new Vector2(520f, 26f);
        frame.GetComponent<Image>().color = new Color(0f, 0f, 0f, 0.6f);

        var bar = new GameObject("Fill", typeof(RectTransform), typeof(Image));
        fill = bar.GetComponent<RectTransform>();
        fill.SetParent(frameRect, false);
        fill.anchorMin = Vector2.zero;
        fill.anchorMax = new Vector2(0f, 1f);
        fill.offsetMin = new Vector2(3f, 3f);
        fill.offsetMax = new Vector2(-3f, -3f);
        bar.GetComponent<Image>().color = barColor;

        var text = new GameObject("Label", typeof(RectTransform), typeof(TextMeshProUGUI));
        var textRect = text.GetComponent<RectTransform>();
        textRect.SetParent(frameRect, false);
        textRect.anchorMin = new Vector2(0f, 1f);
        textRect.anchorMax = new Vector2(1f, 1f);
        textRect.pivot = new Vector2(0.5f, 0f);
        textRect.anchoredPosition = new Vector2(0f, 8f);
        textRect.sizeDelta = new Vector2(200f, 50f);
        label = text.GetComponent<TextMeshProUGUI>();
        TMP_Text any = FindFirstObjectByType<TMP_Text>(FindObjectsInactive.Include);
        label.font = any != null ? any.font : TMP_Settings.defaultFontAsset;
        label.fontSize = 34f;
        label.alignment = TextAlignmentOptions.Center;
        label.color = Color.white;
        label.outlineWidth = 0.2f;
    }

    private void OnDestroy()
    {
        if (hud != null)
            Destroy(hud);
    }
}
