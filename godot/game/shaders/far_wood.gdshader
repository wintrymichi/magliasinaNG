shader_type spatial;
render_mode cull_disabled, skip_vertex_transform;
// A tree of the far woods, beyond the real tiles' trees: as tree_far.gdshader, with one picture and not the mixture of two, and without its
// softened edges: nobody sees them on a tree of some pixels, and they cost a third of what the far trees take.
#include "res://shaders/tree.gdshaderinc"
#include "res://shaders/fade.gdshaderinc"
#include "res://shaders/far_wood.gdshaderinc"

uniform sampler2DArray albedo_tex : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2DArray normal_tex : filter_linear_mipmap, repeat_disable;
uniform float through = 0.72;
uniform float last = 1536.0;           // m: to here the real trees are drawn

varying flat float layer;
varying flat float comes;              // 0: not yet, the real one is there; 1: all of it
varying flat float clump;
varying flat vec2 pick;
varying flat vec2 spin;                // sine and cosine of its turn

void vertex() {
	FarTree t;
	vec3 p = vec3(0.0);
	NORMAL = vec3(0.0, 0.0, 1.0);
	comes = 0.0;
	if (far_tree(MODEL_MATRIX, INV_VIEW_MATRIX[3].xyz, t)) {
		comes = both ? tile_fade(t.root.xz - MAIN_CAM_INV_VIEW_MATRIX[3].xz, last) : 1.0;
		clump = fade_patch(t.root.xz);
		seed = t.seed;
		layer = t.kind.x;
		t.size *= wood_size(t.seed, distance(t.root, INV_VIEW_MATRIX[3].xyz));
		vec3 mid = t.root + vec3(0.0, t.kind.z * t.size, 0.0);
		vec3 to = normalize(INV_VIEW_MATRIX[3].xyz - mid);
		float high;
		pick = mod(tree_picture(to, t.turn, high), vec2(8.0, 3.0));
		spin = vec2(sin(t.turn), cos(t.turn));
		p = mid + (comes > 0.0 ? tree_corner(to, high, VERTEX.xy) * t.kind.y * t.size : vec3(0.0));
		NORMAL = mat3(VIEW_MATRIX) * to;
	}
	VERTEX = (VIEW_MATRIX * vec4(p, 1.0)).xyz;
	// all corners in one point: nothing is drawn
	POSITION = comes > 0.0 ? PROJECTION_MATRIX * vec4(VERTEX, 1.0) : vec4(0.0, 0.0, -2.0, 1.0);
}

void fragment() {
	if (comes < 1.0 && fade_far(clump, FRAGCOORD.xy) >= comes) discard;
	vec2 cell = vec2(1.0 / 8.0, 1.0 / 3.0);
	vec3 at = vec3((pick + clamp(UV, vec2(0.004), vec2(0.996))) * cell, layer);
	vec2 soft = cell * wood_soft(seed, -VERTEX.z);
	vec2 dx = dFdx(UV) * soft, dy = dFdy(UV) * soft;
	vec4 c = textureGrad(albedo_tex, at, dx, dy);
	vec4 n = textureGrad(normal_tex, at, dx, dy);
	vec2 px = vec2(textureSize(albedo_tex, 0).xy);
	float lod = 0.5 * log2(max(dot(dx * px, dx * px), dot(dy * px, dy * px)));
	c.rgb *= tree_tint(seed, -VERTEX.z) * among(seed, UV.y, -VERTEX.z);
	ALBEDO = c.rgb * LEAF_LIFT;
	ALPHA = c.a * (1.0 + max(lod, 0.0) * 0.25);
	ALPHA_SCISSOR_THRESHOLD = 0.42;
	vec3 m = n.rgb * 2.0 - 1.0;
	NORMAL = wood_round(seed, UV, -VERTEX.z, normalize(mat3(VIEW_MATRIX) * vec3(m.x * spin.y + m.z * spin.x, m.y, m.z * spin.y - m.x * spin.x)));
	AO = mix(0.12, 0.85, n.a);
	AO_LIGHT_AFFECT = 0.55;
	ROUGHNESS = 0.75;
	SPECULAR = 0.08;
	BACKLIGHT = c.rgb * vec3(0.95, 1.0, 0.45) * through * n.a;
	EMISSION = leaf_glow(c.rgb, -normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz), n.a);
}
