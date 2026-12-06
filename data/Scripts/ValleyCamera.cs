using System;
using System.Collections.Generic;
using System.Globalization;
using Unravel.Core;

/// <summary>
/// The valley's camera: a tour along viewpoints, free flight, or a walk on the ground.
/// Keys: 1 tours, 2 flies, 3 walks, N jumps to the next viewpoint, B runs the benchmark flight.
/// Fly: hold the right mouse button to look, WASD to move, Q / E to sink and rise, Shift to hurry, the wheel to change
/// the speed. Walk: the same look and keys; the walker keeps to the ground the physics gives and says what it stands on,
/// and an unseen body at its feet parts the grass and the ferns as it goes. The tour keeps over the ground.
/// </summary>
[ScriptSourceFile]
public class ValleyCamera : ScriptComponent
{
    /// <summary>The camera's way of moving.</summary>
    public enum Mode
    {
        Tour,
        Fly,
        Walk,
    }

    /// <summary>Viewpoints as "x y z pitch yaw hold" separated by ';'. hold is the pause in seconds (0 passes through).</summary>
    public string waypoints = "";

    /// <summary>Tour speed along the path, in metres per second.</summary>
    public float travelSpeed = 18.0f;

    /// <summary>Shortest time one tour segment takes, so turns stay smooth.</summary>
    public float minSegmentSeconds = 4.0f;

    /// <summary>How fast a segment may turn the view, in degrees per second.</summary>
    public float turnDegreesPerSecond = 20.0f;

    /// <summary>Mouse look sensitivity.</summary>
    public float lookSensitivity = 10.0f;

    /// <summary>Flight speed in metres per second.</summary>
    public float flySpeed = 25.0f;

    /// <summary>Walking speed in metres per second; Shift runs at three times it.</summary>
    public float walkSpeed = 1.6f;

    /// <summary>The walker's eye height above the ground, in metres.</summary>
    public float eyeHeight = 1.7f;

    /// <summary>The terrain the walker stands on: its layer under the walker names the ground.</summary>
    public Entity terrain;

    /// <summary>The unseen body at the walker's feet that lays the plants over: a kinematic capsule.</summary>
    public string walkerBodyPrefab = "app:/data/Prefabs/Walker.pfb";

    /// <summary>The least height over the ground the tour keeps, in metres.</summary>
    public float tourClearance = 2.0f;

    /// <summary>The way the camera moves now.</summary>
    public Mode mode { get; private set; } = Mode.Tour;

    /// <summary>The name of the terrain layer the walker stands on; empty while not walking.</summary>
    public string ground { get; private set; } = "";

    /// <summary>Whether the tour has passed its last viewpoint since it started: what the benchmark waits for.</summary>
    public bool hasFinishedLoop { get; private set; }

    private struct Waypoint
    {
        public Vector3 position;
        public Quaternion rotation;
        public float hold;
    }

    private const float MIN_FLY_SPEED = 2.0f;
    private const float MAX_FLY_SPEED = 300.0f;
    private const float MAX_PITCH = 89.0f;
    private const float GROUND_PROBE_HEIGHT = 400.0f;
    private static readonly string[] LAYER_NAMES =
    {
        "Meadow", "Alpine Grass", "Grassy Rock", "Dirt", "Gravel", "Shore Sand", "Scree", "Cliff", "Snow"
    };

    private const float WALKER_BODY_HEIGHT = 0.9f;

    private readonly List<Waypoint> points = new List<Waypoint>();
    // The nearest hits of one ray: the walker's body and what lies past it.
    private readonly RaycastHit[] rayHits = new RaycastHit[4];
    private Entity walkerBody;
    private int segment;
    private float segmentTime;
    private float segmentDuration;
    private float pitch;
    private float yaw;

    public override void OnStart()
    {
        ParseWaypoints();
        if(points.Count >= 2)
        {
            BeginSegment(0);
        }
    }

