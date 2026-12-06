"""The lake's water in shader code for Custom nodes: its waves, how much water a view crosses, and the light its
ripples focus on the lake bed (caustics, the method of the Materials sample's pool).

The surface's waves are summed with their slopes worked out exactly, never from screen derivatives of a height: a
derivative normal is constant over each 2 x 2 pixel block and aliases where waves are smaller than a pixel, which shows
as blocks in the sun's glint and as broken lines in the reflections.
"""
import math

# The surface's waves: WAVE_COUNT wind waves from about WAVE_LONGEST metres down to WAVE_LONGEST * WAVE_RATIO **
# (count - 1), their directions and lengths scattered about the wind's.
WAVE_COUNT = 20
WAVE_LONGEST = 5.0
WAVE_RATIO = 0.8

# The bed's caustics: RIPPLE_COUNT ripples from RIPPLE_SHORTEST to RIPPLE_LONGEST metres, directions a golden angle
# apart, each moving at the speed water waves of its length move. Each bends the light as strongly as the others times
# its wavelength to the RIPPLE_SLOPE power, normalized so that Focus 0.5 brings the light to its sharpest lines.
RIPPLE_COUNT = 12
RIPPLE_SHORTEST = 0.12
RIPPLE_LONGEST = 1.2
RIPPLE_SLOPE = 0.75


def waves_code():
    """Custom code (vec4): the surface's tangent-space normal and, in w, its roughness."""
    return """// The lake's wind waves, their slopes summed (a: the time in seconds; b: x = slope scale, y = the wind's direction
// in radians, z = the calm surface's roughness). A wave shorter than about five pixels fades out instead of
// shimmering, and a share of the slope it took away roughens the surface instead (w): far water keeps a sheen and
// still mirrors the valley, as a calm lake does. Gusts
// drift over the lake in patches tens of metres across: the short ripples stand up under them and lie down between.
vec2 p = i.world_position.xz;
float footprint = max(length(dFdx(i.world_position)), length(dFdy(i.world_position))) + 1e-4;
vec2 gust_at = p * 0.012 + a * vec2(0.021, 0.013);
vec2 cell = floor(gust_at);
vec2 f = gust_at - cell;
f = f * f * (3.0 - 2.0 * f);
float g00 = fract(sin(dot(cell, vec2(127.1, 311.7))) * 43758.5453);
float g10 = fract(sin(dot(cell + vec2(1.0, 0.0), vec2(127.1, 311.7))) * 43758.5453);
float g01 = fract(sin(dot(cell + vec2(0.0, 1.0), vec2(127.1, 311.7))) * 43758.5453);
float g11 = fract(sin(dot(cell + vec2(1.0, 1.0), vec2(127.1, 311.7))) * 43758.5453);
float gust = mix(mix(g00, g10, f.x), mix(g01, g11, f.x), f.y);
float ruffle = mix(0.2, 1.0, smoothstep(0.3, 0.75, gust));
vec2 slope = vec2_splat(0.0);
float lost = 0.0;
float base = %(longest).3f;
for(int w = 0; w < %(count)d; ++w)
{
	float fw = float(w);
	// Each wave's direction about the wind and its length are scattered, so no two trains cross in a lattice; the
	// shorter they are, the wider they spread.
	float scatter_angle = fract(sin(fw * 12.9898 + 1.7) * 43758.5453) - 0.5;
	float scatter_length = fract(sin(fw * 78.233 + 4.1) * 43758.5453);
	float wavelength = base * (0.8 + 0.4 * scatter_length);
	float k = 6.2831853 / wavelength;
	float angle = b.y + scatter_angle * (2.0 + 1.6 * fw / %(count)d.0);
	vec2 dir = vec2(cos(angle), sin(angle));
	float phase = k * dot(dir, p) - sqrt(9.81 * k + 7.3e-5 * k * k * k) * a + fract(fw * 0.618034) * 6.2831853;
	// The long swell is gentle; the ripples under a metre follow the gusts.
	float steepness = 0.024 * b.x * mix(0.5, 1.0, saturate(3.0 - wavelength)) * mix(1.0, ruffle, saturate(1.5 - wavelength));
	float keep = 1.0 - smoothstep(0.12, 0.3, footprint / wavelength);
	slope += dir * (steepness * cos(phase) * keep);
	lost += 0.15 * steepness * steepness * (1.0 - keep * keep);
	base *= %(ratio).3f;
}
vec3 n = normalize(vec3(-slope.x, 1.0, -slope.y));
vec3 tangent_normal = normalize(vec3(dot(n, i.tangent), dot(n, i.bitangent), dot(n, i.vertex_normal)));
float calm = b.z * b.z;
float alpha = sqrt(calm * calm + 2.0 * lost);
return vec4(tangent_normal, sqrt(alpha));
""" % {'longest': WAVE_LONGEST, 'count': WAVE_COUNT, 'ratio': WAVE_RATIO}


