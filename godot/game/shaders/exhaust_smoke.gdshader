// A small cloud out of a tail pipe (car/exhaust.gd): a ball that the eye's ray goes through, as in smoke.gdshader, but seen from near.
// INSTANCE_CUSTOM: age (0 to 1), seed, how it is turned; COLOR: colour and thickness. What is lit by sun, lamps and the flash of the fire is the side that looks there.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, specular_disabled, diffuse_lambert_wrap;

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
uniform sampler3D billows : filter_linear, repeat_enable, hint_default_white;

varying flat vec3 state;

void vertex() {
	state = INSTANCE_CUSTOM.xyz;
	float s = length(MODEL_MATRIX[0].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(vec4(1, 0, 0, 0), vec4(0, 1, 0, 0), vec4(0, 0, 1, 0), MODEL_MATRIX[3]);
	VERTEX = (inverse(mat3(VIEW_MATRIX)) * vec3(VERTEX.xy, 0.0)) * s;
	NORMAL = vec3(0, 1, 0);
}

void fragment() {
	vec2 c = UV * 2.0 - 1.0;
	c.y = -c.y;
	float r = length(c);
	if (r >= 1.0) discard;
	float age = state.x;
	mat2 turn = mat2(vec2(cos(state.z), sin(state.z)), vec2(-sin(state.z), cos(state.z)));
	vec3 up = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	vec3 from = vec3(state.y * 7.3, state.y * 3.1 - age * 0.16, state.y * 5.7);
	const int N = 7;
	float half_way = sqrt(1.0 - r * r);
	float go = 2.0 * half_way / float(N);
	float z0 = half_way - go * fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))));
	float left = 1.0, lit = 0.0, sum = 0.0;
	vec3 outward = vec3(0.0);
	float thick = 9.0 * COLOR.a;
	for (int i = 0; i < N && left > 0.03; i++) {
		vec3 q = vec3(c, z0 - go * float(i));
		vec3 s = vec3(turn * q.xy, q.z);
		float f = textureLod(billows, s * 0.24 + from, 0.0).r * 0.68 + textureLod(billows, s * 0.71 + from.zxy, 0.0).r * 0.32;
		float d = clamp(((1.0 - length(q)) * 1.5 + (f - 0.5) * 3.6 - 0.45 * age - 0.12) * 1.5, 0.0, 1.0) * smoothstep(1.0, 0.6, length(q));
		if (d > 0.01) {
			float part = left * (1.0 - exp(-d * thick * go));
			float above = clamp((1.0 - length(q + up * 0.45)) * 1.25 + (f - 0.5) * 2.4, 0.0, 1.0);
			lit += part * mix(1.0, exp(-2.2 * above), 0.8);
			outward += part * (q + (f - 0.5) * vec3(0.9, 0.7, 0.5));
			sum += part;
			left -= part;
		}
	}
	if (sum < 0.004) discard;
	float a = sum;
	float z = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	vec4 p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, z, 1.0);
	if (z > 0.0) a *= clamp((VERTEX.z - p.z / p.w) / 0.20, 0.0, 1.0);
	a *= smoothstep(0.5, 1.8, -VERTEX.z);
	ALBEDO = COLOR.rgb * (0.30 + 0.85 * lit / sum);
	ROUGHNESS = 1.0;
	NORMAL = normalize(outward / sum * 1.2 + up * 0.35 + vec3(0.0, 0.0, 0.15));
	BACKLIGHT = COLOR.rgb * 0.35;
	ALPHA = a;
}
