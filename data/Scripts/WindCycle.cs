using Unravel.Core;

/// <summary>
/// Steps the scene's wind through calm, a breeze and a storm (key 5, the Wind button). The grass, the ferns and the trees
/// sway with it, and the clouds drift the way it blows.
/// </summary>
[ScriptSourceFile]
public class WindCycle : ScriptComponent
{
    private static readonly string[] NAMES = { "Calm", "Breeze", "Storm" };
    private static readonly float[] SPEEDS = { 0.0f, 5.0f, 14.0f };
    private static readonly float[] GUSTS = { 0.0f, 0.6f, 0.9f };

    private WindComponent wind;
    private int step = 1;

    /// <summary>The name of the wind blowing now.</summary>
    public string stepName => NAMES[step];

    public override void OnStart()
    {
        wind = owner.GetComponent<WindComponent>();
        if(wind == null)
        {
            Log.Warning("WindCycle: the entity has no Wind component.");
            return;
        }
        // The step nearest the wind the scene starts with.
        float nearest = float.MaxValue;
        for(int i = 0; i < SPEEDS.Length; ++i)
        {
            float off = Mathf.Abs(wind.speed - SPEEDS[i]);
            if(off < nearest)
            {
                nearest = off;
                step = i;
            }
        }
    }

    public override void OnUpdate()
    {
        if(Input.IsPressed(KeyCode.Digit5) || Input.IsPressed(KeyCode.KpDigit5))
        {
            Next();
        }
    }

    /// <summary>Moves the wind on to its next step: calm, a breeze, a storm, then calm again.</summary>
    public void Next()
    {
        if(wind == null)
        {
            return;
        }
        step = (step + 1) % NAMES.Length;
        wind.speed = SPEEDS[step];
        wind.gustStrength = GUSTS[step];
    }
}
