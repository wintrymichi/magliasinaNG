shader_type spatial;
render_mode unshaded, blend_mul, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled, skip_vertex_transform;
stencil_mode read, write, compare_not_equal, 1;
// Shadows of the far woods' trees (far_wood.gdshader).
#include "res://shaders/fade.gdshaderinc"
#include "res://shaders/far_wood.gdshaderinc"
#include "res://shaders/tree_shadow.gdshaderinc"

void vertex() {
	FarTree t;
	dark = 0.0;
	part = 0.0;
	POSITION = vec4(0.0, 0.0, -2.0, 1.0);
	if (far_tree(MODEL_MATRIX, INV_VIEW_MATRIX[3].xyz, t)) {
		part = both ? tile_fade(t.root.xz - MAIN_CAM_INV_VIEW_MATRIX[3].xz, last) : 1.0;
		layer = t.kind.x;
		clump = fade_patch(t.root.xz);
		float how;
		vec2 seen;
		vec3 p = shadow_corner(t, VERTEX.xy, INV_VIEW_MATRIX[3].xyz, -(VIEW_MATRIX * vec4(t.root, 1.0)).z, how, seen);
		dark = how;
		pick = seen;
		VERTEX = (VIEW_MATRIX * vec4(p, 1.0)).xyz;
		if (part > 0.0 && dark > 0.02) POSITION = lift(VERTEX, PROJECTION_MATRIX);
	}
}

void fragment() {
	if (part < 1.0 && fade_far(clump, FRAGCOORD.xy) >= part) discard;
	vec2 cell = vec2(1.0 / 8.0, 1.0 / 3.0);
	float a = textureGrad(albedo_tex, vec3((pick + clamp(UV, vec2(0.004), vec2(0.996))) * cell, layer), dFdx(UV) * cell, dFdy(UV) * cell).a;
	if (a < 0.4) discard;
	ALBEDO = mix(vec3(1.0), vec3(0.38, 0.42, 0.50), dark);
}
