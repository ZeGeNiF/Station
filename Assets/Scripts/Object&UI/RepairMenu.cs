using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UI;

// Меню ремонта на H: игра встаёт на паузу, в центре экрана — части робота
// в зелёных скруглённых квадратах, расставленные как на HUD.
// Выбор мышью, WASD или стрелками; выбранная часть немного увеличивается.
// Enter, Space или ЛКМ — починить выбранную часть до полного здоровья,
// H, Esc или ПКМ — закрыть без ремонта.
[RequireComponent(typeof(PlayerHealth))]
public class RepairMenu : MonoBehaviour
{
    public static bool IsOpen { get; private set; }

    [Header("Вид")]
    [SerializeField] private Color tileColor = new Color(0.16f, 0.62f, 0.32f, 0.9f);
    [SerializeField] private Color tileFullColor = new Color(0.12f, 0.35f, 0.2f, 0.75f);
    [SerializeField] private Color tileLostColor = new Color(0.18f, 0.18f, 0.18f, 0.75f);
    [SerializeField] private Color selectedOutline = new Color(0.75f, 1f, 0.8f, 1f);
    [SerializeField] private float selectedScale = 1.15f;

    [Header("Время")]
    [SerializeField] private float fadeInTime = 0.08f;
    [SerializeField] private float fadeOutTime = 0.12f;

    private class Tile
    {
        public BodyPart part;
        public RectTransform rect;
        public Image background;
        public Outline outline;
        public Image icon;
        public TMP_Text label;
    }

    // Расстановка как на HUD: робот смотрит на игрока,
    // поэтому его правая рука и нога слева на экране.
    private static readonly (BodyPart part, Vector2 pos, Vector2 size)[] Layout =
    {
        (BodyPart.Head,     new Vector2(0f, 215f),     new Vector2(110f, 110f)),
        (BodyPart.RightArm, new Vector2(-160f, 40f),   new Vector2(110f, 200f)),
        (BodyPart.Torso,    new Vector2(0f, 40f),      new Vector2(150f, 200f)),
        (BodyPart.LeftArm,  new Vector2(160f, 40f),    new Vector2(110f, 200f)),
        (BodyPart.RightLeg, new Vector2(-65f, -190f),  new Vector2(110f, 220f)),
        (BodyPart.LeftLeg,  new Vector2(65f, -190f),   new Vector2(110f, 220f)),
    };

    private static readonly Dictionary<BodyPart, string> PartNames = new()
    {
        { BodyPart.Head, "Голова" },
        { BodyPart.Torso, "Торс" },
        { BodyPart.LeftArm, "Левая рука" },
        { BodyPart.RightArm, "Правая рука" },
        { BodyPart.LeftLeg, "Левая нога" },
        { BodyPart.RightLeg, "Правая нога" },
    };

    private PlayerHealth health;
    private MedkitInventory medkits;

    private GameObject root;
    private CanvasGroup group;
    private TMP_Text title;
    private readonly List<Tile> tiles = new();
    private Tile selected;

    private bool closing;
    private float fadeStart;
    private Vector2 lastMouse;

    private void Awake()
    {
        health = GetComponent<PlayerHealth>();
        medkits = GetComponent<MedkitInventory>();
    }

    private void Start()
    {
        BuildUI();
        root.SetActive(false);
    }

    private void OnDestroy()
    {
        if (root != null)
            Destroy(root);

        if (IsOpen)
        {
            IsOpen = false;
            Time.timeScale = 1f;
        }
    }

    // Открыть меню. Не открывается на паузе, без ремнаборов
    // и когда чинить нечего.
    public bool TryOpen()
    {
        if (IsOpen || Time.timeScale == 0f || health.IsDead)
            return false;

        if (medkits != null && medkits.Count <= 0)
        {
            Debug.Log("Нет ремонтных наборов.");
            return false;
        }

        if (!health.HasDamage)
        {
            Debug.Log("Чинить нечего: все части целы.");
            return false;
        }

        IsOpen = true;
        closing = false;
        fadeStart = Time.unscaledTime;
        group.alpha = 0f;
        root.SetActive(true);
        Time.timeScale = 0f;

        RefreshTiles();
        Select(MostDamaged());
        lastMouse = Mouse.current != null ? Mouse.current.position.ReadValue() : Vector2.zero;

        return true;
    }

