using System.Collections;
using System.Collections.Generic;
using UnityEngine;

// Взрывная модификация: цвет нагрева и взрыв.
// Нагрев — это потерянная прочность конечности (PlayerHealth.GetHeat):
// удары врагов и зарядка греют её, ремонт остужает.
// Когда прочность кончается, модификация взрывается: урон всем врагам рядом,
// роботу — немного, и на время взрыва у него гиперброня.
[RequireComponent(typeof(PlayerHealth))]
public class ExplosiveMod : MonoBehaviour
{
    [Header("Взрыв")]
    [SerializeField] private float radius = 3.5f;
    [SerializeField] private float enemyDamage = 70f;
    [Tooltip("Урон корпусу самого робота.")]
    [SerializeField] private float selfDamage = 8f;
    [SerializeField] private float hyperArmorTime = 0.6f;
    [SerializeField] private LayerMask enemyLayers = ~0;

    [Header("Вспышка")]
    [SerializeField] private Color flashColor = new Color(1f, 0.55f, 0.2f);
    [SerializeField] private float flashIntensity = 12f;
    [SerializeField] private float flashRange = 9f;
    [SerializeField] private float flashTime = 0.4f;

    [Header("Цвет нагрева: железо → жёлтая → оранжевая → красная")]
    [SerializeField] private Color ironColor = new Color(0.78f, 0.79f, 0.8f);
    [SerializeField] private Color yellowColor = new Color(1f, 0.85f, 0.3f);
    [SerializeField] private Color orangeColor = new Color(1f, 0.5f, 0.1f);
    [SerializeField] private Color redColor = new Color(0.9f, 0.12f, 0.05f);
    [Tooltip("Свечение прорезей при полном нагреве.")]
    [SerializeField] private float ventGlow = 4f;

    private static readonly int BaseColorId = Shader.PropertyToID("_BaseColor");
    private static readonly int EmissionColorId = Shader.PropertyToID("_EmissionColor");

    private static readonly BodyPart[] Limbs =
        { BodyPart.LeftArm, BodyPart.RightArm, BodyPart.LeftLeg, BodyPart.RightLeg };

    private PlayerHealth health;
    private LimbModVisuals visuals;
    private MaterialPropertyBlock block;
    private readonly Dictionary<BodyPart, Renderer[]> limbRenderers = new();
    private readonly HashSet<BodyPart> tinted = new();

    private void Awake()
    {
        health = GetComponent<PlayerHealth>();
        visuals = GetComponent<LimbModVisuals>();
        block = new MaterialPropertyBlock();

        limbRenderers[BodyPart.LeftArm] = FindRenderers("Part_UpperArm_L", "Part_LowerArm_L");
        limbRenderers[BodyPart.RightArm] = FindRenderers("Part_UpperArm_R", "Part_LowerArm_R");
        limbRenderers[BodyPart.LeftLeg] = FindRenderers("Part_UpperLeg_L", "Part_LowerLeg_L");
        limbRenderers[BodyPart.RightLeg] = FindRenderers("Part_UpperLeg_R", "Part_LowerLeg_R");
    }

    private void OnEnable() => health.ModdedLimbLost += OnLimbLost;
    private void OnDisable() => health.ModdedLimbLost -= OnLimbLost;

    private Renderer[] FindRenderers(params string[] names)
    {
        var list = new List<Renderer>();
        foreach (Renderer r in GetComponentsInChildren<Renderer>(true))
        {
            if (System.Array.IndexOf(names, r.name) >= 0)
                list.Add(r);
        }
        return list.ToArray();
    }

    private void LateUpdate()
    {
        foreach (BodyPart part in Limbs)
        {
            bool explosive = health.HasPart(part) && health.GetMod(part) == LimbMod.Explosive;
            if (explosive)
            {
                ApplyHeat(part, health.GetHeat(part));
                tinted.Add(part);
            }
            else if (tinted.Remove(part))
            {
                ClearTint(part);
            }
        }
    }

