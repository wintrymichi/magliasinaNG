// A handful of drops in the air (boat/boat_spray.gd): a quad that looks at the camera, pulled along its flight, torn into threads and drops.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, specular_disabled, diffuse_lambert_wrap;

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
global uniform sampler2D surface_noise : filter_linear_mipmap, repeat_enable;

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
	vec2 w = mat2(turn, vec2(-turn.y, turn.x)) * c;
	vec2 o = vec2(seed * 7.3, seed * 3.1);
	float mist = texture(surface_noise, w * vec2(0.34, 0.16) + o).a;
	float drops = texture(surface_noise, w * vec2(1.6, 0.7) + o.yx).a * 0.45 + texture(surface_noise, w * 4.3 + o, 0.7).a * 0.55;
	float soft = smoothstep(1.0, 0.0, r + (mist - 0.5) * 1.8) * smoothstep(1.0, 0.7, r);
	// the older, the more it falls apart into drops
	float torn = smoothstep(0.40 + age * 0.22, 0.52 + age * 0.22, drops);
	float a = COLOR.a * soft * mix(0.35 + 0.65 * torn, torn, clamp(age * 1.6, 0.0, 1.0));
	float z = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	vec4 p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, z, 1.0);
	if (z > 0.0) a *= clamp((VERTEX.z - p.z / p.w) / 0.35, 0.0, 1.0);
	a *= smoothstep(0.5, 1.6, -VERTEX.z);
	ALBEDO = COLOR.rgb * 0.92;
	BACKLIGHT = vec3(0.25);
	ROUGHNESS = 1.0;
	ALPHA = a;
}
