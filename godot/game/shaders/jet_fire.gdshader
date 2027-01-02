// A puff of an explosion (air/jet_blast.gd): glows, cools from its edge inwards and ends as soot. With glow 0 it is smoke or dust.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, specular_disabled, diffuse_lambert_wrap;

uniform float glow = 9.0;

global uniform sampler2D surface_noise : filter_linear_mipmap, repeat_enable;     // see daylight.gd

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

void fragment() {
	vec2 c = UV * 2.0 - 1.0;
	float r = length(c);
	if (r >= 1.0) discard;
	vec2 w = mat2(turn, vec2(-turn.y, turn.x)) * c * 0.5;
	vec2 o = vec2(seed * 7.3, seed * 3.1);
	float n = texture(surface_noise, w * 0.5 + o).a * 0.55 + texture(surface_noise, w * 1.5 + o.yx + age * 0.1).a * 0.45;
	float body = smoothstep(0.0, 0.35, (1.0 - r) + (n - 0.5) * 1.6 - 0.25 * age);
	float hot = clamp((1.15 - r * 0.7) + (n - 0.5) * 1.8 - age * 1.9, 0.0, 1.0);
	// the last red glow over a blue sky was violet: it ends sooner
	EMISSION = mix(vec3(0.95, 0.11, 0.0), vec3(1.0, 0.56, 0.14), hot) * pow(hot, 2.6) * smoothstep(0.12, 0.34, hot) * glow;
	ROUGHNESS = 1.0;
	NORMAL = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	ALPHA = clamp(COLOR.a * body * (1.0 - r * r) * 1.5, 0.0, 1.0);
	// the sky lights it blue, and thin soot before the sky is blue as well: real smoke is brown grey, and where it is thin it is lit through
	ALBEDO = COLOR.rgb * vec3(1.22, 1.0, 0.72) + vec3(0.50, 0.385, 0.255) * (1.0 - ALPHA) * (1.0 - ALPHA) * (1.0 - hot);
}
