using System;
using System.Collections.Generic;
using System.Globalization;
using Unravel.Core;

/// <summary>
/// The benchmark: one loop of the camera's tour from its first viewpoint, recording every frame's time, then the
/// average frame rate, the 1% low (the frame rate of the slowest one in a hundred frames), the slowest frame and the
/// frame count, shown on the HUD and written to the log. B starts it; any mode key stops it.
/// </summary>
[ScriptSourceFile]
public class ValleyBenchmark : ScriptComponent
{
    /// <summary>The camera whose tour the benchmark flies.</summary>
    public Entity cameraEntity;

    /// <summary>Seconds the scene settles at the first viewpoint before the measurement starts.</summary>
    public float warmUpSeconds = 3.0f;

    /// <summary>Whether a benchmark runs.</summary>
    public bool isRunning { get; private set; }

    /// <summary>The last result, or what the benchmark is doing; empty before the first run.</summary>
    public string summary { get; private set; } = "";

    private readonly List<float> frameSeconds = new List<float>(8192);
    private float warmUpLeft;
    private ValleyCamera camera;

    public override void OnStart()
    {
        camera = cameraEntity.IsValid() ? cameraEntity.GetComponent<ValleyCamera>() : null;
    }

    public override void OnUpdate()
    {
        if(Input.IsPressed(KeyCode.B))
        {
            Begin();
        }
        if(!isRunning || camera == null)
        {
            return;
        }
        if(camera.mode != ValleyCamera.Mode.Tour)
        {
            isRunning = false;
            summary = "Benchmark stopped.";
            return;
        }
        if(warmUpLeft > 0.0f)
        {
            warmUpLeft -= Time.unscaledDeltaTime;
            if(warmUpLeft <= 0.0f)
            {
                // The tour starts over, so the measured loop is the same every run.
                camera.StartTour();
                frameSeconds.Clear();
            }
            return;
        }
        frameSeconds.Add(Time.unscaledDeltaTime);
        summary = string.Format(CultureInfo.InvariantCulture, "Benchmark running: {0} frames.", frameSeconds.Count);
        if(camera.hasFinishedLoop)
        {
            Finish();
        }
    }

    /// <summary>Starts a run from the tour's first viewpoint.</summary>
    public void Begin()
    {
        if(camera == null)
        {
            return;
        }
        camera.StartTour();
        warmUpLeft = Mathf.Max(warmUpSeconds, 0.1f);
        isRunning = true;
        summary = "Benchmark warming up.";
    }

    private void Finish()
    {
        isRunning = false;
        if(frameSeconds.Count == 0)
        {
            summary = "Benchmark measured no frames.";
            return;
        }
        float total = 0.0f;
        foreach(float seconds in frameSeconds)
        {
            total += seconds;
        }
        var sorted = new List<float>(frameSeconds);
        sorted.Sort();
        float slowest = sorted[sorted.Count - 1];
        // The 1% low: the frame time 99% of the frames are faster than.
        float percentile = sorted[Math.Min(sorted.Count - 1, (int)(sorted.Count * 0.99f))];
        float average = total / frameSeconds.Count;
        summary = string.Format(CultureInfo.InvariantCulture,
                                "Benchmark: {0:0.0} fps on average ({1:0.00} ms), 1% low {2:0.0} fps, slowest frame {3:0.0} ms, {4} frames.",
                                1.0f / average, average * 1000.0f, 1.0f / percentile, slowest * 1000.0f, frameSeconds.Count);
        Log.Info(summary);
    }
}
