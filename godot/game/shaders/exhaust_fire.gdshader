// A tongue of fire out of a tail pipe (car/exhaust.gd): the eye's ray goes through a box and adds up the light of a burning cloud.
// The box: x and y across (-0.5 to 0.5), the pipe's end at z = -0.5, the tip at z = 0.5. INSTANCE_CUSTOM: age (0 to 1), seed, strength.
shader_type spatial;
render_mode blend_premul_alpha, unshaded, depth_draw_never, cull_front, depth_test_disabled, shadows_disabled, fog_disabled;     // with fog the whole box showed at night

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
uniform sampler3D billows : filter_linear, repeat_enable, hint_default_white;
uniform float bright = 1.0;

varying vec3 eye;                      // in the box
varying vec3 at;
varying flat vec3 state;

void vertex() {
	eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
	at = VERTEX;
	state = INSTANCE_CUSTOM.xyz;
}

void fragment() {
	vec3 way = at - eye;                   // 0 to 1 is the eye to the far wall
	vec3 a = (-0.5 - eye) / way, b = (0.5 - eye) / way;
	vec3 lo = min(a, b);
	float t0 = max(max(max(lo.x, lo.y), lo.z), 0.0);
	float t1 = 1.0;
	// what stands before the fire hides it
	float z = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	vec4 p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, z, 1.0);
	if (z > 0.0) t1 = min(t1, (p.z / p.w) / VERTEX.z);
	if (t1 <= t0) discard;
	const int N = 16;
	float go = (t1 - t0) / float(N);
	float t = t0 + go * fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))));
	float age = state.x;
	vec3 sum = vec3(0.0);
	float deep = length(way) * go;
	float body = 0.0;
	for (int i = 0; i < N; i++) {
		vec3 q = eye + way * t;
		t += go;
		float s = q.z + 0.5;                                              // 0 at the pipe, 1 at the tip
		float r = length(q.xy) * 2.0;
		float f = textureLod(billows, vec3(q.xy * 0.50, q.z * 0.62 - age * 0.55) + state.yyy * vec3(3.1, 7.7, 5.3), 0.0).r - 0.5;
		// narrow at the pipe, a ball farther out that goes away from it with its age
		float ball = 0.25 + 0.38 * age;
		float wide = mix(0.26, 0.66, smoothstep(0.0, ball + 0.15, s)) * (1.0 - smoothstep(ball + 0.05, 1.0, s) * 0.9);
		float d = clamp((wide - r + f * (1.5 + age) - 0.35 * age * age) * 3.0, 0.0, 1.0) * smoothstep(1.0, 0.8, s) * smoothstep(1.0, 0.85, r);
		d *= smoothstep(age * 0.9 - 0.45, age * 0.9 - 0.15, s);           // it lets go of the pipe
		float hot = clamp(d * 1.2 - age * 0.75 - s * 0.35 + 0.25, 0.0, 1.0);
		vec3 c = mix(vec3(0.95, 0.10, 0.01), vec3(1.0, 0.24, 0.025), smoothstep(0.05, 0.45, hot));
		c = mix(c, vec3(1.0, 0.48, 0.10), smoothstep(0.65, 1.0, hot));
		c += vec3(0.05, 0.12, 0.55) * smoothstep(0.22, 0.0, s) * (1.0 - age);          // blue right at the pipe
		body += d * deep;
		sum += c * d * (0.25 + 2.2 * hot) * deep;
	}
	float fade = state.z * pow(max(1.0 - age, 0.0), 1.3);
	// it covers what is behind it: only added to a sunlit road, the orange turned to cream
	ALPHA = clamp((1.0 - exp(-body * 14.0)) * fade, 0.0, 1.0) * 0.92;
	ALBEDO = sum * 3.4 * bright * fade;
}