    public override void OnUpdate()
    {
        if(Input.IsPressed(KeyCode.Digit1) || Input.IsPressed(KeyCode.KpDigit1))
        {
            StartTour();
        }
        if(Input.IsPressed(KeyCode.Digit2) || Input.IsPressed(KeyCode.KpDigit2))
        {
            SetMode(Mode.Fly);
        }
        if(Input.IsPressed(KeyCode.Digit3) || Input.IsPressed(KeyCode.KpDigit3))
        {
            SetMode(Mode.Walk);
        }
        if(Input.IsPressed(KeyCode.N))
        {
            NextViewpoint();
        }
        switch(mode)
        {
            case Mode.Tour:
                UpdateTour();
                break;
            case Mode.Fly:
                UpdateFlight();
                break;
            case Mode.Walk:
                UpdateWalk();
                break;
        }
    }

    /// <summary>Starts the tour from its first viewpoint.</summary>
    public void StartTour()
    {
        mode = Mode.Tour;
        ground = "";
        hasFinishedLoop = false;
        RemoveWalkerBody();
        if(points.Count >= 2)
        {
            BeginSegment(0);
        }
    }

    /// <summary>Switches to flying or walking from where the camera is.</summary>
    public void SetMode(Mode next)
    {
        if(next == Mode.Tour)
        {
            StartTour();
            return;
        }
        mode = next;
        ground = "";
        if(next == Mode.Walk)
        {
            AddWalkerBody();
        }
        else
        {
            RemoveWalkerBody();
        }
        Vector3 forward = transform.forward;
        yaw = Mathf.Atan2(forward.x, forward.z) * Mathf.Rad2Deg;
        pitch = -Mathf.Asin(Mathf.Clamp(forward.y, -1.0f, 1.0f)) * Mathf.Rad2Deg;
        if(next == Mode.Walk)
        {
            pitch = Mathf.Clamp(pitch, -30.0f, 30.0f);
            PlaceOnGround(transform.position);
        }
    }

    /// <summary>Moves to the next viewpoint that the tour pauses at.</summary>
    public void NextViewpoint()
    {
        if(points.Count < 2)
        {
            return;
        }
        int next = segment;
        for(int step = 1; step <= points.Count; ++step)
        {
            next = Wrap(segment + step);
            if(points[next].hold > 0.0f)
            {
                break;
            }
        }
        mode = Mode.Tour;
        RemoveWalkerBody();
        BeginSegment(next);
    }

    private void ParseWaypoints()
    {
        points.Clear();
        string[] entries = waypoints.Split(new[] { ';' }, StringSplitOptions.RemoveEmptyEntries);
        foreach(string entry in entries)
        {
            string[] values = entry.Trim().Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
            if(values.Length < 6)
            {
                continue;
            }
            float[] numbers = new float[6];
            for(int i = 0; i < 6; ++i)
            {
                numbers[i] = float.Parse(values[i], CultureInfo.InvariantCulture);
            }
            points.Add(new Waypoint
            {
                position = new Vector3(numbers[0], numbers[1], numbers[2]),
                rotation = Quaternion.Euler(numbers[3], numbers[4], 0.0f),
                hold = numbers[5],
            });
        }
    }

    private int Wrap(int index)
    {
        int count = points.Count;
        return ((index % count) + count) % count;
    }

    private void BeginSegment(int index)
    {
        segment = Wrap(index);
        Waypoint start = points[segment];
        Waypoint end = points[Wrap(segment + 1)];
        float travelSeconds = Vector3.Distance(start.position, end.position) / Mathf.Max(travelSpeed, 0.01f);
        float turnSeconds = Quaternion.Angle(start.rotation, end.rotation) / Mathf.Max(turnDegreesPerSecond, 1.0f);
        segmentDuration = Mathf.Max(minSegmentSeconds, Mathf.Max(travelSeconds, turnSeconds));
        segmentTime = -start.hold;
        transform.position = start.position;
        transform.rotation = start.rotation;
    }

