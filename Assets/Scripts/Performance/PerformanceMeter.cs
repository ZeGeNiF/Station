using System;
using System.IO;
using System.Text;
using TMPro;
using Unity.Profiling;
using UnityEngine;
using UnityEngine.Profiling;

// Замеряет производительность сцены: ждёт, пока игра разогреется,
// собирает данные за заданное время и показывает итог на экране.
// Ключи запуска сборки: -measure <файл> — записать итог и закрыть игру,
// -capture <файл> — записать данные для окна Profiler.
public class PerformanceMeter : MonoBehaviour
{
    [SerializeField] private TMP_Text screenText;
    [SerializeField] private float warmUpTime = 8f;
    [SerializeField] private float measureTime = 30f;
    [Tooltip("Частота кадров, для которой считается бюджет кадра.")]
    [SerializeField] private float targetFps = 60f;

    private readonly float[] frames = new float[60000];
    private readonly FrameTiming[] timings = new FrameTiming[1];

    private ProfilerRecorder drawCalls;
    private ProfilerRecorder setPassCalls;
    private ProfilerRecorder triangles;
    private ProfilerRecorder garbage;
    private ProfilerRecorder objects;
    private ProfilerRecorder usedMemory;
    private ProfilerRecorder textureMemory;

    private int frameCount;
    private int timingCount;
    private double mainThreadSum;
    private double renderThreadSum;
    private double gpuSum;
    private double drawSum;
    private double setPassSum;
    private double triangleSum;
    private double garbageSum;
    private float startTime;
    private int collectionsAtStart;
    private bool finished;

    private void OnEnable()
    {
        QualitySettings.vSyncCount = 0;
        Application.targetFrameRate = -1;

        drawCalls = Record(ProfilerCategory.Render, "Draw Calls Count");
        setPassCalls = Record(ProfilerCategory.Render, "SetPass Calls Count");
        triangles = Record(ProfilerCategory.Render, "Triangles Count");
        garbage = Record(ProfilerCategory.Memory, "GC Allocated In Frame");
        objects = Record(ProfilerCategory.Memory, "Game Object Count");
        usedMemory = Record(ProfilerCategory.Memory, "Total Used Memory");
        textureMemory = Record(ProfilerCategory.Memory, "Texture Memory");

        startTime = Time.realtimeSinceStartup;
        screenText.text = "Разогрев...";
    }

    private void OnDisable()
    {
        drawCalls.Dispose();
        setPassCalls.Dispose();
        triangles.Dispose();
        garbage.Dispose();
        objects.Dispose();
        usedMemory.Dispose();
        textureMemory.Dispose();
    }

    private void Update()
    {
        float time = Time.realtimeSinceStartup - startTime - warmUpTime;

        if (finished || time < 0f)
            return;

        if (frameCount == 0)
        {
            collectionsAtStart = GC.CollectionCount(0);
            screenText.text = "Идёт замер...";
            StartCapture();
        }

        if (time < measureTime && frameCount < frames.Length)
            AddFrame();
        else
            Finish();
    }

    private static ProfilerRecorder Record(ProfilerCategory category, string name)
    {
        return ProfilerRecorder.StartNew(category, name);
    }

    private void AddFrame()
    {
        frames[frameCount++] = Time.unscaledDeltaTime * 1000f;

        drawSum += drawCalls.LastValue;
        setPassSum += setPassCalls.LastValue;
        triangleSum += triangles.LastValue;
        garbageSum += garbage.LastValue;

        FrameTimingManager.CaptureFrameTimings();

        if (FrameTimingManager.GetLatestTimings(1, timings) == 0)
            return;

        timingCount++;
        mainThreadSum += timings[0].cpuMainThreadFrameTime;
        renderThreadSum += timings[0].cpuRenderThreadFrameTime;
        gpuSum += timings[0].gpuFrameTime;
    }

    private void Finish()
    {
        finished = true;

        string report = BuildReport();
        screenText.text = report;

        Profiler.enabled = false;

        string file = GetArgument("-measure");

        if (file != null)
        {
            File.WriteAllText(file, report);
            Application.Quit();
        }
    }

    private static void StartCapture()
    {
        string file = GetArgument("-capture");

        if (file == null)
            return;

        Profiler.logFile = file;
        Profiler.enableBinaryLog = true;
        Profiler.enabled = true;
    }

    private static string GetArgument(string key)
    {
        string[] arguments = Environment.GetCommandLineArgs();
        int index = Array.IndexOf(arguments, key);

        return index >= 0 && index + 1 < arguments.Length
            ? arguments[index + 1] : null;
    }

    private string BuildReport()
    {
        double total = 0;

        for (int i = 0; i < frameCount; i++)
            total += frames[i];

        double average = total / frameCount;
        double budget = 1000.0 / targetFps;
        int timed = Mathf.Max(timingCount, 1);

        Array.Sort(frames, 0, frameCount);
        float slow = frames[Mathf.FloorToInt((frameCount - 1) * 0.99f)];

        StringBuilder text = new StringBuilder();
        text.AppendLine($"FPS: {1000.0 / average:F1}");
        text.AppendLine($"Кадр: {average:F2} мс (бюджет {budget:F2} мс)");
        text.AppendLine($"99 % кадров быстрее: {slow:F2} мс");
        text.AppendLine($"Основной поток: {mainThreadSum / timed:F2} мс");
        text.AppendLine($"Поток отрисовки: {renderThreadSum / timed:F2} мс");
        text.AppendLine($"Видеокарта: {gpuSum / timed:F2} мс");
        text.AppendLine($"Вызовы отрисовки: {drawSum / frameCount:F0}");
        text.AppendLine($"SetPass: {setPassSum / frameCount:F0}");
        text.AppendLine($"Треугольники: {triangleSum / frameCount / 1000.0:F0} тыс.");
        text.AppendLine($"Мусор за кадр: {garbageSum / frameCount / 1024.0:F1} КБ");
        text.AppendLine($"Сборок мусора: {GC.CollectionCount(0) - collectionsAtStart}");
        text.AppendLine($"Память: {usedMemory.LastValue / 1048576.0:F0} МБ");
        text.AppendLine($"Текстуры: {textureMemory.LastValue / 1048576.0:F0} МБ");
        text.Append($"Объектов: {objects.LastValue}");

        return text.ToString();
    }
}
