shader_type spatial;
// The far view: one colour a vertex, no texture. A cell of level 2 (4 x 4 tiles) is not drawn on the tiles that
// something finer covers: bit x + 4 y of `covered`, from the south-west (world/far_view.gd).

#include "res://shaders/fade.gdshaderinc"
#include "res://shaders/detail.gdshaderinc"
#include "res://shaders/mountain.gdshaderinc"

instance uniform int covered = 0;
// the real tile is there too: this one comes where that goes, up to `last` metres (0: the end of the real ground)
instance uniform bool both = false;
uniform float last = 0.0;
uniform bool wood = false;             // the woods: crowns from above on them (trees/make_far_wood.py)
uniform bool ground = false;           // the land itself: rock and alps as the near ground has them
uniform sampler2D crowns : filter_linear_mipmap_anisotropic, repeat_enable;
const vec3 WOOD_TONE = vec3(0.68, 0.70, 1.55);                  // the near trees' mean green over that of the packages
varying vec2 tile;
varying float water;
varying vec2 at;
varying vec2 rel;
varying float up_m;
varying vec3 lies;                     // the normal in the scene
global uniform sampler2D wave_normals : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
global uniform float wave_clock;

void vertex() {
	// the lakes have no mesh of their own out here: they are the level ground with their green (72, 90, 72 of 255)
	vec3 off = abs(COLOR.rgb - COLOR.g * vec3(0.8, 1.0, 0.8));
	water = NORMAL.y > 0.9998 && max(off.r, off.b) < 0.012 && COLOR.g > 0.29 && COLOR.g < 0.44 ? 1.0 : 0.0;
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz / 384.0;
	up_m = (MODEL_MATRIX * vec4(VERTEX, 1.0)).y;
	lies = NORMAL;
	rel = at * 384.0 - MAIN_CAM_INV_VIEW_MATRIX[3].xz;
	// sRGB, as the exporter writes them
	COLOR.rgb = mix(pow((COLOR.rgb + 0.055) / 1.055, vec3(2.4)), COLOR.rgb / 12.92, lessThan(COLOR.rgb, vec3(0.04045)));
	tile = vec2(VERTEX.x, -VERTEX.z) / 384.0;
	// meadows that look south are straw, as in terrain.gdshader (no noise out here); woods are darker, houses not green
	float meadow = smoothstep(0.07, 0.13, COLOR.g) * smoothstep(1.02, 1.12, COLOR.g / max(COLOR.r, 0.001)) * smoothstep(1.2, 1.5, COLOR.g / max(COLOR.b, 0.001)) * (1.0 - water);
	COLOR.a = meadow;
	COLOR.rgb = mix(COLOR.rgb, dot(COLOR.rgb, vec3(0.3, 0.6, 0.1)) * vec3(1.62, 1.27, 0.57), (ground ? 1.0 - alpine(up_m) : 1.0) * meadow * clamp((0.26 + 1.7 * NORMAL.z) * 1.5 - 0.25, 0.0, 0.8));
}

void fragment() {
	if (covered != 0) {
		ivec2 t = clamp(ivec2(floor(tile)), ivec2(0), ivec2(3));
		if ((covered >> (t.x + 4 * t.y) & 1) == 1) discard;
	}
	if (both && fade_far(fade_hill(at * TILE_M, up_m), FRAGCOORD.xy) >= fade_comes(tile_fade(rel, last > 0.0 ? last : view_m))) discard;
	ALBEDO = COLOR.rgb;
	ROUGHNESS = 0.95;
	SPECULAR = 0.2;
	if (wood) {
		vec3 c = texture(crowns, at).rgb;
		ALBEDO = COLOR.rgb * WOOD_TONE * (c.b / 0.51);
		NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(c.r - 0.5, 0.0, 0.5 - c.g, 0.0)).xyz * 1.6);
		BACKLIGHT = ALBEDO * vec3(0.95, 1.0, 0.45) * 0.45;
	}
	if (ground && water < 0.5) {
		float alp = alpine(up_m);
		// the map's rock out here is one grey (133, 133, 121); the woods' ground is darker
		float grey = smoothstep(0.10, 0.16, COLOR.g) * (1.0 - COLOR.a) * smoothstep(1500.0, 1800.0, up_m);
		float hill = max(grey, COLOR.a * alp);
		if (hill > 0.01) {
			vec3 nn = normalize(lies);
			vec2 m = vec2(at.x, at.y) * 384.0;
			vec2 map = on_the_map(m);
			vec3 p = vec3(m.x, up_m, -m.y);
			vec3 px = dFdx(p), py = dFdy(p);
			float lod = clamp(log2(max(sqrt(length(px) * length(py)), 1e-4) * 20.0), 0.0, 8.0);
			float rock = bare_rock(grey, nn.y, map, up_m, lod);
			vec3 rn = nn;
			vec3 c = vec3(0.0);
			if (rock < 1.0) c = alp_meadow(map, up_m, nn.z, lod) * (1.0 - rock);
			if (rock > 0.0) c += crag(p, map, px, py, nn, up_m, rn) * rock;
			ALBEDO = mix(ALBEDO, c, hill);
			NORMAL = normalize((VIEW_MATRIX * vec4(mix(nn, rn, rock * hill), 0.0)).xyz);
		}
	}
	if (ground && up_m > 1300.0) LIGHT_VERTEX = VERTEX + NORMAL * alpine(up_m) * shade_lift(length(VERTEX));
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