    private void Update()
    {
        if (!IsOpen)
            return;

        if (closing)
        {
            float t = (Time.unscaledTime - fadeStart) / fadeOutTime;
            group.alpha = 1f - t;

            if (t >= 1f)
                FinishClose();
            return;
        }

        group.alpha = Mathf.Clamp01((Time.unscaledTime - fadeStart) / fadeInTime);

        HandleKeyboard();
        HandleMouse();
        AnimateTiles();
    }

    private void HandleKeyboard()
    {
        Keyboard k = Keyboard.current;
        if (k == null)
            return;

        // Кадр открытия: та же H не должна сразу закрыть меню.
        if (Time.unscaledTime - fadeStart < 0.05f)
            return;

        if (GameControls.Pressed(GameAction.RepairMenu) || k.escapeKey.wasPressedThisFrame)
        {
            Close();
            return;
        }

        if (k.enterKey.wasPressedThisFrame || k.numpadEnterKey.wasPressedThisFrame ||
            k.spaceKey.wasPressedThisFrame)
        {
            Confirm();
            return;
        }

        if (k.wKey.wasPressedThisFrame || k.upArrowKey.wasPressedThisFrame)
            Move(Vector2.up);
        else if (k.sKey.wasPressedThisFrame || k.downArrowKey.wasPressedThisFrame)
            Move(Vector2.down);
        else if (k.aKey.wasPressedThisFrame || k.leftArrowKey.wasPressedThisFrame)
            Move(Vector2.left);
        else if (k.dKey.wasPressedThisFrame || k.rightArrowKey.wasPressedThisFrame)
            Move(Vector2.right);
    }

    private void HandleMouse()
    {
        Mouse mouse = Mouse.current;
        if (mouse == null)
            return;

        Vector2 position = mouse.position.ReadValue();
        Tile hovered = TileAt(position);

        // Наведение выбирает часть только когда мышь двигали,
        // иначе она мешала бы выбору с клавиатуры.
        if ((position - lastMouse).sqrMagnitude > 1f && hovered != null)
            Select(hovered);
        lastMouse = position;

        if (mouse.rightButton.wasPressedThisFrame)
        {
            Close();
            return;
        }

        if (mouse.leftButton.wasPressedThisFrame && hovered != null)
        {
            Select(hovered);
            Confirm();
        }
    }

    private Tile TileAt(Vector2 screenPosition)
    {
        foreach (Tile tile in tiles)
        {
            if (RectTransformUtility.RectangleContainsScreenPoint(tile.rect, screenPosition, null))
                return tile;
        }
        return null;
    }

    // Переход к ближайшей части в нужную сторону.
    private void Move(Vector2 direction)
    {
        Tile best = null;
        float bestScore = float.MaxValue;
        Vector2 from = selected.rect.anchoredPosition;

        foreach (Tile tile in tiles)
        {
            if (tile == selected)
                continue;

            Vector2 delta = tile.rect.anchoredPosition - from;
            float along = Vector2.Dot(delta, direction);
            if (along <= 1f)
                continue;

            float across = Mathf.Abs(Vector2.Dot(delta, new Vector2(direction.y, -direction.x)));
            float score = along + across * 2f;

            if (score < bestScore)
            {
                bestScore = score;
                best = tile;
            }
        }

        if (best != null)
            Select(best);
    }

    private void Select(Tile tile)
    {
        selected = tile;

        foreach (Tile t in tiles)
            t.outline.enabled = t == selected;

        UpdateTitle();
    }

    private bool CanRepair(BodyPart part) =>
        health.HasPart(part) && health.GetHealth(part) < PlayerHealth.MaxPartHealth;

    private void Confirm()
    {
        if (selected == null || !CanRepair(selected.part))
            return;

        if (medkits != null && !medkits.UseOne())
            return;

        health.HealPart(selected.part);
        GameSounds.Play(SoundType.Repair);
        RefreshTiles();
        Close();
    }

    private void Close()
    {
        if (closing)
            return;

        closing = true;
        fadeStart = Time.unscaledTime;
    }