    // Цвет металла по стадиям нагрева.
    public Color HeatColor(float heat)
    {
        if (heat < 0.25f)
            return ironColor;
        if (heat < 0.5f)
            return Color.Lerp(ironColor, yellowColor, (heat - 0.25f) / 0.25f);
        if (heat < 0.75f)
            return Color.Lerp(yellowColor, orangeColor, (heat - 0.5f) / 0.25f);
        return Color.Lerp(orangeColor, redColor, (heat - 0.75f) / 0.25f);
    }

    private void ApplyHeat(BodyPart part, float heat)
    {
        Color metal = HeatColor(heat);

        // Есть модель модификации — красим её материалы по именам.
        List<Renderer> model = visuals != null ? visuals.GetModRenderers(part) : null;
        if (model != null && model.Count > 0)
        {
            foreach (Renderer r in model)
                TintModel(r, metal, heat);
            return;
        }

        // Модели ещё нет — красим саму конечность робота.
        block.Clear();
        block.SetColor(BaseColorId, metal);
        foreach (Renderer r in limbRenderers[part])
            r.SetPropertyBlock(block);
    }

    private void TintModel(Renderer r, Color metal, float heat)
    {
        Material[] mats = r.sharedMaterials;
        for (int i = 0; i < mats.Length; i++)
        {
            if (mats[i] == null)
                continue;

            r.GetPropertyBlock(block, i);
            if (mats[i].name.StartsWith("EX_Metal"))
            {
                block.SetColor(BaseColorId, metal);
            }
            else if (mats[i].name.StartsWith("EX_Vents"))
            {
                // Жар в прорезях появляется с жёлтой стадии.
                float glow = Mathf.Clamp01((heat - 0.25f) / 0.75f) * ventGlow;
                block.SetColor(EmissionColorId, HeatColor(Mathf.Max(heat, 0.5f)) * glow);
            }
            r.SetPropertyBlock(block, i);
        }
    }

    private void ClearTint(BodyPart part)
    {
        foreach (Renderer r in limbRenderers[part])
            r.SetPropertyBlock(null);
    }

    private void OnLimbLost(BodyPart part, LimbMod mod)
    {
        if (mod == LimbMod.Explosive)
            Explode(part);
    }

    private void Explode(BodyPart part)
    {
        Vector3 center = transform.position + Vector3.up * 0.8f;

        health.GrantHyperArmor(hyperArmorTime);

        var hit = new HashSet<ZombieHealth>();
        foreach (Collider c in Physics.OverlapSphere(center, radius, enemyLayers, QueryTriggerInteraction.Collide))
        {
            ZombieHealth enemy = c.GetComponentInParent<ZombieHealth>();
            if (enemy == null || enemy.IsDead || !hit.Add(enemy))
                continue;

            enemy.TakeDamage(enemyDamage);
            if (!enemy.IsDead)
                enemy.ApplyKnockback(enemy.transform.position - transform.position);
        }

        health.TakeDamage(BodyPart.Torso, selfDamage);
        GameSounds.PlayAt(SoundType.Explosion, center);
        StartCoroutine(Flash(center));

        Debug.Log($"Взрывная модификация взорвалась ({part}): задето врагов {hit.Count}.");
    }

    private IEnumerator Flash(Vector3 position)
    {
        var go = new GameObject("ExplosionFlash");
        go.transform.position = position;
        Light light = go.AddComponent<Light>();
        light.type = LightType.Point;
        light.color = flashColor;
        light.range = flashRange;
        light.shadows = LightShadows.None;

        for (float t = 0f; t < flashTime; t += Time.deltaTime)
        {
            light.intensity = flashIntensity * (1f - t / flashTime);
            yield return null;
        }

        Destroy(go);
    }

    private void OnDrawGizmosSelected()
    {
        Gizmos.color = new Color(1f, 0.5f, 0.1f, 0.6f);
        Gizmos.DrawWireSphere(transform.position + Vector3.up * 0.8f, radius);
    }
}
