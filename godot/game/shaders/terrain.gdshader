shader_type spatial;
// One 384 m tile. The mesh is a flat grid shared by all tiles; heights, normals and layers come from the tile's
// textures. Only tile coordinates are used (0..384), never the scene's or the world's: see world_origin.gd.

#include "res://shaders/fade.gdshaderinc"
#include "res://shaders/surface.gdshaderinc"
#include "res://shaders/light_field.gdshaderinc"
#include "res://shaders/detail.gdshaderinc"
#include "res://shaders/mountain.gdshaderinc"

global uniform float dark;                     // daylight.gd: 1 by night
uniform bool both = false;                                       // the far view has this tile too: change over to it
uniform sampler2D heights : filter_nearest, repeat_disable;      // 257 x 257, metres, row 0 = south
uniform sampler2D normals : filter_linear, repeat_disable;       // 257 x 257, x and z
uniform sampler2D soft_normals : filter_linear_mipmap, repeat_disable;   // the same picture with its small copies
uniform sampler2D layers : filter_nearest, repeat_disable;       // 258 x 258, one square of border; 255 = hole
uniform sampler2DArray albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 layer_tint[32] : source_color;
uniform float layer_repeat[32];                                  // repeats of the texture in a tile
uniform float layer_rough[32];
uniform int layer_kind[32];                                      // the kind of detail.gdshaderinc, -1: none
uniform float layer_verge[32];                                   // share of earth and grit on it (Surfaces.VERGES)
uniform float layer_dry[32];                                    // 1: a meadow, which turns to straw on slopes that look south
uniform float layer_wood[32];                                   // 1: under trees, which shade it where no shadow map reaches
uniform float layer_crag[32];                                   // 1: the map's bare rock, 0.85: its gravel, which is scree in the mountains
uniform float layer_alp[32];                                    // 1: rock or meadow, which up in the mountains run into each other
uniform int bed = -1;                                           // the layer under the lakes, Mud
uniform bool mountains = false;                                       // the tile reaches into the mountains or has bare rock: without it none of that is worked out
uniform float step_here = 1.0;                                   // samples between two vertices of this level
uniform sampler2D drops : filter_nearest, repeat_disable;        // how far down the vertices of steps 2, 4... go
uniform vec4 step_corners = vec4(1.0);                           // the coarsest tile at the corner SW, SE, NW, NE
uniform vec4 step_edges = vec4(1.0);                             // the same of the tile to the west, east, south, north

const float WOOD_SHADE = 0.13;                                   // light that is left under the crowns, from afar
const vec3 WOOD_GAPS = vec3(0.60, 1.0, 0.85);                    // farther still it is low leaves rather than litter: brown showed wherever a tree is missing

global uniform sampler2D rt_ao : hint_default_white, filter_linear, repeat_disable;   // see occlusion_effect.gd

varying vec2 rel;
varying vec2 place;                      // east and north in the scene
varying float up_m;                                              // above the sea
varying vec2 smp;                                                // samples from the south-west corner

void vertex() {
	vec2 s = round(UV * 256.0);
	// on an edge with a coarser tile, use only the vertices that tile has: no cracks
	if (s.x < 0.5 && step_edges.x > step_here) s.y = floor(s.y / step_edges.x) * step_edges.x;
	else if (s.x > 255.5 && step_edges.y > step_here) s.y = floor(s.y / step_edges.y) * step_edges.y;
	if (s.y < 0.5 && step_edges.z > step_here) s.x = floor(s.x / step_edges.z) * step_edges.z;
	else if (s.y > 255.5 && step_edges.w > step_here) s.x = floor(s.x / step_edges.w) * step_edges.w;
	smp = s;
	// the level whose height this vertex has: on an edge the coarser of the tiles that meet there
	float level = step_here;
	bool w = s.x < 0.5, e = s.x > 255.5, so = s.y < 0.5, n = s.y > 255.5;
	if ((w || e) && (so || n)) level = so ? (w ? step_corners.x : step_corners.y) : (w ? step_corners.z : step_corners.w);
	else if (w) level = max(level, step_edges.x);
	else if (e) level = max(level, step_edges.y);
	else if (so) level = max(level, step_edges.z);
	else if (n) level = max(level, step_edges.w);
	float h = texelFetch(heights, ivec2(s), 0).r;
	if (level > 1.5) {
		int st = int(level + 0.5);
		int row = st == 2 ? 0 : (st == 4 ? 129 : (st == 8 ? 194 : (st == 16 ? 227 : 244)));
		h -= texelFetch(drops, ivec2(s) / st + ivec2(0, row), 0).r;
	}
	VERTEX = vec3(s.x * 1.5, h, -s.y * 1.5);
	up_m = h;
	NORMAL = vec3(0.0, 1.0, 0.0);
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
	rel = place - MAIN_CAM_INV_VIEW_MATRIX[3].xz;
}