    private void FinishClose()
    {
        root.SetActive(false);
        IsOpen = false;
        closing = false;
        Time.timeScale = 1f;
    }

    private Tile MostDamaged()
    {
        Tile best = null;
        float lowest = float.MaxValue;

        foreach (Tile tile in tiles)
        {
            if (!CanRepair(tile.part))
                continue;

            float h = health.GetHealth(tile.part);
            if (h < lowest)
            {
                lowest = h;
                best = tile;
            }
        }

        return best ?? tiles.Find(t => t.part == BodyPart.Torso);
    }

    private void AnimateTiles()
    {
        float step = 1f - Mathf.Exp(-18f * Time.unscaledDeltaTime);

        foreach (Tile tile in tiles)
        {
            float target = tile == selected ? selectedScale : 1f;
            float scale = Mathf.Lerp(tile.icon.rectTransform.localScale.x, target, step);
            tile.icon.rectTransform.localScale = Vector3.one * scale;
        }
    }

    private void RefreshTiles()
    {
        foreach (Tile tile in tiles)
        {
            BodyPart part = tile.part;
            bool has = health.HasPart(part);
            float h = health.GetHealth(part);

            tile.icon.sprite = health.GetPartSprite(part);
            tile.icon.enabled = tile.icon.sprite != null;
            tile.icon.color = health.GetPartColor(part, 1f);

            if (!has)
            {
                tile.background.color = tileLostColor;
                tile.label.text = PartNames[part] + "\n<color=#999>потеряна</color>";
            }
            else if (h >= PlayerHealth.MaxPartHealth)
            {
                tile.background.color = tileFullColor;
                tile.label.text = PartNames[part] + "\n<color=#9c9>цела</color>";
            }
            else
            {
                tile.background.color = tileColor;
                tile.label.text = PartNames[part] + "\n" + Mathf.CeilToInt(h) + "%";
            }
        }

        UpdateTitle();
    }

    private void UpdateTitle()
    {
        if (title == null)
            return;

        int count = medkits != null ? medkits.Count : 0;
        string state = "";

        if (selected != null && !health.HasPart(selected.part))
            state = "  <color=#aaa>(потерянную часть набор не вернёт)</color>";
        else if (selected != null && !CanRepair(selected.part))
            state = "  <color=#aaa>(уже цела)</color>";

        title.text = "Ремонт — наборов: " + count + state;
    }

    // ---------- Построение интерфейса ----------

    private void BuildUI()
    {
        root = new GameObject("RepairMenu");
        Canvas canvas = root.AddComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        canvas.sortingOrder = 20;

        CanvasScaler scaler = root.AddComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1920f, 1080f);
        scaler.matchWidthOrHeight = 0.5f;

        group = root.AddComponent<CanvasGroup>();

        TMP_FontAsset font = FindFont();

        Image dim = CreateImage("Dim", root.transform, null);
        Stretch(dim.rectTransform);
        dim.color = new Color(0f, 0f, 0f, 0.6f);

        RectTransform panel = new GameObject("Panel", typeof(RectTransform)).GetComponent<RectTransform>();
        panel.SetParent(root.transform, false);
        panel.sizeDelta = new Vector2(600f, 700f);

        Sprite rounded = CreateRoundedSprite();

        foreach (var (part, pos, size) in Layout)
        {
            Tile tile = new Tile { part = part };

            tile.background = CreateImage(part + "Tile", panel, rounded);
            tile.background.type = Image.Type.Sliced;
            tile.rect = tile.background.rectTransform;
            tile.rect.anchoredPosition = pos;
            tile.rect.sizeDelta = size;

            tile.outline = tile.background.gameObject.AddComponent<Outline>();
            tile.outline.effectColor = selectedOutline;
            tile.outline.effectDistance = new Vector2(3f, -3f);
            tile.outline.enabled = false;

            tile.icon = CreateImage("Icon", tile.rect, null);
            tile.icon.preserveAspect = true;
            RectTransform iconRect = tile.icon.rectTransform;
            iconRect.anchorMin = new Vector2(0.15f, 0.22f);
            iconRect.anchorMax = new Vector2(0.85f, 0.9f);
            iconRect.offsetMin = Vector2.zero;
            iconRect.offsetMax = Vector2.zero;

            tile.label = CreateText("Label", tile.rect, font, 17f);
            RectTransform labelRect = tile.label.rectTransform;
            labelRect.anchorMin = new Vector2(0f, 0f);
            labelRect.anchorMax = new Vector2(1f, 0.22f);
            labelRect.offsetMin = new Vector2(2f, 2f);
            labelRect.offsetMax = new Vector2(-2f, 0f);

            tiles.Add(tile);
        }

