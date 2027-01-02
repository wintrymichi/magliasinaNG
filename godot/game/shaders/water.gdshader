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
global uniform sampler2D horizon_line : hint_default_black, filter_linear, repeat_enable;      // world/horizon.gd: how steeply the ridge stands, clockwise from north

uniform sampler2D screen : hint_screen_texture, filter_linear, repeat_disable;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
uniform vec4 tint : source_color = vec4(0.03, 0.09, 0.10, 1.0);
uniform float clear_m = 2.6;                 // metres until the bottom is nearly gone
uniform float wave = 1.0;                    // strength of the waves
uniform bool river = false;

// Round a boat the flat lake gives way to a net with real waves (boat/lake_waves.gd), drawn with this shader too: patch_on.
// x, z: its middle, y: the lake's level, w: half its side, 0 without a boat
global uniform vec4 lake_patch;
uniform bool patch_on = false;
uniform vec4 waves[6];                        // wave numbers east and south, height (m), rad/s: as Lake.wave()
uniform float wind = 1.0;
uniform sampler2D wake : hint_default_black, filter_linear, repeat_disable;       // slope, height, foam (wake.glsl)
uniform bool wake_on = false;
uniform vec4 wake_at;                         // the square's corner and side
uniform vec4 lakes[16];                       // the lake's rectangles
uniform int lake_count = 0;
uniform mat4 boat_in = mat4(1.0);             // from the scene to the boat's axes: no water is drawn inside its hull
uniform vec4 hull[14];                        // half width and height of the chine, the same of the deck's edge
uniform float hull_keel[14];
uniform vec2 hull_z;

varying vec3 at;

// the waves die away towards the net's rim
float patch_fade(vec2 p) {
	vec2 d = abs(p - lake_patch.xz);
	return 1.0 - smoothstep(0.45, 0.93, max(d.x, d.y) / max(lake_patch.w, 1.0));
}

// slope east, slope south, height
vec3 sines(vec2 p) {
	vec3 h = vec3(0.0);
	for (int i = 0; i < 6; i++) {
		float a = dot(waves[i].xy, p) - waves[i].w * wave_clock;
		h += waves[i].z * vec3(waves[i].xy * cos(a), sin(a));
	}
	return h * wind;
}

bool in_boat(vec3 p) {
	vec3 q = (boat_in * vec4(p, 1.0)).xyz;
	if (abs(q.x) > 3.0) return false;
	float i = (q.z - hull_z.x) / (hull_z.y - hull_z.x) * 13.0;
	if (i <= 0.0 || i >= 13.0) return false;
	int k = int(i);
	float f = i - float(k);
	vec4 s = mix(hull[k], hull[k + 1], f);
	float low = mix(hull_keel[k], hull_keel[k + 1], f);
	float x = abs(q.x) + 0.02;
	if (q.y < low || q.y > s.w + 0.25) return false;
	return q.y < s.y ? x < s.x * (q.y - low) / max(s.y - low, 0.01) : x < mix(s.x, s.z, clamp((q.y - s.y) / max(s.w - s.y, 0.01), 0.0, 1.0));
}