def water_path_code():
    """Custom code (vec2): how far the view runs through the water to the bed behind the pixel, and how deep the bed
    lies under the surface there, in metres."""
    return """// a: the depth of the opaque scene behind the pixel (Scene Texture, Scene Depth).
vec3 to_surface = i.world_position - i.camera_position;
vec3 view = to_surface / max(length(to_surface), 1e-4);
float along = max(a - dot(to_surface, i.camera_direction), 0.0);
float path = along / max(dot(view, i.camera_direction), 0.05);
return vec2(path, path * max(-view.y, 0.0));
"""


def _ripple_norm():
    total = 0.0
    for n in range(RIPPLE_COUNT):
        f = (n + 0.5) / RIPPLE_COUNT
        weight = (RIPPLE_SHORTEST * (RIPPLE_LONGEST / RIPPLE_SHORTEST) ** f / (2.0 * math.pi)) ** RIPPLE_SLOPE
        total += (weight * math.cos(n * 2.3999632) ** 2) ** 2
    return 1.0 / math.sqrt(total / 2.0)


def _ripple_loop(index, body):
    """The loop over the ripples at point `p`: defines wavelength, k, dir, theta and bend (the curvature the wave gives
    the light, faded out where it is shorter than a few pixels), then runs `body`."""
    return """for (int {n} = 0; {n} < {count}; {n}++)
{{
	float f_{n} = (float({n}) + 0.5) / {count}.0;
	float base_{n} = {shortest} * pow({ratio}, f_{n});
	float wavelength = base_{n} * size;
	float k = 6.2831853 / wavelength;
	float angle = float({n}) * 2.3999632;
	vec2 dir = vec2(cos(angle), sin(angle));
	float omega = sqrt(9.81 * k + 7.3e-5 * k * k * k);
	float theta = k * dot(dir, p) - omega * clock + fract(float({n}) * 0.618034) * 6.2831853;
	float bend = focus * {norm} * pow(base_{n} / 6.2831853, {slope}) * saturate(wavelength / footprint * 0.25 - 0.5);
{body}
}}
""".format(n=index, count=RIPPLE_COUNT, shortest=RIPPLE_SHORTEST, ratio=RIPPLE_LONGEST / RIPPLE_SHORTEST,
           norm="%.6f" % _ripple_norm(), slope=RIPPLE_SLOPE, body=body)


def caustics_code():
    """Custom code (vec3): the light reaching a point of the lake bed through the rippled surface above it."""
    return ("""// Light from above refracts through the rippled surface and gathers into lines on the bed.
// a: the point (world X, Z). b: x Ripple Size, y Focus, z Dispersion. c: the time times the speed. d: how deep the
// point lies under the surface, in metres: above it the light is the sun's own (1), and it is traced only below.
// The point is traced back to where its light crossed the surface; the curvature of the surface there focuses that
// light (the Jacobian of the refraction). Returns the light per channel, 1 under still water.
float size = max(b.x, 0.01);
float focus = b.y;
float clock = c;
float footprint = max(length(dFdx(a)), length(dFdy(a))) + 1e-5;
vec3 light = vec3_splat(1.0);
if(d > 0.0)
{
vec2 p = a;
vec2 shift = vec2_splat(0.0);
""" + _ripple_loop("n", "\tshift += dir * (bend / k * cos(theta));") + """vec2 origin = a - shift;
p = origin;
vec3 curve = vec3_splat(0.0);
""" + _ripple_loop("m", "\tcurve -= vec3(dir.x * dir.x, dir.x * dir.y, dir.y * dir.y) * (bend * sin(theta));") + """// Red bends a little less than green, blue a little more (water's refractive index by wavelength).
vec3 spread = vec3(1.0 - 0.0045 * b.z, 1.0, 1.0 + 0.0099 * b.z);
// The lines soften as a pixel covers more of the ripples (the footprint is measured before the branch: derivatives
// inside it are undefined).
float soften = 0.05 + 2.0 * footprint / size;
vec3 det = (1.0 + curve.x * spread) * (1.0 + curve.z * spread) - curve.y * curve.y * spread * spread;
light = vec3_splat(1.0) / sqrt(det * det + soften * soften);
light = light / (1.0 + 0.72 * smoothstep(0.2, 0.6, focus));
}
return light;
""")
