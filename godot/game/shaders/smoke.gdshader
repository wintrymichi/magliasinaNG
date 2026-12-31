// A puff of tyre smoke, dust or spray (world/tyre_smoke.gd): a quad that looks at the camera, with the light of a round thing.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, specular_disabled, diffuse_lambert_wrap;

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
global uniform sampler2D surface_noise : filter_linear_mipmap, repeat_enable;     // see daylight.gd

// Seen from the camera, smoke behind the car's middle is drawn before its windows and smoke nearer than that after them (two passes with
// two priorities): see-through things do not hide each other by depth.
uniform vec3 car_at;
uniform float nearer = 1.0;            // 1: this pass has the puffs nearer than the car, -1: the others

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
	float puff = (VIEW_MATRIX * MODEL_MATRIX[3]).z;
	float car = (VIEW_MATRIX * vec4(car_at, 1.0)).z;
	if ((puff >= car ? 1.0 : -1.0) != nearer) VERTEX = vec3(0.0);
}

void fragment() {
	vec2 c = UV * 2.0 - 1.0;
	c.y = -c.y;
	float r = length(c);
	if (r >= 1.0) discard;
	vec2 w = mat2(turn, vec2(-turn.y, turn.x)) * c * 0.5;
	vec2 o = vec2(seed * 7.3, seed * 3.1);
	float n = texture(surface_noise, w * 0.45 + o).a * 0.6 + texture(surface_noise, w * 1.3 + o.yx + age * 0.05).a * 0.4;
	// the older, the more holes
	float body = smoothstep(0.0, 0.45, (1.0 - r) + (n - 0.5) * 1.5 - 0.30 * age);
	float a = COLOR.a * body * (1.0 - r * r);
	float z = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	vec4 p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, z, 1.0);
	if (z > 0.0) a *= clamp((VERTEX.z - p.z / p.w) / 0.5, 0.0, 1.0);
	a *= smoothstep(0.6, 2.2, -VERTEX.z);
	ALBEDO = COLOR.rgb * (0.82 + 0.36 * n);
	ROUGHNESS = 1.0;
	// round, and half of its light comes from above
	vec3 up = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	NORMAL = normalize(vec3(c + (n - 0.5) * 0.8, sqrt(max(0.05, 1.0 - r * r))) * 0.7 + up * 0.6);
	BACKLIGHT = COLOR.rgb * 0.35;
	ALPHA = a;
}
