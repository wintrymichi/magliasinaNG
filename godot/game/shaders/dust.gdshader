// Dust, splinters and leaves of what breaks (world/rubble.gd). A quad that looks at the camera, lit as if it lay flat.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, specular_disabled, diffuse_lambert_wrap;

uniform bool soft = true;              // a cloud; false: a small hard flake
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;

varying float seed;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

void vertex() {
	seed = INSTANCE_CUSTOM.x;
	float a = INSTANCE_CUSTOM.y;       // angle
	vec3 s = vec3(length(MODEL_MATRIX[0].xyz));
	vec2 q = mat2(vec2(cos(a), sin(a)), vec2(-sin(a), cos(a))) * VERTEX.xy;
	if (!soft) q.x *= cos(a * 3.0);    // it tumbles
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(vec4(1, 0, 0, 0), vec4(0, 1, 0, 0), vec4(0, 0, 1, 0), MODEL_MATRIX[3]);
	VERTEX = (inverse(mat3(VIEW_MATRIX)) * vec3(q, 0.0)) * s;
	NORMAL = vec3(0, 1, 0);
}

void fragment() {
	ALBEDO = COLOR.rgb;
	ROUGHNESS = 1.0;
	float a = COLOR.a;
	if (soft) {
		vec2 c = UV * 2.0 - 1.0;
		float n = noise(UV * 4.0 + seed * 91.0) * 0.6 + noise(UV * 9.0 - seed * 37.0) * 0.4;
		a *= smoothstep(1.0, 0.15, length(c) + (n - 0.5) * 0.9);
		float z = textureLod(depth_tex, SCREEN_UV, 0.0).r;
		vec4 p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, z, 1.0);
		if (z > 0.0) a *= clamp((VERTEX.z - p.z / p.w) / 0.7, 0.0, 1.0);
		a *= smoothstep(0.3, 1.2, -VERTEX.z);
	}
	ALPHA = a;
}
