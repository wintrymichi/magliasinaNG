// The ball of fire of a shell (world/shell_blast.gd): the eye's ray goes through a ball of burning gas that rolls up, cools from outside
// inwards and ends as soot.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, specular_disabled, diffuse_lambert_wrap;

uniform int steps = 5;
uniform float glow = 14.0;
uniform sampler3D billows : filter_linear, repeat_enable, hint_default_white;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;

varying float seed;
varying float age;
varying vec2 turn;

void vertex() {
	seed = INSTANCE_CUSTOM.x;
	age = INSTANCE_CUSTOM.z;
	float a = INSTANCE_CUSTOM.y;
	turn = vec2(cos(a), sin(a));
	float s = length(MODEL_MATRIX[0].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(vec4(1, 0, 0, 0), vec4(0, 1, 0, 0), vec4(0, 0, 1, 0), MODEL_MATRIX[3]);
	VERTEX = (inverse(mat3(VIEW_MATRIX)) * vec3(VERTEX.xy, 0.0)) * s;
	NORMAL = vec3(0, 1, 0);
}

// colours of glowing soot: deep red, orange, yellow white
vec3 hot_colour(float t) {
	return mix(mix(vec3(0.55, 0.035, 0.0), vec3(1.0, 0.30, 0.035), smoothstep(0.15, 0.5, t)), vec3(1.0, 0.72, 0.34), smoothstep(0.5, 1.0, t));
}

void fragment() {
	vec2 c = UV * 2.0 - 1.0;
	c.y = -c.y;
	float r = length(c);
	if (r >= 1.0) discard;
	float half_way = sqrt(1.0 - r * r);
	float go = 2.0 * half_way / float(steps);
	float z0 = half_way - go * fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))));
	vec3 from = vec3(seed * 7.3, seed * 3.1 - age * 0.35, seed * 5.7);
	float left = 1.0;
	float sum = 0.0;
	vec3 light = vec3(0.0);
	float shade = 0.0;
	for (int i = 0; i < steps && left > 0.04; i++) {
		vec3 q = vec3(c, z0 - go * float(i));
		vec3 s = vec3(mat2(turn, vec2(-turn.y, turn.x)) * q.xy, q.z);
		float f = textureLod(billows, s * 0.30 + from, 0.0).r * 0.65 + textureLod(billows, s.zxy * 0.85 + from.yzx, 0.0).r * 0.35;
		float d = clamp((1.0 - length(q)) * 2.2 + (f - 0.5) * 3.6 - 0.45 * age, 0.0, 1.0);
		if (d > 0.01) {
			float part = left * (1.0 - exp(-d * 5.0 * go));
			float t = clamp(1.25 - age * 1.7 - length(q) * 0.45 + (f - 0.5) * 1.9, 0.0, 1.0);
			light += part * hot_colour(t) * pow(t, 2.4);
			shade += part * (0.4 + f);
			sum += part;
			left -= part;
		}
	}
	if (sum < 0.004) discard;
	float a = sum * COLOR.a;
	float z = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	vec4 p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, z, 1.0);
	if (z > 0.0) a *= clamp((VERTEX.z - p.z / p.w) / 0.6, 0.0, 1.0);
	a *= smoothstep(0.8, 3.0, -VERTEX.z);
	ALBEDO = COLOR.rgb * shade / sum;
	EMISSION = light / sum * glow;
	ROUGHNESS = 1.0;
	NORMAL = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	ALPHA = clamp(a, 0.0, 1.0);
}
