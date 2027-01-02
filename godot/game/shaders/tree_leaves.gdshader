shader_type spatial;
render_mode cull_disabled, alpha_to_coverage;
#include "res://shaders/tree.gdshaderinc"
#include "res://shaders/light_field.gdshaderinc"

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_disable;
uniform float through = 0.72;          // light that comes through the leaves
uniform vec3 look : source_color = vec3(1.0);   // of a bush that borrows a tree's leaves (TreeLibrary.LOOKS)
uniform int bake = 0;                  // 1: colour, 2: normal and shade, for the flat pictures (tools/build_trees.gd)

varying vec3 soft;
varying vec3 across;
varying vec3 own;

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	float d = distance(root, MAIN_CAM_INV_VIEW_MATRIX[3].xyz) / detail;
	seed = INSTANCE_CUSTOM.x;
	fade = 1.0;
	if (bake == 0) {
		fade = 1.0 - smoothstep(mix(FADE_FROM, FADE_TO, 0.4), FADE_TO, d);      // the flat picture is nearly there by then
		if (INSTANCE_CUSTOM.w > 0.0) fade = 1.0 - smoothstep(INSTANCE_CUSTOM.w * 0.7, INSTANCE_CUSTOM.w, d);
		float keep = IN_SHADOW_PASS ? SHADE_KEEP : keep_at(d);
		float k = smoothstep(CUSTOM0.w - 0.07, CUSTOM0.w, keep) * pow(keep, IN_SHADOW_PASS ? -0.42 : -0.33) * 1.06;
		if (d < INSTANCE_CUSTOM.y || d >= INSTANCE_CUSTOM.z) k = 0.0;
		if (IN_SHADOW_PASS && sun_to.w > 0.0) k *= sun_gap(root, mat3(MODEL_MATRIX) * CUSTOM0.xyz);
		VERTEX = mix(CUSTOM0.xyz, VERTEX, k);
		vec3 at = root + CUSTOM0.xyz;
		float size = length(MODEL_MATRIX[1].xyz);
		vec3 s = sway(root, clamp(CUSTOM0.y / 25.0, 0.0, 1.0), CUSTOM0.y * size + 5.0) * 2.0;
		float t = wave_clock * 0.0163624617;
		s += vec3(sin(t * 173.0 + at.x * 2.1 + CUSTOM0.w * 40.0), sin(t * 211.0 + at.z * 1.7 + CUSTOM0.w * 60.0), sin(t * 149.0 + at.y * 2.3)) * 0.022 * COLOR.g;
		VERTEX += s * mat3(MODEL_MATRIX) / (size * size);
	}
	own = NORMAL;
	soft = normalize((MODELVIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	across = normalize((MODELVIEW_MATRIX * vec4(TANGENT, 0.0)).xyz);
}

// Near by the broadleaves are olive and a little darker than their photographs (the owner's second picture of Terrani). Conifers, dark already, stay.
// Goes out before the flat picture takes over, whose colours are those of the whole crown.
const float NEAR_GREY = 0.08;
const vec3 NEAR_TINT = vec3(0.93, 0.80, 0.76);

vec3 near_green(vec3 c, float away) {
	float l = dot(c, vec3(0.25, 0.65, 0.10));
	return mix(c, mix(c, vec3(l), NEAR_GREY) * NEAR_TINT, smoothstep(0.03, 0.09, l) * (1.0 - smoothstep(60.0, 135.0, away)));
}

void fragment() {
	// one step sharper than the engine would: small leaves ran together into green paper some 20 m away
	vec4 c = texture(albedo_tex, UV, -0.8) * vec4(look, 1.0);
	if (fade < 1.0 && fade <= grain(FRAGCOORD.xy)) discard;
	vec3 col = c.rgb * (bake > 0 ? vec3(1.0) : tree_tint(seed, -VERTEX.z));
	if (bake == 0) col = near_green(col, -VERTEX.z / detail);
	ALBEDO = col * LEAF_LIFT * mix(0.74, 1.0, COLOR.r);
	ALPHA = c.a;
	ALPHA_SCISSOR_THRESHOLD = 0.52;
	ALPHA_ANTIALIASING_EDGE = 0.3;
	ALPHA_TEXTURE_COORDINATE = UV * vec2(textureSize(albedo_tex, 0));
	vec3 m = texture(normal_tex, UV, -0.8).rgb * 2.0 - 1.0;
	vec3 n = normalize(soft);
	vec3 t = normalize(across - n * dot(across, n));
	NORMAL = normalize(n + (t * m.x + cross(n, t) * m.y) * 0.95);
	AO = mix(0.12, 0.85, COLOR.r) * texture(rt_ao, SCREEN_UV).r;
	AO_LIGHT_AFFECT = 0.55;
	ROUGHNESS = 0.62;
	SPECULAR = 0.10;
	BACKLIGHT = col * vec3(0.95, 1.0, 0.45) * through * COLOR.r;
	EMISSION = leaf_glow(col, -normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz), COLOR.r) * min(through, 1.0);
	if (bake > 0) EMISSION = vec3(0.0);
	if (bake == 1) {
		ALBEDO = vec3(0.0);
		EMISSION = c.rgb * mix(0.74, 1.0, COLOR.r);
	} else if (bake == 2) {
		ALBEDO = vec3(0.0);
		EMISSION = normalize(own) * 0.5 + 0.5;
	} else if (bake == 3) {
		ALBEDO = vec3(0.0);
		EMISSION = vec3(COLOR.r);
	}
	LIGHT_OF_THE_PLACE((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz)
}
