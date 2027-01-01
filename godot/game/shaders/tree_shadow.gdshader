shader_type spatial;
render_mode unshaded, blend_mul, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled, skip_vertex_transform;
stencil_mode read, write, compare_not_equal, 1;
// Shadows of the real tiles' trees from where the sun's shadow map ends (FarWood.shadows). An instance's transform holds no transform but numbers:
// size, turn, layer; height of the picture, slope of the ground east and south; height of the picture's middle; then the tree's foot.
#include "res://shaders/fade.gdshaderinc"
#include "res://shaders/far_wood.gdshaderinc"
#include "res://shaders/tree_shadow.gdshaderinc"

void vertex() {
	FarTree t;
	dark = 0.0;
	t.root = MODEL_MATRIX[3].xyz;
	t.size = MODEL_MATRIX[0].x;
	t.turn = MODEL_MATRIX[0].y;
	t.kind = vec4(MODEL_MATRIX[0].z, MODEL_MATRIX[1].x, MODEL_MATRIX[2].x, 1.0);
	t.slope = normalize(vec3(-MODEL_MATRIX[1].y, 1.0, -MODEL_MATRIX[1].z));
	part = 1.0 - tile_fade(t.root.xz - MAIN_CAM_INV_VIEW_MATRIX[3].xz, last);
	POSITION = vec4(0.0, 0.0, -2.0, 1.0);
	float depth = -(VIEW_MATRIX * vec4(t.root, 1.0)).z;
	if (part > 0.0 && depth > shadow_to * 0.8) {
		layer = t.kind.x;
		clump = fade_patch(t.root.xz);
		float how;
		vec2 seen;
		vec3 p = shadow_corner(t, VERTEX.xy, INV_VIEW_MATRIX[3].xyz, depth, how, seen);
		dark = how;
		pick = seen;
		VERTEX = (VIEW_MATRIX * vec4(p, 1.0)).xyz;
		if (dark > 0.02) POSITION = lift(VERTEX, PROJECTION_MATRIX);
	}
}

void fragment() {
	if (part < 1.0 && fade_far(clump, FRAGCOORD.xy) >= part) discard;
	vec2 cell = vec2(1.0 / 8.0, 1.0 / 3.0);
	float a = textureGrad(albedo_tex, vec3((pick + clamp(UV, vec2(0.004), vec2(0.996))) * cell, layer), dFdx(UV) * cell, dFdy(UV) * cell).a;
	if (a < 0.4) discard;
	ALBEDO = mix(vec3(1.0), vec3(0.38, 0.42, 0.50), dark);
}
