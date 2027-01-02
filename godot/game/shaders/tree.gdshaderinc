// The trees of the game (world/tree_library.gd): the parts that wood and leaves share.
//
// CUSTOM0: the vertex's anchor (the foot of its leafy branch, the middle of its bough) and its rank, 0 to 1. The farther the
// tree, the fewer ranks are drawn: a card shrinks into its anchor while the others grow, one by one, so no step is seen.
// A coarser mesh holds only the ranks that are still drawn where it takes over.
// INSTANCE_CUSTOM: seed, from and to (m) of this mesh, 0 or for undergrowth, which has no flat picture, where it ends. Beyond TREE_FAR the flat picture takes over (tree_far.gdshader).

global uniform float detail;
global uniform float wave_clock;
global uniform sampler2D rt_ao : hint_default_white, filter_linear, repeat_disable;

global uniform vec4 sun_to;            // towards the sun, and how strong it is
global uniform vec4 day_light : source_color;

// Against the sun leaves glow: the light comes through them from leaf to leaf, which no shadow map knows. Most at the crown's edge.
vec3 leaf_glow(vec3 col, vec3 look_at, float outer) {
	float m = max(dot(look_at, sun_to.xyz), 0.0);
	return col * vec3(1.55, 1.10, 0.22) * day_light.rgb * (sun_to.w * pow(outer, 5.0) * (0.10 * pow(m, 4.0) + 0.22 * pow(m, 14.0)));
}

float shade_hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

float shade_noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(shade_hash(i), shade_hash(i + vec2(1.0, 0.0)), f.x), mix(shade_hash(i + vec2(0.0, 1.0)), shade_hash(i + 1.0), f.x), f.y);
}

// The sun finds ways through a real crown; ours is closed, and its shadow was one dark patch. So some boughs throw none: those in
// the same ray of the sun together, and trees side by side leave out the same rays, or the one behind would fill the gap again.
float sun_gap(vec3 root, vec3 at) {
	vec3 across = normalize(cross(sun_to.xyz, vec3(0.0, 1.0, 0.0)) + vec3(1e-4, 0.0, 0.0));
	vec3 up = cross(across, sun_to.xyz);
	vec3 p = at + vec3(root.x - floor(root.x / 32.0) * 32.0, 0.0, root.z - floor(root.z / 32.0) * 32.0);
	vec2 q = vec2(dot(p, across), dot(p, up));
	return step(0.50, shade_noise(q / 1.7) * 0.6 + shade_noise(q / 0.7 + 7.0) * 0.4);
}

const float TREE_FULL = 21.0;
const float FADE_FROM = 112.0;
const float FADE_TO = 140.0;
// the woods from afar, after the owner's picture of Melide: the tint of cold and warm trees, of dark and light ones, top and foot of a crown
const vec3 WOOD_COLD = vec3(0.78, 0.84, 3.5);
const vec3 WOOD_WARM = vec3(1.06, 0.94, 2.75);
const float WOOD_DARK = 0.35;
const float WOOD_LIGHT = 1.10;
const float WOOD_FROM = 120.0;       // m: here the colour of the woods from afar begins
const float WOOD_TO = 480.0;
const float WOOD_TOP = 1.12;
const float WOOD_FOOT = 0.16;
const float WOOD_SMALLER = 0.94;
const float WOOD_SOFT = 1.1;
const float WOOD_ROUND = 0.2;       // more, and they are balls of plastic
const float LEAF_LIFT = 0.96;          // the photographs of single leaves are darker than a crown in the light

varying float fade;
varying float seed;

// The sun sees another tree than the eye (world/tree_field.gd): one mesh at all distances, with this share of the boughs, each bigger.
const float SHADE_KEEP = 0.30;

float keep_at(float d) {
	return clamp(TREE_FULL / max(d, 1.0), 0.14, 1.0);
}

// waves of whole turns in the clock's 384 s
vec3 sway(vec3 at, float how, float height) {
	float t = wave_clock * 0.0163624617;
	float gust = 0.6 + 0.4 * sin(t * 21.0 + at.x * 0.021 + at.z * 0.017);
	vec2 w = vec2(sin(t * 62.0 + at.x * 0.13 + at.z * 0.07), cos(t * 51.0 + at.z * 0.11));
	return vec3(w.x, 0.0, w.y) * how * how * 0.085 * gust * height / 15.0;
}

float grain(vec2 p) {
	return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));
}

// How much light a tree of a wood has at `down` (0 top, 1 foot of its picture): the lower half stands among its neighbours. The sun's shadow map
// says so near by, the flat pictures have to know it. It makes the crowns round and the gaps between them deep.
float among(float s, float down, float away) {
	return s < 2.0 ? 1.0 : mix(1.0, mix(WOOD_TOP, WOOD_FOOT, smoothstep(0.08, 0.62, down)), smoothstep(150.0, 400.0, away));
}

// From afar a wood is many small round crowns: how big one is drawn there, as a share of its size
float wood_size(float s, float away) {
	return s < 2.0 ? 1.0 : mix(1.0, WOOD_SMALLER, smoothstep(170.0, 420.0, away));
}

// How much coarser the flat picture of a wood's tree is read: 1 as it is; over 1.5 the leaves are gone
float wood_soft(float s, float away) {
	return s < 2.0 ? 1.0 : mix(1.0, WOOD_SOFT, smoothstep(150.0, 400.0, away));
}

// The normal (view space) of a wood's crown at `uv` of its picture: a little of that of a ball, so that each has a light and a dark side
vec3 wood_round(float s, vec2 uv, float away, vec3 n) {
	if (s < 2.0) return n;
	vec2 q = (uv - vec2(0.5, 0.42)) / vec2(0.46, 0.48);
	float r = min(dot(q, q), 1.0);
	return normalize(mix(n, vec3(q.x, -q.y, sqrt(1.0 - r) + 0.05), WOOD_ROUND * smoothstep(150.0, 400.0, away)));
}

// brighter, darker, yellower trees; the same formula for the flat picture. Trees of a wood have 2 more as seed (TreeLibrary.IN_WOOD):
// these stand in each other's shade, which no shadow map has for thousands of them, and differ more from each other. 4 more: one that fills
// the gaps between them from afar (TreeLibrary._fill), lower and darker.
// `away`: metres; near by the sun's shadow map has that shade.
vec3 tree_tint(float s, float away) {
	if (s >= 2.0) {
		float d = fract(s * 7.13), e = fract(s * 31.7);
		float light = d * d * 0.5 + d * 0.5;
		// beside the road they are trees like others: with the colour of the woods from afar they were blue-green there
		vec3 near = mix(0.40, 1.02, light) * mix(vec3(0.90, 0.95, 1.10), vec3(1.12, 0.97, 0.90), e);
		vec3 afar = mix(WOOD_DARK, WOOD_LIGHT, light) * mix(WOOD_COLD, WOOD_WARM, e);
		return mix(near, afar, smoothstep(WOOD_FROM, WOOD_TO, away)) * (s >= 4.0 ? 0.85 : 1.0);
	}
	float a = fract(s * 7.13), b = fract(s * 31.7);
	// from afar a garden's tree beside dark woods was a lime dot
	return mix(0.64, 1.16, a) * mix(vec3(0.84, 0.97, 0.94), vec3(1.07, 1.0, 0.82), b) * mix(vec3(1.0), vec3(0.72, 0.78, 1.15), smoothstep(700.0, 2200.0, away));
}
