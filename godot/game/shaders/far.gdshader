shader_type spatial;
// The far view: one colour a vertex, no texture. A cell of level 2 (4 x 4 tiles) is not drawn on the tiles that
// something finer covers: bit x + 4 y of `covered`, from the south-west (world/far_view.gd).

#include "res://shaders/fade.gdshaderinc"

instance uniform int covered = 0;
// the real tile is there too: this one comes where that goes, up to `last` metres (0: the end of the real ground)
instance uniform bool both = false;
uniform float last = 0.0;
uniform bool wood = false;             // the woods: crowns from above on them (trees/make_far_wood.py)
uniform sampler2D crowns : filter_linear_mipmap_anisotropic, repeat_enable;
const vec3 WOOD_TONE = vec3(1.25, 1.30, 0.95);                  // the near trees' mean green over that of the packages
varying vec2 tile;
varying float water;
varying vec2 at;
varying vec2 rel;
global uniform sampler2D wave_normals : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
global uniform float wave_clock;

void vertex() {
	// the lakes have no mesh of their own out here: they are the level ground with their green (72, 90, 72 of 255)
	vec3 off = abs(COLOR.rgb - COLOR.g * vec3(0.8, 1.0, 0.8));
	water = NORMAL.y > 0.9998 && max(off.r, off.b) < 0.012 && COLOR.g > 0.29 && COLOR.g < 0.44 ? 1.0 : 0.0;
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz / 384.0;
	rel = at * 384.0 - MAIN_CAM_INV_VIEW_MATRIX[3].xz;
	// sRGB, as the exporter writes them
	COLOR.rgb = mix(pow((COLOR.rgb + 0.055) / 1.055, vec3(2.4)), COLOR.rgb / 12.92, lessThan(COLOR.rgb, vec3(0.04045)));
	tile = vec2(VERTEX.x, -VERTEX.z) / 384.0;
	// meadows that look south are straw, as in terrain.gdshader (no noise out here); woods are darker, houses not green
	float meadow = smoothstep(0.07, 0.13, COLOR.g) * smoothstep(1.02, 1.12, COLOR.g / max(COLOR.r, 0.001)) * smoothstep(1.2, 1.5, COLOR.g / max(COLOR.b, 0.001)) * (1.0 - water);
	COLOR.rgb = mix(COLOR.rgb, dot(COLOR.rgb, vec3(0.3, 0.6, 0.1)) * vec3(1.62, 1.27, 0.57), meadow * clamp((0.26 + 1.7 * NORMAL.z) * 1.5 - 0.25, 0.0, 0.8));
}

void fragment() {
	if (covered != 0) {
		ivec2 t = clamp(ivec2(floor(tile)), ivec2(0), ivec2(3));
		if ((covered >> (t.x + 4 * t.y) & 1) == 1) discard;
	}
	if (both && fade_far(fade_patch(at * TILE_M), FRAGCOORD.xy) >= tile_fade(rel, last > 0.0 ? last : view_m)) discard;
	ALBEDO = COLOR.rgb;
	ROUGHNESS = 0.95;
	SPECULAR = 0.2;
	if (wood) {
		vec3 c = texture(crowns, at).rgb;
		ALBEDO = COLOR.rgb * WOOD_TONE * (c.b / 0.51);
		NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(c.r - 0.5, 0.0, 0.5 - c.g, 0.0)).xyz * 1.6);
		BACKLIGHT = ALBEDO * vec3(0.95, 1.0, 0.45) * 0.45;
	}
	float w = smoothstep(0.5, 0.9, water);
	if (w > 0.0) {
		ALBEDO = mix(ALBEDO, vec3(0.006, 0.024, 0.024), w);
		ROUGHNESS = mix(ROUGHNESS, 0.16, w);
		SPECULAR = mix(SPECULAR, 0.26, w);
		vec2 s = texture(wave_normals, at * 3.0 + vec2(1.0, 0.0) * wave_clock / 384.0).rg * 2.0 - 1.0
				+ texture(wave_normals, at.yx * 11.0 - vec2(3.0, 2.0) * wave_clock / 384.0).rg * 2.0 - 1.0;
		NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(s.x, 0.0, s.y, 0.0)).xyz * 0.035 * w);
	}
}
