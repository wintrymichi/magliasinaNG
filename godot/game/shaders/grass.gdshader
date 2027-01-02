shader_type spatial;
render_mode cull_disabled;
// Blades of grass, flowers and ferns round the camera (world/grass_field.gd): patches of 4 x 4 m that find their ground by
// themselves, in the textures that the terrain's tile has anyway. A blade stands only where the layer below lets it and where the
// mask of the 64 m cell is free of roads, houses and walls.
//
// CUSTOM0: foot in the patch (east, north), rank, seed. CUSTOM1: from the blade's middle to its edge, height along the blade.
// COLOR: petals, a = how much of a petal. INSTANCE_CUSTOM: the patch's middle in its tile (east, north), quarter turns, level.

#include "res://shaders/detail.gdshaderinc"
#include "res://shaders/mountain.gdshaderinc"
#include "res://shaders/light_field.gdshaderinc"

uniform sampler2D heights : filter_nearest, repeat_disable;      // as in terrain.gdshader
uniform sampler2D normals : filter_linear, repeat_disable;
uniform sampler2D layers : filter_nearest, repeat_disable;
uniform sampler2DArray albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform vec4 layer_tint[32] : source_color;
uniform float layer_repeat[32];
uniform int layer_kind[32];                                      // as in terrain.gdshader
uniform float layer_crag[32];
uniform float layer_alp[32];
uniform sampler2D mask : filter_nearest, repeat_disable;         // 128 x 128 of half a metre, row 0 = south; 1 = nothing grows
uniform vec2 mask_from;                                          // the cell's corner in the tile
uniform vec2 plants[32];                                         // of a layer: height in metres, share of the blades
const int LEVELS = 5;
uniform float spans[6];                                          // where the levels change, and the end (GrassField.CHOICES)
uniform float share = 1.0;                                       // the player's choice
uniform sampler2D mown : filter_linear, repeat_disable;          // over the cell: 1 = by the houses, where the grass is kept short
uniform bool tall = false;                                       // the grass that nobody mows, above the meadow's

global uniform float wave_clock;
global uniform float dark;                                       // daylight.gd: 1 by night
global uniform vec4 grass_car;                                   // the car's middle in the scene; w: half its width
global uniform vec4 grass_way;                                   // its direction (x, z), half its length
global uniform sampler2D rt_ao : hint_default_white, filter_linear, repeat_disable;

varying vec3 tone;
varying float up;
varying vec3 lit;
varying flat float stone;                // 1: a loose stone of the alps, no blade

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float soft_noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

vec2 turned(vec2 v, float q) {
	return q < 0.5 ? v : (q < 1.5 ? vec2(-v.y, v.x) : (q < 2.5 ? -v : vec2(v.y, -v.x)));
}

// share of the blades that still stand at d metres; they get wider instead
float keep_at(float d) {
	return min(spans[1] * 0.5 / max(d, 1.0), 1.0) * pow(min(spans[2] / max(d, 1.0), 1.0), 0.6);
}

