using System;
using System.Globalization;
using Unravel.Core;

/// <summary>
/// The HUD: the camera's mode and what the walker stands on, the frame rate, the benchmark's result, and buttons for
/// the modes, the next viewpoint, the day, the evening, rolling balls, the wind and the benchmark (the controls on phones
/// and in the browser).
/// </summary>
[ScriptSourceFile]
public class ValleyHud : ScriptComponent
{
    /// <summary>The entity with the HUD's UI Document.</summary>
    public Entity hudEntity;

    /// <summary>The camera the HUD shows and steers.</summary>
    public Entity cameraEntity;

    /// <summary>The sun the Day and Evening buttons move.</summary>
    public Entity sunEntity;

    /// <summary>The scene's wind, which the Wind button steps through calm, a breeze and a storm.</summary>
    public Entity windEntity;

    private ValleyCamera camera;
    private ValleyBenchmark benchmark;
    private SunCycle sun;
    private ValleyBalls balls;
    private WindCycle wind;
    private UIElement modeElement;
    private UIElement groundElement;
    private UIElement fpsElement;
    private UIElement resultElement;
    private UIElement dayElement;
    private UIElement eveningElement;
    private UIElement windElement;
    private float smoothedSeconds = 1.0f / 60.0f;
    private float refreshLeft;

    public override void OnStart()
    {
        camera = cameraEntity.IsValid() ? cameraEntity.GetComponent<ValleyCamera>() : null;
        benchmark = cameraEntity.IsValid() ? cameraEntity.GetComponent<ValleyBenchmark>() : null;
        sun = sunEntity.IsValid() ? sunEntity.GetComponent<SunCycle>() : null;
        balls = cameraEntity.IsValid() ? cameraEntity.GetComponent<ValleyBalls>() : null;
        wind = windEntity.IsValid() ? windEntity.GetComponent<WindCycle>() : null;
        var component = hudEntity.IsValid() ? hudEntity.GetComponent<UIDocumentComponent>() : null;
        UIDocument document = component != null ? component.GetDocument() : null;
        if(document == null)
        {
            Log.Warning("ValleyHud: the HUD entity has no UI document.");
            return;
        }
        modeElement = document.GetElementById("mode");
        groundElement = document.GetElementById("ground");
        fpsElement = document.GetElementById("fps");
        resultElement = document.GetElementById("result");
        dayElement = document.GetElementById("day");
        eveningElement = document.GetElementById("evening");
        windElement = document.GetElementById("wind");
        Connect(document, "tour", () => camera?.StartTour());
        Connect(document, "fly", () => camera?.SetMode(ValleyCamera.Mode.Fly));
        Connect(document, "walk", () => camera?.SetMode(ValleyCamera.Mode.Walk));
        Connect(document, "next", () => camera?.NextViewpoint());
        Connect(document, "day", () => sun?.Toggle());
        Connect(document, "evening", () => sun?.ToggleEvening());
        Connect(document, "balls", () => balls?.Roll());
        Connect(document, "wind", () => wind?.Next());
        Connect(document, "benchmark", () => benchmark?.Begin());
    }

    public override void OnUpdate()
    {
        smoothedSeconds = Mathf.Lerp(smoothedSeconds, Mathf.Max(Time.unscaledDeltaTime, 0.0001f), 0.05f);
        refreshLeft -= Time.unscaledDeltaTime;
        if(refreshLeft > 0.0f)
        {
            return;
        }
        // Four times a second: the text stays readable and the layout is not rebuilt every frame.
        refreshLeft = 0.25f;
        if(modeElement != null && camera != null)
        {
            modeElement.InnerRml = DescribeMode();
        }
        if(groundElement != null && camera != null)
        {
            groundElement.InnerRml = camera.mode == ValleyCamera.Mode.Walk && camera.ground.Length > 0 ? "On " + camera.ground : "";
        }
        if(fpsElement != null)
        {
            fpsElement.InnerRml = string.Format(CultureInfo.InvariantCulture, "{0:0} fps &#183; {1:0.0} ms", 1.0f / smoothedSeconds,
                                                smoothedSeconds * 1000.0f);
        }
        if(resultElement != null && benchmark != null)
        {
            resultElement.InnerRml = benchmark.summary;
        }
        if(dayElement != null && sun != null)
        {
            dayElement.InnerRml = sun.isPassing ? "Stop Day" : "Pass Day";
        }
        if(eveningElement != null && sun != null)
        {
            eveningElement.InnerRml = sun.isEvening ? "Sun Back" : "Evening";
        }
        if(windElement != null && wind != null)
        {
            windElement.InnerRml = "Wind: " + wind.stepName;
        }
    }

    private string DescribeMode()
    {
        switch(camera.mode)
        {
            case ValleyCamera.Mode.Fly:
                return "Flying &#183; right mouse looks, WASD moves, Q / E sink and rise, Shift hurries";
            case ValleyCamera.Mode.Walk:
                return "Walking &#183; right mouse looks, WASD walks, Shift runs &#183; the grass parts at your feet";
            default:
                return "Touring the valley";
        }
    }

    private static void Connect(UIDocument document, string id, Action action)
    {
        UIElement element = document.GetElementById(id);
        if(element != null)
        {
            element.RegisterCallback<UIPointerEvent>("click", evt => action());
        }
    }
}
