// Hedges and the plants in pots (world/road_plants.gd): leafy cards as in tree_leaves.gdshader, but placed by InstanceChunk like everything else of
// the packages: INSTANCE_CUSTOM: from, to (m) of this level, HEDGE: kind of hedge and its tint after the point, how far its tile is drawn.
// COLOR: shade, metres to the twig's foot, 1 for the dark inside of a hedge (0.4: its farthest level), sway.
#include "res://shaders/tree.gdshaderinc"
#include "res://shaders/fade.gdshaderinc"
#include "res://shaders/headlight.gdshaderinc"
#include "res://shaders/light_field.gdshaderinc"

#ifdef HEDGE
uniform sampler2D albedo_0 : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D albedo_1 : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D albedo_2 : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D albedo_3 : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D normal_0 : hint_normal, filter_linear_mipmap, repeat_disable;
uniform sampler2D normal_1 : hint_normal, filter_linear_mipmap, repeat_disable;
uniform sampler2D normal_2 : hint_normal, filter_linear_mipmap, repeat_disable;
uniform sampler2D normal_3 : hint_normal, filter_linear_mipmap, repeat_disable;
instance uniform float run = -1.0;     // of a single one that is no instance (Breaking)
varying flat float kind;
#else
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_disable;
#endif
uniform float through = 0.45;          // light that comes through the leaves

varying flat vec3 change;
varying vec2 rel;
varying vec3 place;
varying vec3 soft;
varying vec3 across;

void vertex() {
	change = vec3(1.0, 0.0, INSTANCE_CUSTOM.w);
	float d = distance(MODEL_MATRIX[3].xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
	vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float t = wave_clock * 0.0163624617;
	vec3 s = vec3(sin(t * 173.0 + at.x * 5.1), sin(t * 211.0 + at.z * 4.7), sin(t * 149.0 + at.y * 5.3)) * 0.05 * min(COLOR.g, 0.4) * COLOR.a;
	VERTEX += s * mat3(MODEL_MATRIX) / dot(MODEL_MATRIX[1].xyz, MODEL_MATRIX[1].xyz);
	if (INSTANCE_CUSTOM.x + INSTANCE_CUSTOM.y > 0.0) {
		vec2 span = INSTANCE_CUSTOM.xy * detail;
		if (span.x > 0.0) change.x = smoothstep(span.x * 0.9, span.x * 1.1, d);
		if (span.y > 0.0) change.y = smoothstep(span.y * 0.9, span.y * 1.1, d);
		if (change.x <= 0.0 || change.y >= 1.0) VERTEX = vec3(0.0);
	}
#ifdef HEDGE
	kind = run >= 0.0 ? run : INSTANCE_CUSTOM.z;
#endif
	place = at;
	rel = at.xz - MAIN_CAM_INV_VIEW_MATRIX[3].xz;
	soft = normalize((MODELVIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	across = normalize((MODELVIEW_MATRIX * vec4(TANGENT, 0.0)).xyz);
	fade = 1.0;
	seed = 0.0;
}

void fragment() {
	if (change.x < 1.0 || change.y > 0.0 || change.z > 0.0) {
		float g = fade_grain(FRAGCOORD.xy);
		if (g < change.y || g >= change.x || change.z > 0.0 && (change.z > 1000.0 ? fade_far(fade_patch(place.xz), FRAGCOORD.xy) : g) < tile_fade(rel, change.z)) discard;
	}
	vec4 c;
	vec3 m;
	vec2 size;
	vec3 tint = vec3(1.0);
#ifdef HEDGE
	float k = floor(kind), f = fract(kind);
	bool plain = COLOR.b > 0.25 && COLOR.b < 0.5;       // the farthest level: its skin in the mean colour
	// flat, so the same for the four pixels of a quad
	if (k < 0.5) {
		c = plain ? textureLod(albedo_0, vec2(0.5), 9.0) : texture(albedo_0, UV, -0.6);
		m = texture(normal_0, UV, -0.6).rgb;
	} else if (k < 1.5) {
		c = plain ? textureLod(albedo_1, vec2(0.5), 9.0) : texture(albedo_1, UV, -0.6);
		m = texture(normal_1, UV, -0.6).rgb;
	} else if (k < 2.5) {
		c = plain ? textureLod(albedo_2, vec2(0.5), 9.0) : texture(albedo_2, UV, -0.6);
		m = texture(normal_2, UV, -0.6).rgb;
		c.rgb *= vec3(1.30, 1.45, 1.10);     // thuja: the cypress picture, greener
	} else {
		c = plain ? textureLod(albedo_3, vec2(0.5), 9.0) : texture(albedo_3, UV, -0.6);
		m = texture(normal_3, UV, -0.6).rgb;
	}
	size = vec2(textureSize(albedo_0, 0));
	tint = mix(0.80, 1.12, f) * mix(vec3(0.92, 1.0, 0.95), vec3(1.05, 1.0, 0.88), fract(f * 7.3));
#else
	c = texture(albedo_tex, UV, -0.6);
	m = texture(normal_tex, UV, -0.6).rgb;
	size = vec2(textureSize(albedo_tex, 0));
#endif
#ifdef HEDGE
	if (plain) {
		c = vec4(c.rgb * 0.75, 1.0);
		m = vec3(0.5, 0.5, 1.0);
	}
#endif
	bool inside = COLOR.b > 0.5;
	vec3 col = c.rgb * tint;
	vec3 n = normalize(soft);
	if (inside) {
		col = vec3(0.018, 0.024, 0.010);
		c.a = 1.0;
	}
	ALBEDO = col * LEAF_LIFT * mix(0.70, 1.0, COLOR.r);
	ALPHA = c.a;
	ALPHA_SCISSOR_THRESHOLD = 0.50;
	ALPHA_ANTIALIASING_EDGE = 0.3;
	ALPHA_TEXTURE_COORDINATE = UV * size;
	if (!inside) {
#ifdef HEDGE
		if (!plain)
#endif
		// a card seen from its edge is a line of leaves and flowers in a row
		c.a *= smoothstep(0.06, 0.30, abs(dot(normalize(cross(dFdx(VERTEX), dFdy(VERTEX))), normalize(VERTEX))));
		ALPHA = c.a;
		vec3 t = normalize(across - n * dot(across, n));
		m = m * 2.0 - 1.0;
		n = normalize(n + (t * m.x + cross(n, t) * m.y) * 0.9);
		BACKLIGHT = col * (c.r > c.g * 1.3 ? vec3(0.45) : vec3(0.95, 1.0, 0.45)) * through * COLOR.r;     // not through flowers: they stay pink
	}
	NORMAL = n;
	AO = mix(0.15, 0.9, COLOR.r) * texture(rt_ao, SCREEN_UV).r;
	AO_LIGHT_AFFECT = 0.45;
	ROUGHNESS = 0.55;
	SPECULAR = 0.14;
	ALBEDO *= in_beam(place, normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz));
	LIGHT_OF_THE_PLACE(place)
}
