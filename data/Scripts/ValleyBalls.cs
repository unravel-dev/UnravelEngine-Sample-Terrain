using Unravel.Core;

/// <summary>
/// Rolls balls into the valley where the camera looks (key 4, the Roll Balls button). They lay the grass and ferns over
/// as they pass and the plants stand up again behind them, they bounce off the trees' trunks and the rocks, and they go
/// after a while.
/// </summary>
[ScriptSourceFile]
public class ValleyBalls : ScriptComponent
{
    /// <summary>The ball: a dynamic sphere.</summary>
    public string ballPrefab = "app:/data/Prefabs/Ball.pfb";

    /// <summary>How many balls one roll sends.</summary>
    public int count = 5;

    /// <summary>How fast they set off, in metres per second.</summary>
    public float speed = 7.0f;

    /// <summary>Seconds before a ball goes.</summary>
    public float lifetime = 30.0f;

    /// <summary>How far ahead of the camera they start, in metres, when its view meets no ground within 60 m.</summary>
    public float reach = 14.0f;

    private ValleyCamera valleyCamera;

    private const float SPACING = 1.6f;
    private const float LOOK_DISTANCE = 60.0f;
    // The ground under a start is looked for from this far above the start down to as far below it: far enough for a
    // camera that flies over the valley.
    private const float GROUND_PROBE_HEIGHT = 1000.0f;

    public override void OnStart()
    {
        valleyCamera = owner.GetComponent<ValleyCamera>();
    }

    public override void OnUpdate()
    {
        if(Input.IsPressed(KeyCode.Digit4) || Input.IsPressed(KeyCode.KpDigit4))
        {
            Roll();
        }
    }

    /// <summary>
    /// Sends the balls off in a row across the view, away from the camera: where it looks at the ground, or on the ground
    /// a little ahead of it when it looks at none nearby.
    /// </summary>
    public void Roll()
    {
        Vector3 forward = transform.forward;
        Vector3 ahead = new Vector3(forward.x, 0.0f, forward.z);
        if(ahead.magnitude < 0.01f)
        {
            ahead = new Vector3(0.0f, 0.0f, 1.0f);
        }
        ahead = ahead.normalized;
        Vector3 across = new Vector3(ahead.z, 0.0f, -ahead.x);
        Vector3 spot = transform.position + ahead * reach;
        if(Raycast(transform.position, forward, LOOK_DISTANCE, out RaycastHit look))
        {
            spot = look.point;
        }
        for(int i = 0; i < count; ++i)
        {
            Vector3 start = spot + across * ((i - (count - 1) * 0.5f) * SPACING);
            if(Raycast(start + Vector3.up * GROUND_PROBE_HEIGHT, Vector3.down, GROUND_PROBE_HEIGHT * 2.0f, out RaycastHit ground))
            {
                start.y = ground.point.y + 0.6f;
            }
            Entity ball = Scene.Instantiate(ballPrefab, start);
            if(!ball.IsValid())
            {
                Log.Warning("ValleyBalls: the ball prefab " + ballPrefab + " did not load.");
                return;
            }
            var body = ball.GetComponent<PhysicsComponent>();
            if(body != null)
            {
                body.velocity = ahead * speed;
            }
            Scene.DestroyEntity(ball, lifetime);
        }
    }

    /// <summary>A physics ray past the walker's own body when the camera walks (ValleyCamera.RaycastWorld).</summary>
    private bool Raycast(Vector3 origin, Vector3 direction, float distance, out RaycastHit hit)
    {
        if(valleyCamera != null)
        {
            return valleyCamera.RaycastWorld(origin, direction, distance, out hit);
        }
        RaycastHit? found = Physics.Raycast(origin, direction, distance);
        hit = found ?? default(RaycastHit);
        return found.HasValue;
    }
}
