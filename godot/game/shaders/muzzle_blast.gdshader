// The blast of the tank's gun (tank/tank_smoke.gd): one cloud in a box that the eye's ray goes through. A tongue of fire ahead, the jets of
// the muzzle brake to both sides, smoke that slows down, curls and thins out, and a skirt of dust that runs over the ground below.
// The box stands upright and looks along the barrel with its -z; its origin is the muzzle.
shader_type spatial;
render_mode blend_mix, depth_draw_never, depth_test_disabled, cull_front, specular_disabled, diffuse_lambert_wrap, shadows_disabled;

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
uniform sampler3D billows : filter_linear, repeat_enable, hint_default_white;     // R: daylight.gd's soft noise
uniform vec3 half_size = vec3(10.0, 5.0, 11.0);
uniform vec3 mid = vec3(0.0, 1.5, -6.0);
uniform vec3 way = vec3(0.0, 0.0, -1.0);          // of the barrel, in the box
uniform vec3 drift = vec3(0.0);                   // m/s, in the box: the tank's own speed, dying out
uniform float age = 0.0;                          // s
uniform float life = 4.0;
uniform float seed = 0.0;
uniform float ground = -2.0;                      // height of the ground under the muzzle; below -5 no dust
uniform vec3 dust : source_color = vec3(0.50, 0.45, 0.37);

varying vec3 at;
varying flat vec3 eye;

void vertex() {
	at = VERTEX;
	eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
}

float out_to(float fast) {
	return 1.0 - exp(-fast * age);
}

// thickness at p; w: how much of it is dust, heat: 0 to 1
float cloud(vec3 p, float fine, out float w, out float heat) {
	p -= drift * out_to(1.5) / 1.5;
	float high = p.y - ground;
	p.y -= 0.35 * age;
	// the tongue: along the barrel, wide in front
	float l = 1.2 + 8.0 * out_to(7.0);
	float z = dot(p, way);
	float k = clamp(z / l, 0.0, 1.0);
	float r = (0.30 + 1.15 * k * (1.4 - 0.5 * k)) * (1.0 + 1.35 * out_to(1.1)) * (1.0 + 0.9 * sqrt(age));
	float off = length(p - way * clamp(z, 0.0, l)) / r;
	float d = 1.0 - off;
	// the brake's two jets
	float far = 3.3 * out_to(8.0);
	vec3 q = vec3(abs(p.x), p.y, p.z - 0.5);
	float s = clamp(q.x / far, 0.0, 1.0);
	float jet = 1.0 - length(q - vec3(far * s, 0.0, 0.0)) / ((0.22 + 0.75 * s) * (1.0 + 1.1 * sqrt(age)));
	d = max(d, jet);
	heat = clamp(1.25 - age * 7.5 - off * 0.55, 0.0, 1.0);
	heat = max(heat, clamp(1.1 - age * 11.0 - (1.0 - jet) * 0.6, 0.0, 1.0));
	// dust: a flat wave that runs out from below the muzzle
	w = 0.0;
	if (ground > -5.0) {
		float run = 1.0 + 4.6 * out_to(2.6);
		float tall = (0.25 + 1.7 * out_to(1.3)) * (0.90 + 0.22 * sin(atan(p.x, p.z + 2.0) * 3.0 + seed));
		float c = length(vec2(p.x, (p.z + 2.0) * 0.8));
		float e = 1.0 - length(vec2(max(abs(c - run * 0.62) - run * 0.18, 0.0) / (0.30 * run), max(high, 0.0) / tall));
		e *= smoothstep(0.02, 0.12, age);
		if (e > d) {
			w = 1.0;
			d = e;
			heat = 0.0;
		} else {
			w = smoothstep(-0.4, 0.0, e - d);
		}
	}
	if (d < -0.35) return 0.0;
	// the noise goes along with the gas
	vec3 o = p * 0.115 - way * 0.55 * out_to(3.0) * (1.0 - w) + seed * vec3(0.37, 0.71, 0.13);
	float n = textureLod(billows, o + vec3(0.0, -0.02 * age, 0.0), 0.0).r * 0.60 + textureLod(billows, p * 0.37 - way * 0.5 * out_to(2.0) + seed, 0.0).r * 0.28 + fine * 0.12;
	float worn = age / life;
	return clamp((d * 1.25 + (n - 0.5) * 3.1 - 0.05 - 0.75 * worn) * 1.6, 0.0, 1.0) * smoothstep(-0.35, 0.10, d);
}

void fragment() {
	vec3 dir = normalize(at - eye);
	vec3 a = (mid - half_size - eye) / dir;
	vec3 b = (mid + half_size - eye) / dir;
	vec3 lo = min(a, b);
	vec3 hi = max(a, b);
	float from = max(max(lo.x, max(lo.y, lo.z)), 0.3);
	float to = min(hi.x, min(hi.y, hi.z));
	float z = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	float solid = 1e6;
	if (z > 0.0) {
		vec4 p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, z, 1.0);
		solid = length(p.xyz / p.w);
	}
	to = min(to, solid);
	if (to <= from) discard;
	int looks = age < 0.5 ? 44 : 32;
	float go = (to - from) / float(looks);
	float t = from + go * fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))));
	float left = 1.0;
	vec3 glow = vec3(0.0);
	vec3 colour = vec3(0.0);
	float sum = 0.0, deep = 0.0;
	vec3 outward = vec3(0.0);
	float fine = textureLod(billows, (eye + dir * min(solid, 12.0)) * 0.9, 0.0).r;
	float thick = mix(2.6, 0.55, smoothstep(0.0, 1.0, age)) * (1.0 - smoothstep(0.25, 1.0, age / life));
	for (int i = 0; i < looks && left > 0.03; i++) {
		vec3 p = eye + dir * t;
		float w, heat;
		float d = cloud(p, fine, w, heat);
		if (d > 0.01) {
			// soft where it meets a wall or the road
			d *= clamp((solid - t) / 0.6, 0.0, 1.0);
			float part = left * (1.0 - exp(-d * thick * (1.0 - 0.6 * w) * go));
			// what lies above a place shades it
			float w2, h2;
			float above = cloud(p + vec3(0.25, 0.95, 0.15), fine, w2, h2);
			float shade = exp(-1.5 * above * min(thick, 1.4));
			colour += part * mix(vec3(0.36, 0.35, 0.335), dust, w) * mix(0.42, 1.10, shade);
			float hot = heat * (0.45 + 0.75 * d);
			glow += part * mix(vec3(0.95, 0.16, 0.0), vec3(1.0, 0.66, 0.16), smoothstep(0.25, 0.9, hot)) * pow(hot, 2.4) * 15.0;
			outward += part * vec3(p.x - way.x * 4.0, max(p.y, 0.0) * 1.4 + 0.5, p.z + 4.0);
			deep += part * t;
			sum += part;
			left -= part;
		}
		t += go;
	}
	if (sum < 0.004) discard;
	deep /= sum;
	vec3 there = (MODEL_MATRIX * vec4(eye + dir * deep, 1.0)).xyz;
	LIGHT_VERTEX = (VIEW_MATRIX * vec4(there, 1.0)).xyz;
	NORMAL = normalize((VIEW_MATRIX * vec4(mat3(MODEL_MATRIX) * (normalize(outward / sum + 0.001) + vec3(0.0, 0.6, 0.0)), 0.0)).xyz);
	ALBEDO = colour / sum;
	BACKLIGHT = ALBEDO * 0.35;
	ROUGHNESS = 1.0;
	EMISSION = glow / sum;
	ALPHA = sum;
}
