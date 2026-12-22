using System;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

// Клещ вцепился в голень робота: робот тормозит, не уклоняется,
// а этой ногой не бьёт. Сбросить Клеща — ударить другой ногой.
[RequireComponent(typeof(PlayerHealth))]
public class PlayerLegGrab : MonoBehaviour
{
    [Range(0f, 1f)][SerializeField] private float oneHeldSpeedFactor = 0.45f;
    [Range(0f, 1f)][SerializeField] private float bothHeldSpeedFactor = 0.2f;

    private PlayerHealth health;
    private Animator animator;
    private readonly Dictionary<BodyPart, Action> holders = new();

    private GameObject hud;
    private TMP_Text label;

    public bool AnyHeld => holders.Count > 0;

    public bool IsHeld(BodyPart leg) => holders.ContainsKey(leg);

    public float SpeedFactor =>
        holders.Count == 0 ? 1f : holders.Count == 1 ? oneHeldSpeedFactor : bothHeldSpeedFactor;

    private void Awake()
    {
        health = GetComponent<PlayerHealth>();
        animator = GetComponentInChildren<Animator>();
    }

    private void OnEnable()
    {
        health.PartLost += OnPartLost;
    }

    private void OnDisable()
    {
        health.PartLost -= OnPartLost;
        foreach (BodyPart leg in new List<BodyPart>(holders.Keys))
            Drop(leg);
    }

    // Голень, за которую держится Клещ.
    public Transform Shin(BodyPart leg)
    {
        if (animator == null || !animator.isHuman)
            return transform;
        return animator.GetBoneTransform(leg == BodyPart.LeftLeg
            ? HumanBodyBones.LeftLowerLeg : HumanBodyBones.RightLowerLeg) ?? transform;
    }

    // onDropped зовётся, если ногу потеряли или робот умер: Клещ сам отпадает.
    public bool TryLatch(BodyPart leg, Action onDropped)
    {
        if (health.IsDead || !health.HasPart(leg) || holders.ContainsKey(leg))
            return false;
        // Робота держит Сборщик или босс — за ноги не ухватиться.
        if (TryGetComponent(out PlayerGrab grab) && grab.IsGrabbed)
            return false;

        holders[leg] = onDropped;
        UpdateHud();
        return true;
    }

    public void Release(BodyPart leg)
    {
        if (holders.Remove(leg))
            UpdateHud();
    }

    // Все Клещи отпадают (робота схватили целиком).
    public void DropAll()
    {
        foreach (BodyPart leg in new List<BodyPart>(holders.Keys))
            Drop(leg);
    }

    private void Drop(BodyPart leg)
    {
        if (!holders.TryGetValue(leg, out Action dropped))
            return;
        holders.Remove(leg);
        UpdateHud();
        dropped?.Invoke();
    }

    private void OnPartLost(BodyPart part)
    {
        Drop(part);
    }

    private void Update()
    {
        if (holders.Count > 0 && health.IsDead)
        {
            foreach (BodyPart leg in new List<BodyPart>(holders.Keys))
                Drop(leg);
        }
        else if (hud != null && hud.activeSelf)
        {
            UpdateHud();
        }
    }

    private void UpdateHud()
    {
        bool show = holders.Count > 0;
        if (show && hud == null)
            BuildHud();
        if (hud == null)
            return;
        hud.SetActive(show);
        if (!show)
            return;

        string kick = GameControls.KeyName(GameAction.LegAttack);
        string side = GameControls.KeyName(GameAction.SwitchSide);
        bool both = holders.Count > 1;
        bool otherLeg = !both && health.HasPart(IsHeld(BodyPart.LeftLeg) ? BodyPart.RightLeg : BodyPart.LeftLeg);
        label.text = both || !otherLeg
            ? "Клещ на ноге!"
            : "Клещ на ноге! " + kick + " — удар другой ногой (" + side + " — сменить сторону)";
    }

    private void BuildHud()
    {
        hud = new GameObject("LegGrabHud", typeof(Canvas), typeof(CanvasScaler));
        var canvas = hud.GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        canvas.sortingOrder = 49;
        var scaler = hud.GetComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1920f, 1080f);
        scaler.matchWidthOrHeight = 0.5f;

        var text = new GameObject("Label", typeof(RectTransform), typeof(TextMeshProUGUI));
        var rect = text.GetComponent<RectTransform>();
        rect.SetParent(hud.transform, false);
        rect.anchorMin = rect.anchorMax = new Vector2(0.5f, 0.27f);
        rect.sizeDelta = new Vector2(1400f, 60f);
        label = text.GetComponent<TextMeshProUGUI>();
        TMP_Text any = FindFirstObjectByType<TMP_Text>(FindObjectsInactive.Include);
        label.font = any != null ? any.font : TMP_Settings.defaultFontAsset;
        label.fontSize = 34f;
        label.alignment = TextAlignmentOptions.Center;
        label.color = new Color(1f, 0.85f, 0.6f);
        label.outlineWidth = 0.2f;
    }

    private void OnDestroy()
    {
        if (hud != null)
            Destroy(hud);
    }
}