float place_hash(vec2 p) {
	vec3 q = fract(vec3(p.xyx) * 0.1031);
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
}

/// How yellow a meadow is, 0 to 1: the rule of the tall grass (grass.gdshader), so that the slopes stay straw beyond the last blades.
float straw(vec2 foot, float south) {
	vec2 p = foot * 0.045, i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float n = mix(mix(place_hash(i), place_hash(i + vec2(1.0, 0.0)), f.x), mix(place_hash(i + vec2(0.0, 1.0)), place_hash(i + vec2(1.0, 1.0)), f.x), f.y);
	return clamp((0.26 + 0.9 * (n - 0.5) + 1.7 * south) * 1.5 - 0.25, 0.0, 0.8);
}

vec4 layer_colour(int l, vec2 uv, vec2 dx, vec2 dy, float bare) {
	float r = layer_repeat[l];
	if (bare > 0.0 && layer_verge[l] > 0.0) {
		vec3 g = textureGrad(albedo, vec3(uv * r, float(l)), dx * r, dy * r).rgb * layer_tint[l].rgb;
		return vec4(mix(g, verge_colour(0.45 + 1.6 * cloud_at(uv * 384.0, 2.0, dx * 384.0, dy * 384.0), 1.0), bare), layer_rough[l]);
	}
	return vec4(textureGrad(albedo, vec3(uv * r, float(l)), dx * r, dy * r).rgb * layer_tint[l].rgb, layer_rough[l]);
}

vec4 layer_relief(int l, vec2 at, vec2 dx, vec2 dy, float bare) {
	int k = layer_kind[l];
	if (bare > 0.5 && layer_verge[l] > 0.0) k = 5;             // gravel
	return k < 0 ? vec4(0.0, 0.0, 0.0, 1.0) : surface_read(k, at, dx, dy);
}

vec4 layer_weather(int l) {
	int k = layer_kind[l];
	return k < 0 ? vec4(0.0) : SURFACE_WEATHER[k];
}

float layer_patch(int l) {
	int k = layer_kind[l];
	return k < 0 ? 0.0 : SURFACE_PATCH[k];
}

