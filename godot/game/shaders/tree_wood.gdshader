shader_type spatial;
#include "res://shaders/tree.gdshaderinc"
#include "res://shaders/light_field.gdshaderinc"
#include "res://shaders/headlight.gdshaderinc"

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform int bake = 0;

varying vec3 own;
varying float up;

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	float d = distance(root, MAIN_CAM_INV_VIEW_MATRIX[3].xyz) / detail;
	seed = INSTANCE_CUSTOM.x;
	fade = 1.0;
	up = VERTEX.y;
	own = NORMAL;
	if (bake == 0) {
		fade = 1.0 - smoothstep(mix(FADE_FROM, FADE_TO, 0.4), FADE_TO, d);      // the flat picture is nearly there by then
		if (INSTANCE_CUSTOM.w > 0.0) fade = 1.0 - smoothstep(INSTANCE_CUSTOM.w * 0.7, INSTANCE_CUSTOM.w, d);
		float k = smoothstep(CUSTOM0.w - 0.07, CUSTOM0.w, IN_SHADOW_PASS ? SHADE_KEEP : keep_at(d));
		if (d < INSTANCE_CUSTOM.y || d >= INSTANCE_CUSTOM.z) {
			VERTEX = vec3(0.0);
		} else {
			VERTEX = mix(CUSTOM0.xyz, VERTEX, k);
			float size = length(MODEL_MATRIX[1].xyz);
			VERTEX += sway(root, clamp(CUSTOM0.y / 25.0, 0.0, 1.0), CUSTOM0.y * size + 5.0) * 2.0 * mat3(MODEL_MATRIX) / (size * size);
		}
	}
}

void fragment() {
	if (fade < 1.0 && fade <= grain(FRAGCOORD.xy)) discard;
	vec3 c = texture(albedo_tex, UV).rgb;
	float s = bake > 0 ? 1.0 : mix(0.78, 1.12, fract(seed * 5.3));
	// green and dark at the foot
	c *= mix(vec3(0.62, 0.72, 0.52), vec3(1.0), smoothstep(0.0, 1.6, up));
	ALBEDO = c * s;
	if (bake == 0) ALBEDO *= in_beam((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz, normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz));
	NORMAL_MAP = texture(normal_tex, UV).rgb;
	NORMAL_MAP_DEPTH = 1.3;
	AO = mix(0.6, 1.0, smoothstep(-0.1, 0.6, up)) * texture(rt_ao, SCREEN_UV).r;
	ROUGHNESS = 0.88;
	SPECULAR = 0.25;
	if (bake == 1) {
		ALBEDO = vec3(0.0);
		EMISSION = c;
	} else if (bake == 2) {
		ALBEDO = vec3(0.0);
		EMISSION = normalize(own) * 0.5 + 0.5;
	} else if (bake == 3) {
		ALBEDO = vec3(0.0);
		EMISSION = vec3(0.75);
	}
	LIGHT_OF_THE_PLACE((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz)
}