    private void UpdateTour()
    {
        if(points.Count < 2)
        {
            return;
        }
        segmentTime += Time.deltaTime;
        if(segmentTime < 0.0f)
        {
            return;
        }
        if(segmentTime >= segmentDuration)
        {
            if(segment == points.Count - 1)
            {
                hasFinishedLoop = true;
            }
            BeginSegment(segment + 1);
            return;
        }
        float t = segmentTime / segmentDuration;
        Waypoint start = points[segment];
        Waypoint end = points[Wrap(segment + 1)];
        float startTangent = start.hold > 0.0f ? 0.0f : 1.0f;
        float endTangent = end.hold > 0.0f ? 0.0f : 1.0f;
        float eased = Hermite(t, startTangent, endTangent);
        Vector3 position = CatmullRom(points[Wrap(segment - 1)].position, start.position, end.position,
                                      points[Wrap(segment + 2)].position, eased);
        // The viewpoints keep the path over the ground; this holds it there should the ground change under them.
        if(FindGround(position, out float groundHeight) && position.y < groundHeight + tourClearance)
        {
            position.y = groundHeight + tourClearance;
        }
        transform.position = position;
        transform.rotation = Quaternion.Slerp(start.rotation, end.rotation, Mathf.SmoothStep(0.0f, 1.0f, t));
    }

    /// <summary>Cubic Hermite from 0 to 1 with the given end slopes: 0 eases in or out, 1 keeps linear speed.</summary>
    private static float Hermite(float t, float startTangent, float endTangent)
    {
        float t2 = t * t;
        float t3 = t2 * t;
        return startTangent * (t3 - 2.0f * t2 + t) + (-2.0f * t3 + 3.0f * t2) + endTangent * (t3 - t2);
    }

    private static Vector3 CatmullRom(Vector3 p0, Vector3 p1, Vector3 p2, Vector3 p3, float t)
    {
        float t2 = t * t;
        float t3 = t2 * t;
        return 0.5f * ((2.0f * p1) + (-p0 + p2) * t + (2.0f * p0 - 5.0f * p1 + 4.0f * p2 - p3) * t2
                       + (-p0 + 3.0f * p1 - 3.0f * p2 + p3) * t3);
    }

    private void Look()
    {
        if(Input.IsDown("Mouse Right"))
        {
            yaw += Input.GetAxis("Mouse X") * lookSensitivity * Time.deltaTime;
            pitch = Mathf.Clamp(pitch - Input.GetAxis("Mouse Y") * lookSensitivity * Time.deltaTime, -MAX_PITCH, MAX_PITCH);
        }
    }

    private void UpdateFlight()
    {
        float speedAdjust = Input.GetAxis("Mouse ScrollWheel");
        flySpeed = Mathf.Clamp(flySpeed * (1.0f + speedAdjust * 0.1f), MIN_FLY_SPEED, MAX_FLY_SPEED);
        Look();
        Quaternion rotation = Quaternion.AngleAxis(yaw, Vector3.up) * Quaternion.AngleAxis(pitch, Vector3.right);
        float rise = (Input.IsDown(KeyCode.E) ? 1.0f : 0.0f) - (Input.IsDown(KeyCode.Q) ? 1.0f : 0.0f);
        float hurry = Input.IsDown(KeyCode.LShift) ? 3.0f : 1.0f;
        Vector3 move = new Vector3(Input.GetAxis("Horizontal"), 0.0f, Input.GetAxis("Vertical"));
        transform.rotation = rotation;
        Vector3 next = transform.position + (rotation * move + Vector3.up * rise) * (flySpeed * hurry * Time.deltaTime);
        // Never below the ground.
        if(FindGround(next, out float groundHeight) && next.y < groundHeight + 1.0f)
        {
            next.y = groundHeight + 1.0f;
        }
        transform.position = next;
    }