void fragment() {
	ivec2 sq = clamp(ivec2(floor(smp)), ivec2(0), ivec2(255));
	int here = int(texelFetch(layers, sq + 1, 0).r * 255.0 + 0.5);
	if (here == 255 || both && fade_far(mountains ? fade_hill(place, up_m) : fade_patch(place), FRAGCOORD.xy) < fade_goes(tile_fade(rel, view_m))) discard;
	vec2 uv = vec2(smp.x, 256.0 - smp.y) / 256.0;
	vec2 dx = dFdx(uv), dy = dFdy(uv);
	// the four squares round the point, blended between their middles
	vec2 q = smp + 0.5;
	ivec2 q0 = ivec2(floor(q));
	vec2 f = smoothstep(0.15, 0.85, fract(q));
	int l00 = int(texelFetch(layers, clamp(q0, ivec2(0), ivec2(257)), 0).r * 255.0 + 0.5);
	int l10 = int(texelFetch(layers, clamp(q0 + ivec2(1, 0), ivec2(0), ivec2(257)), 0).r * 255.0 + 0.5);
	int l01 = int(texelFetch(layers, clamp(q0 + ivec2(0, 1), ivec2(0), ivec2(257)), 0).r * 255.0 + 0.5);
	int l11 = int(texelFetch(layers, clamp(q0 + ivec2(1, 1), ivec2(0), ivec2(257)), 0).r * 255.0 + 0.5);
	l00 = l00 > 31 ? here : l00; l10 = l10 > 31 ? here : l10; l01 = l01 > 31 ? here : l01; l11 = l11 > 31 ? here : l11;
	vec4 c;
	vec4 d = vec4(0.0, 0.0, 0.0, 1.0);
	vec4 weather;
	float patches;
	vec2 at = uv * 384.0, mx = dx * 384.0, my = dy * 384.0;     // metres in the tile
	vec2 map = on_the_map(place);
	float near = relief_left(length(VERTEX));
	float bare = 0.0;
	// The grain between the blades comes again every 1.7 m. Beyond them a slope seen from the road was cloth, with its threads: there it has gone.
	float grain = 0.0;
	if (mountains && up_m > 1500.0) {
		float left = smoothstep(55.0, 20.0, length(rel));
		if (left > 0.0) grain = left * cloud_at(turned_a(map), 1.7, mx, my);
	}
	if (surface_on > 0.0) {
		float v = max(max(layer_verge[l00], layer_verge[l10]), max(layer_verge[l01], layer_verge[l11]));
		if (v > 0.0) bare = verge_at(v, at, mx, my) * surface_on;
	}
	bool alps = mountains && up_m > 1700.0 && min(min(layer_alp[l00], layer_alp[l10]), min(layer_alp[l01], layer_alp[l11])) > 0.5;
	if (alps) {
		// rock and meadow cover the map's own pictures here: none is read, only the grain (the colour stands below once more)
		c = vec4(vec3(0.085 * (1.0 + 1.1 * grain)), 0.95);
		weather = vec4(0.0);
		patches = 0.0;
		if (near > 0.0) d = layer_relief(here, at, mx, my, 0.0);
	} else if (l00 == l10 && l00 == l01 && l00 == l11) {
		c = layer_colour(l00, uv, dx, dy, bare);
		weather = layer_weather(l00);
		patches = layer_patch(l00);
		if (near > 0.0) d = layer_relief(l00, at, mx, my, bare);
	} else {
		weather = mix(mix(layer_weather(l00), layer_weather(l10), f.x), mix(layer_weather(l01), layer_weather(l11), f.x), f.y);
		patches = mix(mix(layer_patch(l00), layer_patch(l10), f.x), mix(layer_patch(l01), layer_patch(l11), f.x), f.y);
		if (near > 0.0) d = mix(mix(layer_relief(l00, at, mx, my, bare), layer_relief(l10, at, mx, my, bare), f.x),
				mix(layer_relief(l01, at, mx, my, bare), layer_relief(l11, at, mx, my, bare), f.x), f.y);
		c = mix(mix(layer_colour(l00, uv, dx, dy, bare), layer_colour(l10, uv, dx, dy, bare), f.x),
				mix(layer_colour(l01, uv, dx, dy, bare), layer_colour(l11, uv, dx, dy, bare), f.x), f.y);
	}
	if (mountains && !alps && up_m > 1500.0) {
		// towards 1700 m the map's own pictures go over into that grain: where the branch above began, a line ran along the slope at one height
		float over = smoothstep(1500.0, 1700.0, up_m) * mix(mix(layer_alp[l00], layer_alp[l10], f.x), mix(layer_alp[l01], layer_alp[l11], f.x), f.y);
		c = mix(c, vec4(vec3(0.085 * (1.0 + 1.1 * grain)), 0.95), over);
		weather *= 1.0 - over;
		patches *= 1.0 - over;
		d.w = mix(d.w, 1.0, over);
	}
	if (surface_on > 0.0 && !alps) {
		c.rgb *= mix(1.0, d.w, near);
		c.a += d.z * near;
		weather_add(weather * surface_on, patches * surface_on, turned_a(map), false, mx, my, c.rgb, c.a);
		c.a = clamp(c.a, 0.05, 1.0);
	}
	vec2 n = texture(normals, (smp + 0.5) / 257.0).rg;
	float alp = 0.0, crags = 0.0, low = 0.0, hill = 0.0, pixel = 1.0;
	if (mountains) {
		alp = alpine(up_m);
		crags = mix(mix(layer_crag[l00], layer_crag[l10], f.x), mix(layer_crag[l01], layer_crag[l11], f.x), f.y);
		low = mix(mix(crag_low(layer_crag[l00]), crag_low(layer_crag[l10]), f.x), mix(crag_low(layer_crag[l01]), crag_low(layer_crag[l11]), f.x), f.y);
		hill = mix(low, mix(mix(layer_alp[l00], layer_alp[l10], f.x), mix(layer_alp[l01], layer_alp[l11], f.x), f.y), alp);
		pixel = sqrt(length(mx) * length(my));
	}
	if (alp > 0.0 || low > 0.0) {
		// The heights of the mountains come from a grid of 2 m laid on ours of 1.5: every 6 m the slope swings, and far slopes had stripes like cloth.
		// One reading of the small copies of the picture takes the swing of four squares out, and more of it where a pixel is wider than a square.
		vec2 s1 = textureLod(soft_normals, (smp + 0.5) / 257.0, mix(1.5, 2.6, smoothstep(0.05, 1.5, pixel))).rg;
		n = mix(n, s1, max(alp, low));
	}
	float meadow = (1.0 - alp) * mix(mix(layer_dry[l00], layer_dry[l10], f.x), mix(layer_dry[l01], layer_dry[l11], f.x), f.y);
	if (meadow > 0.0) {
		// below the blades a little, all of it where they end
		float tone = dot(c.rgb, vec3(0.3, 0.6, 0.1));
		c.rgb = mix(c.rgb, tone * vec3(1.62, 1.27, 0.57), straw(smp * 1.5, n.y) * meadow * mix(0.35, 1.0, smoothstep(30.0, 75.0, length(rel))));
	}
	if (dark > 0.0) {
		// as the blades (grass.gdshader)
		float green = max(meadow, smoothstep(1.0, 1.15, c.g / max(c.r, 0.001)) * smoothstep(1.1, 1.4, c.g / max(c.b, 0.001)));
		c.rgb = mix(c.rgb, dot(c.rgb, vec3(0.3, 0.6, 0.1)) * vec3(0.66, 0.92, 0.42), dark * 0.85 * green);
	}
	float under = mix(mix(layer_wood[l00], layer_wood[l10], f.x), mix(layer_wood[l01], layer_wood[l11], f.x), f.y);
	if (under > 0.0) {
		// the closed crowns over it: from afar the ground between them lies in their shade, and bare rock is grey
		under *= smoothstep(30.0, 220.0, length(rel));
		c.rgb = mix(c.rgb, mix(c.rgb, vec3(dot(c.rgb, vec3(0.3, 0.6, 0.1))), 0.45) * WOOD_SHADE * mix(vec3(1.0), WOOD_GAPS, smoothstep(600.0, 1800.0, length(rel))), under);
	}
	vec3 nn = vec3(n.x, sqrt(max(0.0, 1.0 - dot(n, n))), n.y);
	vec3 rock_n = nn;
	float rock = 0.0;
	if (hill > 0.0) {
		float lod = clamp(log2(max(pixel, 1e-4) * 20.0), 0.0, 8.0);
		float bare = 1.0;
		if (alp > 0.0) {
			// the share of rock some metres round: the border of the map's squares gets wide, and outcrops and tufts cross it
			// (not from afar: there the border is a pixel or two)
			float round_it = 0.0, close = smoothstep(0.7, 0.35, pixel);
			for (int k = 0; k < 6 && close > 0.0; k++) {
				float a = float(k) * 2.4, r = 1.6 + float(k) * 0.9;
				int l = int(texelFetch(layers, clamp(ivec2(floor(smp + r * vec2(cos(a), sin(a)))) + 1, ivec2(0), ivec2(257)), 0).r * 255.0 + 0.5);
				round_it += l < 32 ? layer_crag[l] * 0.12 : 0.0;
			}
			round_it = mix(crags, crags * 0.28 + round_it, close);
			bare = mix(1.0, bare_rock(round_it, nn.y, map, up_m, lod), alp);
			vec3 g = bare < 1.0 ? alp_meadow(map, up_m, n.y, lod) : vec3(0.0);
			// the grain of the map's picture, in the colour of the alp; darker between the blades
			float tone = clamp(dot(c.rgb, vec3(0.3, 0.6, 0.1)) / 0.085, 0.55, 1.5);
			c = mix(c, vec4(g * mix(1.0, tone, 0.7), 0.95), hill * alp * (1.0 - bare));
		}
		rock = hill * bare;
		if (rock > 0.0) {
			vec3 p = vec3(at.x, up_m, -at.y);
			vec3 col = crag(p, map, vec3(mx.x, dFdx(up_m), -mx.y), vec3(my.x, dFdy(up_m), -my.y), nn, up_m, rock_n);
			c = mix(c, vec4(col, 0.92), rock);
		}
	}
	float pool = 0.0;
	if (mountains && up_m > 1300.0 && bed >= 0 && (l00 == bed || l01 == bed || l10 == bed || l11 == bed)) {
		// the small lakes of the mountains have no water of their own in the packages, only their bed as flat as the water was: still water, a dull mirror
		pool = mix(mix(float(l00 == bed), float(l10 == bed), f.x), mix(float(l01 == bed), float(l11 == bed), f.x), f.y);
		pool = smoothstep(0.35, 0.65, pool) * smoothstep(0.0100, 0.0030, 1.0 - nn.y) * smoothstep(1300.0, 1320.0, up_m);
		c = mix(c, vec4(0.010, 0.026, 0.028, 0.06), pool);
		rock *= 1.0 - pool;
		rock_n = mix(rock_n, vec3(0.0, 1.0, 0.0), pool);
		nn = mix(nn, vec3(0.0, 1.0, 0.0), pool);
		near *= 1.0 - pool;
	}
	ALBEDO = c.rgb;
	ROUGHNESS = c.a;
	SPECULAR = 0.25;
	AO = texture(rt_ao, SCREEN_UV).r;
	nn += vec3(d.x, 0.0, -d.y) * near;
	nn = mix(nn, rock_n, rock);
	NORMAL = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(nn, 0.0)).xyz);
	if (alp > 0.0) LIGHT_VERTEX = VERTEX + NORMAL * alp * shade_lift(length(VERTEX));
	if (wet > 0.0) {
		vec3 al = ALBEDO, m = NORMAL;
		float ro = ROUGHNESS, sp = SPECULAR;
		make_wet(place, open_sky((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz), nn.y, NORMAL, 0.25, al, ro, m, sp);
		ALBEDO = al; ROUGHNESS = ro; NORMAL = m; SPECULAR = sp;
	}
	LIGHT_OF_THE_PLACE((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz)
}
