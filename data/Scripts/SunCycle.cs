using System;
using Unravel.Core;

/// <summary>
/// Moves the sun (the directional light on this entity) through the day: T starts or stops the day passing, 6 lowers it
/// to the evening and back, R brings the authored sun back. Global illumination follows, so the valley's bounce light
/// and shadows change with it.
/// </summary>
[ScriptSourceFile]
public class SunCycle : ScriptComponent
{
    /// <summary>The authored sun's height above the horizon, in degrees.</summary>
    public float elevation = 34.0f;

    /// <summary>The authored sun's yaw (the rotation's Y angle), in degrees.</summary>
    public float yaw = 208.0f;

    /// <summary>The lowest the sun goes while the day passes, in degrees.</summary>
    public float minElevation = 6.0f;

    /// <summary>The highest the sun goes while the day passes, in degrees.</summary>
    public float maxElevation = 58.0f;

    /// <summary>How fast the day passes, in degrees of yaw per second.</summary>
    public float degreesPerSecond = 8.0f;

    /// <summary>
    /// The sun's elevation in the evening, in degrees: low enough for the peaks' shadows to reach across the valley
    /// floor, high enough to leave the meadow in the sun.
    /// </summary>
    public float eveningElevation = 23.0f;

    /// <summary>Whether the day is passing.</summary>
    public bool isPassing { get; private set; }

    /// <summary>Whether the evening sun is up.</summary>
    public bool isEvening { get; private set; }

    private const float ROLL = 180.0f;
    private float passingYaw;

    public override void OnStart()
    {
        passingYaw = yaw;
        ApplySun(elevation, yaw);
    }

    public override void OnUpdate()
    {
        if(Input.IsPressed(KeyCode.T))
        {
            Toggle();
        }
        if(Input.IsPressed(KeyCode.R))
        {
            Reset();
        }
        if(Input.IsPressed(KeyCode.Digit6) || Input.IsPressed(KeyCode.KpDigit6))
        {
            ToggleEvening();
        }
        if(!isPassing)
        {
            return;
        }
        passingYaw += degreesPerSecond * Time.deltaTime;
        float noon = 0.5f + 0.5f * Mathf.Cos((passingYaw - yaw) * Mathf.Deg2Rad);
        ApplySun(Mathf.Lerp(minElevation, maxElevation, noon), passingYaw);
    }

    /// <summary>Starts or stops the day passing.</summary>
    public void Toggle()
    {
        isPassing = !isPassing;
        isEvening = false;
    }

    /// <summary>
    /// Lowers the sun to the evening along its authored yaw, where the peaks' shadows reach across the valley, or brings
    /// the authored sun back from there.
    /// </summary>
    public void ToggleEvening()
    {
        if(isEvening)
        {
            Reset();
            return;
        }
        isPassing = false;
        isEvening = true;
        passingYaw = yaw;
        ApplySun(eveningElevation, yaw);
    }

    /// <summary>Stops the day and brings the authored sun back.</summary>
    public void Reset()
    {
        isPassing = false;
        isEvening = false;
        passingYaw = yaw;
        ApplySun(elevation, yaw);
    }

    /// <summary>
    /// The [-(180 - elevation), yaw, 180] Euler family keeps the light pointing down at the given elevation while the yaw
    /// alone steers the azimuth.
    /// </summary>
    private void ApplySun(float elevationDegrees, float yawDegrees)
    {
        transform.eulerAngles = new Vector3(-(180.0f - elevationDegrees), yawDegrees, ROLL);
    }
}
