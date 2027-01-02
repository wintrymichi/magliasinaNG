shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;
// Lakes and rivers. What is under the water is seen through it and fades with the depth; what is above is mirrored:
// first what the screen shows, elsewhere the sky. Patterns repeat within 384 m and use the scene's position, which
// jumps only by whole tiles of 384 m (world_origin.gd): the jump cannot be seen.

global uniform sampler2D wave_normals : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
global uniform vec4 day_light : source_color;                // of the sun and the sky on level ground; a: strength
#include "res://shaders/fade.gdshaderinc"
#include "res://shaders/rain.gdshaderinc"
global uniform float wave_clock;             // seconds, starts again every 384 s

// the scene drawn from under the lake, on its head (world/lake_mirror.gd); x: the lake's height, y: 1 when it is there
global uniform sampler2D lake_picture : hint_default_black, filter_linear, repeat_disable;
global uniform vec4 lake_mirror;

uniform sampler2D screen : hint_screen_texture, filter_linear, repeat_disable;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
uniform vec4 tint : source_color = vec4(0.03, 0.09, 0.10, 1.0);
uniform float clear_m = 2.6;                 // metres until the bottom is nearly gone
uniform float wave = 1.0;                    // strength of the waves
uniform bool river = false;

varying vec3 at;

void vertex() {
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec3 view_at(vec2 uv, float d, mat4 inv) {
	// no depth is the sky: far away, not infinite
	vec4 p = inv * vec4(uv * 2.0 - 1.0, max(d, 1e-6), 1.0);
	return p.xyz / p.w;
}

vec2 slope(vec2 uv) {
	return texture(wave_normals, uv).rg * 2.0 - 1.0;
}

void fragment() {
	if (fade_far(fade_patch(at.xz), FRAGCOORD.xy) < tile_fade(at.xz - INV_VIEW_MATRIX[3].xz, view_m)) discard;
	// whole numbers of repeats in 384 m and of repeats in 384 s
	vec2 p = at.xz / 384.0;
	float t = wave_clock / 384.0;
	vec2 s = river ?
			slope(p * 96.0 + vec2(29.0, 41.0) * t) * 0.6 + slope(p.yx * 61.0 - vec2(37.0, 17.0) * t) * 0.6 :
			slope(p * 13.0 + vec2(7.0, 4.0) * t) * 0.40 + slope(p.yx * 41.0 - vec2(17.0, 11.0) * t) * 0.35
			+ slope((p + p.yx * vec2(1.0, -1.0)) * 90.0 + vec2(31.0, -23.0) * t) * 0.30;
	float dist = length(VERTEX);
	// calm and rough patches, as the wind makes them
	float wind = 0.45 + 0.9 * texture(wave_normals, p * 3.0 + vec2(1.0, 0.0) * t).r;
	s *= wave * wind * 0.16;
	if (rain_fall.x > 0.0) s += rain_rings(at.xz, rain_fall.x, dist * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y)).xy * 0.35;
	vec3 n = normalize(vec3(s.x, 1.0, s.y));
	vec3 nv = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	vec3 up = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	bool under = !FRONT_FACING;
	NORMAL = nv;

	// below
	float d0 = texture(depth_tex, SCREEN_UV).r;
	vec3 bottom = view_at(SCREEN_UV, d0, INV_PROJECTION_MATRIX);
	float thick = max(VERTEX.z - bottom.z, 0.0);
	vec2 bent = SCREEN_UV + (nv - up).xy * clamp(thick * 0.35, 0.0, 0.35) / max(-VERTEX.z * 0.12, 1.0);
	float d1 = texture(depth_tex, bent).r;
	vec3 b1 = view_at(bent, d1, INV_PROJECTION_MATRIX);
	if (b1.z > VERTEX.z - 0.02) { bent = SCREEN_UV; b1 = bottom; }   // that is in front of the water
	float way = distance(b1, VERTEX);
	vec3 left = exp(-way * vec3(1.9, 1.0, 1.15) * 1.6 / clear_m);
	vec3 seen = textureLod(screen, bent, 0.0).rgb;

	// mirror
	vec3 v = normalize(VERTEX);
	vec3 r = reflect(v, nv);
	if (dot(r, up) < 0.02) r = normalize(r + up * (0.02 - dot(r, up)));
	float f = 0.02 + 0.98 * pow(1.0 - clamp(dot(-v, nv), 0.0, 1.0), 5.0);
	vec4 hit = vec4(0.0);
	float stride = max(0.25, dist * 0.02);
	vec3 q = VERTEX;
	float jitter = fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))));
	float len = stride * (0.3 + 0.7 * jitter);
	bool whole = lake_mirror.y > 0.0 && !river && abs(at.y - lake_mirror.x) < 0.5;
	if (whole) {
		// the wave turns the mirror: what is seen lies higher or lower, by as much on the screen near and far
		vec2 lean = (nv - up).xy;
		vec2 uv = vec2(SCREEN_UV.x, 1.0 - SCREEN_UV.y) + vec2(lean.x, -abs(lean.y)) * vec2(0.35, 0.6);
		hit = vec4(textureLod(lake_picture, clamp(uv, vec2(0.002), vec2(0.998)), 0.0).rgb, 1.0);
	}
	for (int i = 0; i < 28 && !whole; i++) {
		q = VERTEX + r * len;
		vec4 c = PROJECTION_MATRIX * vec4(q, 1.0);
		vec2 uv = c.xy / c.w * 0.5 + 0.5;
		if (c.w <= 0.0 || any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) break;
		float d = textureLod(depth_tex, uv, 0.0).r;
		float gap = view_at(uv, d, INV_PROJECTION_MATRIX).z - q.z;
		if (d > 0.0 && gap > 0.0 && gap < stride * 6.0 + len * 0.25) {
			// halve the last step a few times
			float a = len - stride, b = len;
			for (int j = 0; j < 5; j++) {
				float m = 0.5 * (a + b);
				vec4 mc = PROJECTION_MATRIX * vec4(VERTEX + r * m, 1.0);
				vec2 mu = mc.xy / mc.w * 0.5 + 0.5;
				if (view_at(mu, textureLod(depth_tex, mu, 0.0).r, INV_PROJECTION_MATRIX).z > (VERTEX + r * m).z) { b = m; uv = mu; } else a = m;
			}
			vec2 edge = smoothstep(vec2(0.0), vec2(0.08), uv) * smoothstep(vec2(0.0), vec2(0.08), 1.0 - uv);
			hit = vec4(textureLod(screen, uv, 0.0).rgb, edge.x * edge.y);
			break;
		}
		stride *= 1.22;
		len += stride;
	}

	// a thin line of foam where the water ends
	float foam = river ? 0.0 : smoothstep(0.10, 0.0, thick * abs(dot(v, up)) + abs(s.x) * 0.3) * 0.25;
	// light goes sideways under water: a shadow on it is only half a shadow
	ALBEDO = mix(tint.rgb * (vec3(1.0) - left) * 0.45, vec3(0.75), foam);
	EMISSION = seen * left * (1.0 - f) * (1.0 - foam) + tint.rgb * (vec3(1.0) - left) * day_light.rgb * day_light.a * 0.55;
	ROUGHNESS = mix(0.04, 0.22, smoothstep(60.0, 1500.0, dist)) + 0.16 * rain_fall.x * smoothstep(8.0, 60.0, dist);      // far rings are only a dull mirror
	SPECULAR = 0.26;                         // 2 %
	METALLIC = 0.0;
	RADIANCE = hit;
	if (under) {
		ALBEDO = tint.rgb;
		EMISSION = seen * 0.5;
		RADIANCE = vec4(0.0);
	}
	ALPHA = 1.0;
}