        title = CreateText("Title", panel, font, 30f);
        title.rectTransform.anchoredPosition = new Vector2(0f, 330f);
        title.rectTransform.sizeDelta = new Vector2(1200f, 50f);

        TMP_Text hint = CreateText("Hint", panel, font, 20f);
        hint.rectTransform.anchoredPosition = new Vector2(0f, -340f);
        hint.rectTransform.sizeDelta = new Vector2(1200f, 40f);
        hint.color = new Color(1f, 1f, 1f, 0.75f);
        UpdateHint(hint);
        GameControls.Changed += () => { if (hint != null) UpdateHint(hint); };
    }

    private static void UpdateHint(TMP_Text hint)
    {
        hint.text = "WASD / стрелки / мышь — выбор     Enter / Space / ЛКМ — починить     " +
            GameControls.KeyName(GameAction.RepairMenu) + " / Esc — закрыть";
    }

    private TMP_FontAsset FindFont()
    {
        TMP_Text any = FindFirstObjectByType<TMP_Text>(FindObjectsInactive.Include);
        return any != null ? any.font : TMP_Settings.defaultFontAsset;
    }

    private static Image CreateImage(string name, Transform parent, Sprite sprite)
    {
        GameObject go = new GameObject(name, typeof(RectTransform));
        go.transform.SetParent(parent, false);
        Image image = go.AddComponent<Image>();
        image.sprite = sprite;
        image.raycastTarget = false;
        return image;
    }

    private static TMP_Text CreateText(string name, Transform parent, TMP_FontAsset font, float size)
    {
        GameObject go = new GameObject(name, typeof(RectTransform));
        go.transform.SetParent(parent, false);
        TextMeshProUGUI text = go.AddComponent<TextMeshProUGUI>();
        if (font != null)
            text.font = font;
        text.fontSize = size;
        text.alignment = TextAlignmentOptions.Center;
        text.raycastTarget = false;
        text.textWrappingMode = TextWrappingModes.NoWrap;
        return text;
    }

    private static void Stretch(RectTransform rect)
    {
        rect.anchorMin = Vector2.zero;
        rect.anchorMax = Vector2.one;
        rect.offsetMin = Vector2.zero;
        rect.offsetMax = Vector2.zero;
    }

    // Белый квадрат со скруглёнными углами, растягивается без искажения углов.
    private static Sprite CreateRoundedSprite()
    {
        const int size = 64;
        const float radius = 16f;

        Texture2D texture = new Texture2D(size, size, TextureFormat.RGBA32, false)
        {
            name = "RepairTile",
            filterMode = FilterMode.Bilinear,
            wrapMode = TextureWrapMode.Clamp
        };

        Color[] pixels = new Color[size * size];
        for (int y = 0; y < size; y++)
        {
            for (int x = 0; x < size; x++)
            {
                float dx = Mathf.Max(radius - (x + 0.5f), (x + 0.5f) - (size - radius), 0f);
                float dy = Mathf.Max(radius - (y + 0.5f), (y + 0.5f) - (size - radius), 0f);
                float distance = Mathf.Sqrt(dx * dx + dy * dy);
                float alpha = Mathf.Clamp01(radius - distance + 0.5f);
                pixels[y * size + x] = new Color(1f, 1f, 1f, alpha);
            }
        }

        texture.SetPixels(pixels);
        texture.Apply();

        return Sprite.Create(texture, new Rect(0, 0, size, size), new Vector2(0.5f, 0.5f),
            100f, 0, SpriteMeshType.FullRect, new Vector4(radius, radius, radius, radius));
    }
}
