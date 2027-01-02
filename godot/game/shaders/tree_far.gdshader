shader_type spatial;
render_mode cull_disabled, alpha_to_coverage, skip_vertex_transform;
// A tree far away: one upright picture, taken beforehand of the near tree from 8 sides and 3 heights (tools/build_trees.gd), turned to the camera.
// INSTANCE_CUSTOM: seed, layer, height of the picture (m), 0. The picture is 3 wide to 4 high.
#include "res://shaders/tree.gdshaderinc"
#include "res://shaders/light_field.gdshaderinc"
#include "res://shaders/fade.gdshaderinc"

uniform sampler2DArray albedo_tex : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2DArray normal_tex : filter_linear_mipmap, repeat_disable;
uniform float through = 0.72;
uniform float last = 1536.0;           // m: the woods' tiles are drawn so far

varying flat float layer;
varying flat float gone;
varying flat float clump;
varying flat vec3 pick;                // side, part of the next side, row
varying flat mat3 turn;

const float FILL_FROM = 170.0;
const float FILL_TO = 260.0;
const float ROWS_AT[3] = float[](3.0, 27.0, 55.0);

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	float d = distance(root, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
	// what only fills a wood from afar comes later than the others' pictures
	fade = INSTANCE_CUSTOM.x < 4.0 ? smoothstep(FADE_FROM, mix(FADE_FROM, FADE_TO, 0.6), d / detail) : smoothstep(FILL_FROM, FILL_TO, d / detail);
	gone = tile_fade(root.xz - MAIN_CAM_INV_VIEW_MATRIX[3].xz, last);
	clump = fade_patch(root.xz);
	seed = INSTANCE_CUSTOM.x;
	layer = INSTANCE_CUSTOM.y;
	float size = length(MODEL_MATRIX[1].xyz);
	float shown = size * wood_size(seed, d);
	float h = INSTANCE_CUSTOM.z * shown;
	vec3 mid = root + vec3(0.0, INSTANCE_CUSTOM.w * shown, 0.0);
	// the sun's shadow is drawn without perspective
	vec3 to = PROJECTION_MATRIX[3][3] > 0.5 ? INV_VIEW_MATRIX[2].xyz : normalize(INV_VIEW_MATRIX[3].xyz - mid);
	mat3 spin = mat3(MODEL_MATRIX) / size;
	vec3 local = to * spin;
	float side = fract(atan(local.x, local.z) / TAU + 1.0) * 8.0;
	pick.x = floor(side);
	pick.y = side - pick.x;
	float high = degrees(asin(clamp(local.y, -1.0, 1.0)));
	pick.z = high < 15.0 ? 0.0 : (high < 41.0 ? 1.0 : 2.0);
	vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), to));
	// the picture stands as steep as it was taken
	float e = radians(clamp(high, 0.0, 60.0));
	vec3 flat_to = normalize(vec3(to.x, 0.0, to.z));
	vec3 up = normalize(vec3(0.0, cos(e), 0.0) - flat_to * sin(e));
	vec3 p = mid + (right * VERTEX.x * 0.75 + up * VERTEX.y) * h;
	// in the sun's shadow map the picture stands behind the tree: or it would cut the one that is seen in two
	if (PROJECTION_MATRIX[3][3] > 0.5) p -= to * h * 0.36;
	if (fade <= 0.0 || gone >= 1.0) p = root;
	turn = mat3(VIEW_MATRIX) * spin;
	VERTEX = (VIEW_MATRIX * vec4(p, 1.0)).xyz;
	POSITION = PROJECTION_MATRIX * vec4(VERTEX, 1.0);
	NORMAL = mat3(VIEW_MATRIX) * to;
}

void fragment() {
	float g = grain(FRAGCOORD.xy);
	if (fade < 1.0 && fade <= 1.0 - g || fade_far(clump, FRAGCOORD.xy) < gone) discard;
	float soft = wood_soft(seed, -VERTEX.z);
	vec2 dx = dFdx(UV) * soft, dy = dFdy(UV) * soft;
	vec2 cell = vec2(1.0 / 8.0, 1.0 / 3.0);
	float s2 = mod(pick.x + 1.0, 8.0);
	vec2 in_cell = clamp(UV, vec2(0.004), vec2(0.996));
	vec3 a = vec3((vec2(pick.x, pick.z) + in_cell) * cell, layer);
	vec3 b = vec3((vec2(s2, pick.z) + in_cell) * cell, layer);
	float k = smoothstep(0.25, 0.75, pick.y);
	vec4 ca = textureGrad(albedo_tex, a, dx * cell, dy * cell);
	vec4 cb = textureGrad(albedo_tex, b, dx * cell, dy * cell);
	vec4 na = textureGrad(normal_tex, a, dx * cell, dy * cell);
	vec4 nb = textureGrad(normal_tex, b, dx * cell, dy * cell);
	float al = mix(ca.a, cb.a, k);
	vec3 c = mix(ca.rgb * ca.a, cb.rgb * cb.a, k) / max(al, 0.001);
	vec4 n = mix(na, nb, k);
	vec2 px = vec2(textureSize(albedo_tex, 0).xy) * cell;
	float lod = 0.5 * log2(max(dot(dx * px, dx * px), dot(dy * px, dy * px)));
	c *= tree_tint(seed, -VERTEX.z) * among(seed, UV.y, -VERTEX.z);
	ALBEDO = c * LEAF_LIFT;
	ALPHA = al * (1.0 + max(lod, 0.0) * 0.25);
	ALPHA_SCISSOR_THRESHOLD = 0.42;
	ALPHA_ANTIALIASING_EDGE = 0.3;
	ALPHA_TEXTURE_COORDINATE = UV * px;
	NORMAL = wood_round(seed, UV, -VERTEX.z, normalize(turn * (n.rgb * 2.0 - 1.0)));
	AO = mix(0.12, 0.85, n.a) * texture(rt_ao, SCREEN_UV).r;
	AO_LIGHT_AFFECT = 0.55;
	ROUGHNESS = 0.75;
	SPECULAR = 0.08;
	BACKLIGHT = c * vec3(0.95, 1.0, 0.45) * through * n.a;
	EMISSION = leaf_glow(c, -normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz), n.a);
	LIGHT_OF_THE_PLACE((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz)
}