void vertex() {
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	if (patch_on) {
		float h = sines(at.xz).z;
		if (wake_on) h += textureLod(wake, (at.xz - wake_at.xy) / wake_at.z, 0.0).z;
		h *= patch_fade(at.xz);
		VERTEX.y += h;
		at.y += h;
	}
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
	vec3 swell = vec3(0.0);
	vec4 trail = vec4(0.0);
	float milk = 0.0;
	if (patch_on) {
		bool there = false;
		for (int i = 0; i < lake_count; i++)
			there = there || (at.x >= lakes[i].x && at.z >= lakes[i].y && at.x <= lakes[i].z && at.z <= lakes[i].w);
		if (!there || in_boat(at)) discard;
		float whole = patch_fade(at.xz);
		swell = sines(at.xz) * whole;
		if (wake_on) {
			vec2 w = (at.xz - wake_at.xy) / wake_at.z;
			if (all(greaterThan(w, vec2(0.002))) && all(lessThan(w, vec2(0.998)))) {
				trail = textureLod(wake, w, 0.0) * whole;
				swell += trail.xyz;
			}
		}
	} else if (!river && lake_patch.w > 0.0 && abs(at.y - lake_patch.y) < 0.3
			&& max(abs(at.x - lake_patch.x), abs(at.z - lake_patch.z)) < lake_patch.w) {
		discard;
	}
	// whole numbers of repeats in 384 m and of repeats in 384 s
	vec2 p = at.xz / 384.0;
	float t = wave_clock / 384.0;
	vec2 s = river ?
			slope(p * 96.0 + vec2(29.0, 41.0) * t) * 0.6 + slope(p.yx * 61.0 - vec2(37.0, 17.0) * t) * 0.6 :
			slope(p * 13.0 + vec2(7.0, 4.0) * t) * 0.40 + slope(p.yx * 41.0 - vec2(17.0, 11.0) * t) * 0.35
			+ (texture(wave_normals, (p + p.yx * vec2(1.0, -1.0)) * 90.0 + vec2(31.0, -23.0) * t, patch_on ? 1.2 : 0.0).rg * 2.0 - 1.0) * 0.30;
	float dist = length(VERTEX);
	// seen from a boat the water is near: the small ripples too, until they are finer than a pixel
	// (a little blurred: a slope that changes from pixel to pixel makes the mirror grainy)
	vec2 px = dFdx(p), py = dFdy(p);
	if (patch_on && dist < 60.0) {
		vec2 gx = px * 2.5, gy = py * 2.5;
		vec2 q1 = p * 410.0 + vec2(-61.0, 47.0) * t, q2 = (p.yx * vec2(1.0, -1.0) + p) * 690.0 + vec2(83.0, 59.0) * t;
		vec2 fine = (textureGrad(wave_normals, q1, gx * 410.0, gy * 410.0).rg * 2.0 - 1.0) * 0.55
				+ (textureGrad(wave_normals, q2, (gx.yx * vec2(1.0, -1.0) + gx) * 690.0, (gy.yx * vec2(1.0, -1.0) + gy) * 690.0).rg * 2.0 - 1.0) * 0.35;
		s += fine * (1.0 - smoothstep(8.0, 60.0, dist));
	}
	// calm and rough patches, as the wind makes them
	float gust = 0.45 + 0.9 * texture(wave_normals, p * 3.0 + vec2(1.0, 0.0) * t).r;
	s *= wave * gust * 0.16;
	if (rain_fall.x > 0.0) s += rain_rings(at.xz, rain_fall.x, dist * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y)).xy * 0.35;
	s -= swell.xy;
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
	if (patch_on) jitter = 0.85 + 0.15 * jitter;          // on moving waves the steps do not show, the grain does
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
	if (!whole && !river) {
		// The steps end after some hundred metres, mountains stand kilometres away, and the ray may leave the screen: then the line of the ridges
		// tells how much of a mountain is there, and the screen its colour, as long as it shows that slope.
		// Soft, for the ripples finer than a pixel: with a yes or no every wave had black patches with hard edges.
		const float SOFT = 0.06;
		vec3 rw = (INV_VIEW_MATRIX * vec4(r, 0.0)).xyz;
		float flat_m = max(length(rw.xz), 0.001);
		float ridge = textureLod(horizon_line, vec2(atan(rw.x, -rw.z) / TAU, 0.5), 0.0).r;
		float there = ridge > 0.0 ? smoothstep(SOFT, -SOFT, rw.y / flat_m - ridge) : 0.0;
		if (ridge > 0.0) hit.a *= mix(1.0, there, smoothstep(150.0, 600.0, len));
		if (there > 0.0 && hit.a < 1.0) {
			vec3 far = day_light.rgb * day_light.a * vec3(0.035, 0.045, 0.040);          // a wooded slope in the haze
			rw.y = min(rw.y, max(ridge * 0.8 - 0.01, 0.0) * flat_m);                       // surely under the ridge
			vec4 c = PROJECTION_MATRIX * vec4((VIEW_MATRIX * vec4(rw, 0.0)).xyz, 1.0);
			if (c.w > 0.0) {
				vec2 uv = c.xy / c.w * 0.5 + 0.5, on = clamp(uv, vec2(0.004), vec2(0.996));
				float d = textureLod(depth_tex, on, 0.0).r;
				if (d > 0.0 && view_at(on, d, INV_PROJECTION_MATRIX).z < VERTEX.z - 100.0)
					far = mix(textureLod(screen, on, 0.0).rgb, far, smoothstep(0.0, 0.5, distance(uv, on)));
			}
			float all = hit.a + there * (1.0 - hit.a);
			hit = vec4((hit.rgb * hit.a + far * there * (1.0 - hit.a)) / max(all, 0.001), all);
		}
	}

	// a thin line of foam where the water ends
	float foam = river ? 0.0 : smoothstep(0.10, 0.0, thick * abs(dot(v, up)) + abs(s.x) * 0.3) * 0.25;
	float fizz = 0.0;
	if (wake_on && trail.w > 0.015) {
		// foam in flakes and threads: where there is less of it only the thickest places stay white
		float f1 = textureGrad(wave_normals, p * 110.0, px * 110.0, py * 110.0).r, f2 = textureGrad(wave_normals, p.yx * 37.0 + 0.3, px.yx * 37.0, py.yx * 37.0).g;
		float n1 = clamp((f1 * 0.6 + f2 * 0.4 - 0.5) * 2.2 + 0.5, 0.0, 1.0);
		float f3 = textureGrad(wave_normals, p * 410.0 + 0.7, px * 700.0, py * 700.0).r;
		n1 = clamp(n1 * 0.72 + clamp((f3 - 0.5) * 2.4 + 0.5, 0.0, 1.0) * 0.28, 0.0, 1.0);
		float much = clamp(trail.w, 0.0, 1.0) * 0.84;
		fizz = smoothstep(1.0 - much, 1.35 - much * 0.9, n1 + 0.12) * smoothstep(0.02, 0.25, much);
		foam = max(foam, fizz * mix(0.40, 0.95, smoothstep(0.22, 0.72, n1)));        // thick and thin places
		milk = much * much * (1.0 - foam);
	}
	// light goes sideways under water: a shadow on it is only half a shadow
	ALBEDO = mix(tint.rgb * (vec3(1.0) - left) * 0.45, vec3(0.75), foam);
	EMISSION = seen * left * (1.0 - f) * (1.0 - foam) + tint.rgb * (vec3(1.0) - left) * day_light.rgb * day_light.a * 0.55;
	ROUGHNESS = mix(mix(0.04, 0.22, smoothstep(60.0, 1500.0, dist)) + 0.16 * rain_fall.x * smoothstep(8.0, 60.0, dist), 0.75, fizz);      // far rings are only a dull mirror
	SPECULAR = 0.26;                         // 2 %
	METALLIC = 0.0;
	RADIANCE = vec4(hit.rgb, hit.a) * (1.0 - fizz);
	// bubbles under the surface make the water lighter
	ALBEDO = mix(ALBEDO, vec3(0.30, 0.46, 0.44), milk * 0.55);
	EMISSION *= 1.0 - 0.7 * milk;
	if (under) {
		ALBEDO = tint.rgb;
		EMISSION = seen * 0.5;
		RADIANCE = vec4(0.0);
	}
	ALPHA = 1.0;
}