void vertex() {
	float turn = INSTANCE_CUSTOM.z;
	int level = int(INSTANCE_CUSTOM.w + 0.5) % LEVELS;                   // LEVELS: the first, drawn with the second's mesh
	vec2 at = INSTANCE_CUSTOM.xy;
	vec2 foot = at + turned(CUSTOM0.xy, turn);
	vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
	// one level for the whole patch
	float far = distance(MODEL_MATRIX[3].xz, eye.xz);
	bool here = far >= spans[level] && far < spans[level + 1] + (level == LEVELS - 1 ? 6.0 : 0.0);
	float end = spans[LEVELS];

	vec2 s = clamp(foot / 1.5, vec2(0.0), vec2(255.999));
	ivec2 i = ivec2(s);
	vec2 f = fract(s);
	// a little beside, so that the squares of the map are not seen as squares
	vec2 beside = foot / 1.5 + (vec2(hash(foot), hash(foot.yx + 3.7)) - 0.5) * 0.9;
	int l = int(texelFetch(layers, clamp(ivec2(floor(beside)), ivec2(-1), ivec2(256)) + 1, 0).r * 255.0 + 0.5);
	int under = int(texelFetch(layers, i + 1, 0).r * 255.0 + 0.5);
	vec2 plant = l > 31 || under > 31 ? vec2(0.0) : plants[l];
	if (under < 32 && plants[under].y <= 0.0) plant = vec2(0.0);         // never on asphalt or water
	// Most blades stand back at a distance. Those are left out before anything else is read (the distance over the ground is never the longer one)
	stone = step(1.5, CUSTOM0.z);
	float pick = hash(floor(foot * 8.0) + 0.5);
	float beyond = distance((MODEL_MATRIX * vec4(foot.x - at.x, 0.0, at.y - foot.y, 1.0)).xz, eye.xz);
	here = here && plant.y > 0.0 && (stone > 0.5 ? pick < 0.40 : CUSTOM0.z < plant.y * share * keep_at(beyond));
	if (!here) {
		VERTEX = vec3(0.0, -1e4, 0.0);
	} else {
	ivec2 square = ivec2((foot - mask_from) * 2.0);
	bool closed = texelFetch(mask, clamp(square, ivec2(0), ivec2(127)), 0).r > 0.5;
	float kept = texture(mown, ((foot - mask_from) / 4.0 + 0.5) / 17.0).r;
	float places = soft_noise(foot * 0.09);
	if (tall) {
		// in drifts, not by the houses, and lower and thinner over the last metre to the road
		plant.y *= (1.0 - smoothstep(0.05, 0.6, kept)) * mix(0.35, 1.0, smoothstep(0.08, 0.35, places));
		float edge = 0.0;
		for (int k = 0; k < 8 && plant.y > 0.0; k++) {
			ivec2 b = ivec2(k % 4 < 2 ? 1 : -1, k % 2 == 0 ? 1 : -1) * (k < 4 ? 1 : 2);
			edge = max(edge, texelFetch(mask, clamp(square + b, ivec2(0), ivec2(127)), 0).r * (k < 4 ? 1.0 : 0.4));
		}
		plant *= vec2(1.0 - 0.40 * edge, 1.0 - 0.45 * edge);
	} else {
		plant.x = mix(plant.x, min(plant.x, 0.11), kept);
	}

	// the mountains: one meadow of middling height, and no blade on the bare rock (terrain.gdshader has the same rule)
	float ground_up = texelFetch(heights, i, 0).r;
	vec2 map = on_the_map((MODEL_MATRIX * vec4(foot.x - at.x, 0.0, at.y - foot.y, 1.0)).xz);
	float near_rock = 0.0;
	float alp = here && !closed && plant.y > 0.0 ? alpine(ground_up) * layer_alp[l] : 0.0;
	if (l < 32 && layer_crag[l] > 0.0) plant.y *= alp;
	if (alp > 0.0) {
		plant.x = mix(plant.x, tall ? 0.46 : 0.28, alp);
		plant.y = mix(plant.y, tall ? plant.y * 0.55 : plant.y, alp);
		float rocky = layer_crag[l] * 0.28;
		for (int k = 0; k < 6; k++) {
			float a = float(k) * 2.4, r = 1.6 + float(k) * 0.9;
			int q = int(texelFetch(layers, clamp(ivec2(floor(foot / 1.5 + r * vec2(cos(a), sin(a)))) + 1, ivec2(0), ivec2(257)), 0).r * 255.0 + 0.5);
			rocky += q < 32 ? layer_crag[q] * 0.12 : 0.0;
		}
		near_rock = clamp(rocky * 1.5, 0.0, 1.0);
		vec2 lean = texture(normals, (s + 0.5) / 257.0).rg;
		plant.y *= 1.0 - alp * bare_rock(rocky, sqrt(max(0.0, 1.0 - dot(lean, lean))), map, ground_up, 0.0);
	}

	// few stones on the open meadow, more by the rocks; most are small
	if (stone > 0.5 && pick > alp * mix(0.09, 0.40, near_rock)) here = false;
	if (!here || closed || plant.y <= 0.0) {
		VERTEX = vec3(0.0, -1e4, 0.0);
	} else {
		float a = texelFetch(heights, i, 0).r;
		float b = texelFetch(heights, i + ivec2(1, 0), 0).r;
		float c = texelFetch(heights, i + ivec2(0, 1), 0).r;
		float e = texelFetch(heights, i + ivec2(1, 1), 0).r;
		float h = f.y >= f.x ? a + (e - c) * f.x + (c - a) * f.y : a + (b - a) * f.x + (e - b) * f.y;
		vec3 root = (MODEL_MATRIX * vec4(foot.x - at.x, h, at.y - foot.y, 1.0)).xyz;
		float d = distance(root, eye);

		// fewer and wider blades with the distance; the last quarter grows out of the ground
		float keep = keep_at(d);
		float some = plant.y * share * keep;
		float p = smoothstep(CUSTOM0.z, CUSTOM0.z + min(0.06, some * 0.3), some);
		float wild = soft_noise(foot * 0.35);
		float high = plant.x * mix(0.62, 1.25, wild) * mix(0.8, 1.15, CUSTOM0.w) * p * (1.0 - smoothstep(end * 0.72, end, d));
		float wide = pow(keep, -0.75) * min(p * 1.5, 1.0) * clamp(plant.x * 5.0, 0.55, 1.0);

		// below the car it lies flat
		vec2 q = root.xz - grass_car.xz;
		float fore = abs(dot(q, grass_way.xy)), aside = abs(dot(q, vec2(-grass_way.y, grass_way.x)));
		float pressed = (1.0 - smoothstep(grass_way.z, grass_way.z + 0.3, fore)) * (1.0 - smoothstep(grass_car.w, grass_car.w + 0.25, aside))
				* step(abs(root.y - grass_car.y), 2.0);
		high *= mix(1.0, 0.12, pressed);

		float big = fract(pick * 977.0);
		if (stone > 0.5) high = mix(0.08, 0.50, big * big * big) * (1.0 - smoothstep(spans[4] * 0.5, spans[4] * 0.82, d));
		vec3 v = VERTEX * high;
		v.xz = turned(v.xz, turn);
		vec3 w = CUSTOM1.xyz * wide;
		w.xz = turned(w.xz, turn);
		if (COLOR.a > 0.9) w *= fract(CUSTOM0.w * 23.7) < 0.55 * alp ? 0.0 : mix(1.0, 1.7, alp);      // the flowers of the alps
		v += w;
		// wind: waves of whole turns in the clock's 384 s
		float t = wave_clock * 0.0163624617;
		float gust = 0.5 + 0.5 * sin(t * 47.0 + root.x * 0.05 + root.z * 0.03);
		vec2 bend = vec2(sin(t * 131.0 + root.x * 0.55 + CUSTOM0.w * 3.0), cos(t * 113.0 + root.z * 0.6 + CUSTOM0.w * 2.0) * 0.6) + vec2(0.9, 0.3) * gust;
		if (stone < 0.5) v.xz += bend * CUSTOM1.w * CUSTOM1.w * 0.11 * high * (0.35 + 0.65 * gust);
		VERTEX = vec3(foot.x - at.x + v.x, h + v.y, at.y - foot.y - v.z);
		if (high < 0.012 || (wide < 0.05 && stone < 0.5)) VERTEX = vec3(0.0, -1e4, 0.0);    // too small to be seen: such a sliver gave a broken number with MSAA

		// the colour of the ground below, so that nothing is seen where the grass ends
		vec2 uv = vec2(foot.x, 384.0 - foot.y) / 384.0;
		vec3 g = textureLod(albedo, vec3(uv * layer_repeat[l], float(l)), 4.0).rgb * layer_tint[l].rgb;
		if (surface_on > 0.0 && layer_kind[l] >= 0) {
			// the patches and clouds that the ground has here (terrain.gdshader)
			int k = layer_kind[l];
			float rough = 0.0;
			weather_add(SURFACE_WEATHER[k] * surface_on, SURFACE_PATCH[k] * surface_on, turned_a(map), false, vec2(0.2, 0.0), vec2(0.0, 0.2), g, rough);
		}
		vec2 gn = texture(normals, (s + 0.5) / 257.0).rg;
		// green in the valley, straw on the slopes that look south, and in patches
		float dry = clamp((tall ? 0.34 : 0.10) + 0.9 * (soft_noise(foot * 0.045) - 0.5) + 1.7 * gn.y, 0.0, 1.0) * (1.0 - kept) * step(0.2, plants[l].x);
		float grey = dot(g, vec3(0.3, 0.6, 0.1));
		vec3 green = mix(g, grey * vec3(0.80, 1.18, 0.42), 0.45);
		// on dead leaves the plants are green all the same
		green = mix(vec3(0.075, 0.125, 0.028), green, smoothstep(0.92, 1.15, g.g / max(g.r, 0.001)));
		green *= mix(vec3(0.82, 0.92, 0.80), vec3(1.22, 1.08, 0.82), fract(CUSTOM0.w * 7.3)) * mix(0.88, 1.12, wild);
		green = mix(green, vec3(0.30, 0.235, 0.105) * mix(0.75, 1.25, fract(CUSTOM0.w * 13.7)), clamp(dry * 1.5 - fract(CUSTOM0.w * 5.1) * 0.5, 0.0, tall ? 0.9 : 0.7));
		if (alp > 0.0) {
			vec3 a = alp_meadow(map, ground_up, gn.y, 0.0);
			g = mix(g, a, alp);
			a *= mix(vec3(0.72, 0.84, 0.72), vec3(1.34, 1.20, 1.05), fract(CUSTOM0.w * 7.3)) * mix(0.85, 1.15, wild);
			green = mix(green, mix(a, ALP_DRY * 1.35, tall ? 0.30 : 0.0) * 1.1, alp);
		}
		float gone = smoothstep(end * 0.45, end * 0.9, d);
		tone = mix(mix(green * mix(0.55, 1.38, CUSTOM1.w), g, gone), mix(COLOR.rgb, COLOR.g < 0.3 ? vec3(0.78, 0.76, 0.66) : COLOR.rgb, alp * step(0.9, COLOR.a) * step(0.2, fract(CUSTOM0.w * 51.3))), COLOR.a * (1.0 - gone));
		up = mix(CUSTOM1.w, 1.0, gone);
		if (stone > 0.5) {
			tone = mix(ROCK_WARM, ROCK_COLD, fract(pick * 131.0)) * mix(0.8, 1.35, fract(pick * 57.0));
			up = CUSTOM1.w + 0.15;
		}

		vec3 ground = vec3(gn.x, sqrt(max(0.0, 1.0 - dot(gn, gn))), gn.y);
		vec3 own = vec3(turned(NORMAL.xz, turn), 0.0);
		own = vec3(own.x, NORMAL.y, -own.y);
		lit = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(normalize(mix(own, ground, stone > 0.5 ? 0.1 : mix(0.62, 1.0, gone))), 0.0)).xyz);
	}
	}
}

void fragment() {
	// what lies between the corners of a very thin blade can run out of all bounds: then a plain green
	bool sound = up > -0.5 && up < 1.5 && dot(lit, lit) > 0.05 && dot(lit, lit) < 2.0 && dot(tone, tone) < 3.0;
	vec3 colour = sound ? max(tone, vec3(0.0)) : vec3(0.05, 0.08, 0.02);
	float high = sound ? clamp(up, 0.0, 1.0) : 0.5;
	// by night the eye sees no straw: dark green
	colour = mix(colour, dot(colour, vec3(0.3, 0.6, 0.1)) * vec3(0.66, 0.92, 0.42), dark * 0.85);
	ALBEDO = colour;
	NORMAL = sound ? normalize(lit) : normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	ROUGHNESS = 0.75;
	SPECULAR = 0.2;
	BACKLIGHT = colour * (tall ? vec3(0.85, 0.80, 0.50) : vec3(0.55, 0.60, 0.25)) * high * (1.0 - stone);
	AO = mix(0.45, 1.0, clamp(high * 1.6, 0.0, 1.0)) * texture(rt_ao, SCREEN_UV).r;
	AO_LIGHT_AFFECT = 0.25;
	LIGHT_OF_THE_PLACE((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz)
}