    private void UpdateWalk()
    {
        Look();
        Quaternion heading = Quaternion.AngleAxis(yaw, Vector3.up);
        transform.rotation = heading * Quaternion.AngleAxis(pitch, Vector3.right);
        float run = Input.IsDown(KeyCode.LShift) ? 3.0f : 1.0f;
        Vector3 move = new Vector3(Input.GetAxis("Horizontal"), 0.0f, Input.GetAxis("Vertical"));
        Vector3 feet = transform.position - Vector3.up * eyeHeight + heading * move * (walkSpeed * run * Time.deltaTime);
        PlaceOnGround(feet + Vector3.up * eyeHeight);
        if(walkerBody.IsValid())
        {
            walkerBody.transform.position = transform.position - Vector3.up * (eyeHeight - WALKER_BODY_HEIGHT);
        }
    }

    /// <summary>Puts the unseen body at the walker's feet: the plants it walks through lay over away from it.</summary>
    private void AddWalkerBody()
    {
        if(walkerBody.IsValid() || walkerBodyPrefab.Length == 0)
        {
            return;
        }
        walkerBody = Scene.Instantiate(walkerBodyPrefab, transform.position - Vector3.up * (eyeHeight - WALKER_BODY_HEIGHT));
        if(!walkerBody.IsValid())
        {
            Log.Warning("ValleyCamera: the walker's body prefab " + walkerBodyPrefab + " did not load.");
        }
    }

    private void RemoveWalkerBody()
    {
        if(walkerBody.IsValid())
        {
            // At once: a body left until the frame's end would stand under this frame's ground ray, which no longer
            // passes it by.
            Scene.DestroyEntityImmediate(walkerBody);
        }
        walkerBody = default(Entity);
    }

    /// <summary>Puts the walker's eyes eyeHeight above the ground under <paramref name="position"/>, and names the ground there.</summary>
    private void PlaceOnGround(Vector3 position)
    {
        if(!FindGround(position, out float groundHeight))
        {
            transform.position = position;
            return;
        }
        Vector3 placed = position;
        placed.y = groundHeight + eyeHeight;
        transform.position = Vector3.Lerp(transform.position, placed, mode == Mode.Walk ? 0.5f : 1.0f);
        ground = DescribeGround(placed);
    }

    /// <summary>
    /// The nearest thing a physics ray meets other than the walker's own body: the eye stands inside it, and a ray from
    /// above would land on its top.
    /// </summary>
    public bool RaycastWorld(Vector3 origin, Vector3 direction, float distance, out RaycastHit hit)
    {
        int count = Physics.RaycastNonAlloc(origin, direction, rayHits, distance);
        for(int i = 0; i < count; ++i)
        {
            if(rayHits[i].entity != walkerBody)
            {
                hit = rayHits[i];
                return true;
            }
        }
        hit = default(RaycastHit);
        return false;
    }

    /// <summary>The height of the ground the physics gives under <paramref name="position"/>, cast from above.</summary>
    private bool FindGround(Vector3 position, out float height)
    {
        Vector3 from = new Vector3(position.x, position.y + GROUND_PROBE_HEIGHT, position.z);
        if(RaycastWorld(from, Vector3.down, GROUND_PROBE_HEIGHT * 2.0f, out RaycastHit hit))
        {
            height = hit.point.y;
            return true;
        }
        height = 0.0f;
        return false;
    }

    /// <summary>The name of the terrain layer painted most under <paramref name="position"/>.</summary>
    private string DescribeGround(Vector3 position)
    {
        var component = terrain.IsValid() ? terrain.GetComponent<TerrainComponent>() : null;
        if(component == null || !component.TryGetLayer(position, out int layer))
        {
            return "";
        }
        return layer >= 0 && layer < LAYER_NAMES.Length ? LAYER_NAMES[layer] : "Layer " + layer;
    }
}
