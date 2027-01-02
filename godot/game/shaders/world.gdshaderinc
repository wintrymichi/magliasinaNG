// The look of everything in the packages except the ground. Our own shaders and not StandardMaterial3D: setting up one
// of those on a loading thread takes a lock that the main thread wants every frame, and the two can wait for each
// other for ever (docs/lezioni/godot.md).

#include "res://shaders/fade.gdshaderinc"
#include "res://shaders/surface.gdshaderinc"
#include "res://shaders/light_field.gdshaderinc"
#include "res://shaders/headlight.gdshaderinc"
#include "res://shaders/detail.gdshaderinc"
#include "res://shaders/house.gdshaderinc"
#include "res://shaders/home_light.gdshaderinc"
#include "res://shaders/roadwall.gdshaderinc"
#if defined(MANY) && !defined(BLEND) && !defined(SCISSOR)
#define SHOPS                          // only the packs of many materials have them
#include "res://shaders/shopwin.gdshaderinc"
#endif

#if defined(MANY) && !defined(TABLE_IN_VERTEX)
#define LATE                           // the pixels read the table, and only the row goes from the corners to them (--many=early: as before, to measure)
#endif
#ifdef MANY
// Many materials in one surface (tools/build_pack.gd): CUSTOM0 says which, `table` holds a row of numbers for each. Their
// pictures lie in arrays that all zones share, small (1024) and big (2048) ones; one set of its own a surface may have.
uniform sampler2D table : filter_nearest, repeat_disable;
uniform sampler2DArray albedo_small : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray albedo_big : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray normal_small : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray normal_big : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray orm_small : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray orm_big : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
#ifdef LATE
varying flat float row_of;
#else
varying flat vec4 tint;
varying flat vec4 numbers;             // roughness, metallic, cutoff, slope_earth (1) or the age of plaster (2 to 4)
varying flat vec4 pictures;            // albedo, normal, orm: -1 none, a layer, 1000 + a big layer, 2000 the surface's own; kind of surface
varying flat vec3 glow;
const float burns = 0.0;
#endif
#define roughness_k numbers.x
#define metallic_k numbers.y
#define cutoff numbers.z
#define has_normal (pictures.y > -0.5)
#define has_orm (pictures.z > -0.5)
#define surface int(round(pictures.w))
#define slope_earth (int(round(numbers.w)) == 1)
#define made (int(round(numbers.w)))
// `at` is flat, the same for the four pixels of a quad, so the card's own derivatives are right in the branches too. Real branches and not ?:, or a card may read all three
#ifdef ONE_ARRAY
#define PICK(to, at, small, big, own) to = texture(small, vec3(uv, mod(at, 1000.0)));          // wrong pictures, to measure what the choice costs (--many=small)
#else
#define PICK(to, at, small, big, own) if (at < 999.5) { to = texture(small, vec3(uv, at)); } else if (at < 1999.5) { to = texture(big, vec3(uv, at - 1000.0)); } else { to = texture(own, uv); }
#endif
#else
uniform vec4 tint : source_color = vec4(1.0);
#endif
uniform sampler2D albedo_tex : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D orm_tex : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
#if !defined(BLEND) && !defined(SCISSOR)
#define STONES                         // `made` 7: setts, 8: cobbles (Surfaces.AGES), laid by stones_uv
#define STONE(to, at, small, big, own) if (at < 999.5) { to = textureGrad(small, vec3(uv, at), sx, sy); } else if (at < 1999.5) { to = textureGrad(big, vec3(uv, at - 1000.0), sx, sy); } else { to = textureGrad(own, uv, sx, sy); }
#endif
#ifndef MANY
uniform bool has_normal = false;
uniform bool has_orm = false;
uniform bool vertex_colour = false;
uniform float roughness_k = 0.9;
uniform float metallic_k = 0.0;
uniform float cutoff = 0.5;
#endif
global uniform vec4 headlight;         // the car's place in the scene (x, z) and its heading, 2 long with the high beam; no heading: headlights off
// ray traced ambient occlusion (world/occlusion_effect.gd), white without it
global uniform sampler2D rt_ao : hint_default_white, filter_linear, repeat_disable;
#ifndef MANY
uniform vec3 glow : source_color = vec3(0.0);
uniform float burns = 0.0;             // shines by day and night (Surfaces.BURNS)
uniform vec2 uv_scale = vec2(1.0);
uniform int surface = -1;              // the kind of detail.gdshaderinc, set by world/surfaces.gd; -1: none
uniform int made = 0;                  // of plaster: 2 to 4, how old the house is (Surfaces.AGES)
uniform bool slope_earth = false;      // steep parts are the side of a road and show earth
#endif

// the player's choices: how far the verge grass goes, and where the detail levels change (InstanceChunk.apply)
global uniform float grass;
global uniform float detail;

// drawn up to so many metres from the car (whole tiles), 0: no end. Of repeated things in INSTANCE_CUSTOM.w
instance uniform float last = 0.0;
// a whole mesh with detail levels: its middle (w 1), and from where to where this level is drawn
instance uniform vec4 whole = vec4(0.0);
instance uniform vec2 whole_span = vec2(0.0);
// of a mesh that holds the last level of many pieces (godot/export/join_far.py): a bit for each that is also drawn near, as its finer levels are away (Levels)
instance uniform ivec4 stand_in = ivec4(0);

#ifndef LATE
varying vec4 vcol;
#endif
varying flat vec3 change;              // how far the coarser level has come, how far this one has gone, last
varying vec2 rel;
varying vec3 place;
varying vec2 marks;                    // of a wall: metres over the ground and under its top, -100: not known

// sRGB, as the exporter writes them
vec4 vertex_colour_of(vec4 c) {
	c = clamp(c, 0.0, 1.0);                    // at the edge of a tiny triangle a pixel reads beyond its corners (MSAA), and the power makes thousands of it
	return vec4(mix(pow((c.rgb + 0.055) / 1.055, vec3(2.4)), c.rgb / 12.92, lessThan(c.rgb, vec3(0.04045))), c.a);
}

void vertex() {
#ifdef LATE
	row_of = round(CUSTOM0.x * 255.0) + 256.0 * round(CUSTOM0.y * 255.0);
#else
#ifdef MANY
	vec2 uv_scale = vec2(1.0);
	bool vertex_colour = false;
#ifndef SCISSOR
	if (!IN_SHADOW_PASS)                   // a solid thing's shadow asks nothing of its material
#endif
	{
		int row = int(round(CUSTOM0.x * 255.0)) + 256 * int(round(CUSTOM0.y * 255.0));
		tint = texelFetch(table, ivec2(0, row), 0);
		numbers = texelFetch(table, ivec2(1, row), 0);
		pictures = texelFetch(table, ivec2(2, row), 0);
		vec4 more = texelFetch(table, ivec2(3, row), 0);
		glow = texelFetch(table, ivec2(4, row), 0).rgb;
		uv_scale = more.xy;
		vertex_colour = more.z > 0.5;
	}
#endif
	UV *= uv_scale;
#endif
	// repeated things: this one may be too near or too far for this detail level (InstanceChunk.lod)
	change = vec3(1.0, 0.0, max(last, INSTANCE_CUSTOM.w));
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	rel = place.xz - MAIN_CAM_INV_VIEW_MATRIX[3].xz;
	// UV2 (FORMAT.md, "Cells and houses"). x: the middle of the house it belongs to, and the number of the piece; y: the middle of the piece and its distance
	float own = -1.0;
	int piece = 0;
	vec3 mid = whole.xyz;
	float whole_from = whole_span.x * detail;
	bool stands_in = false;
	if (UV2.x >= 65536.0) {
		int code = int(UV2.x);
		if ((code & 65535) != 65535) {
			own = house_grain(code & 65535);
			vec2 off = vec2(float(code & 255), float(code >> 8 & 255)) * 1.5 - place.xz;
			rel += off - TILE_M * round(off / TILE_M);
		}
		piece = int(UV2.y);
		if (piece > 0) {
			mid = vec3(float(piece & 63), float(piece >> 6 & 63), float(piece >> 12 & 63)) * 8.0 + vec3(-60.0, 0.0, -444.0);
			whole_from = float(piece >> 18) * 24.0 * detail;
			int n = (code >> 16) - 1;
			int bits = n < 64 ? (n < 32 ? stand_in.x : stand_in.y) : (n < 96 ? stand_in.z : stand_in.w);		// not stand_in[n >> 5]: Godot's shader optimizer gives up on it
			stands_in = (bits >> (n & 31) & 1) != 0;
		}
	}
	if (INSTANCE_CUSTOM.x + INSTANCE_CUSTOM.y > 0.0) {
		float d = distance(MODEL_MATRIX[3].xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
		vec2 span = INSTANCE_CUSTOM.xy * (INSTANCE_CUSTOM.z > 0.0 ? grass : detail);
		if (INSTANCE_CUSTOM.z > 0.0) {
			VERTEX *= clamp((span.y - d) / INSTANCE_CUSTOM.z, 0.0, 1.0);
		} else {
			// a tenth of the distance before and behind the change, both levels are there (InstanceChunk.apply)
			if (span.x > 0.0) change.x = smoothstep(span.x * 0.9, span.x * 1.1, d);
			if (span.y > 0.0) change.y = smoothstep(span.y * 0.9, span.y * 1.1, d);
			if (change.x <= 0.0 || change.y >= 1.0) VERTEX = vec3(0.0);
		}
	}
	if (whole.w > 0.0) {
		float d = distance((MODEL_MATRIX * vec4(mid, 1.0)).xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
		if (whole_from > 0.0 && !stands_in) change.x = smoothstep(whole_from * 0.9, whole_from * 1.1, d);
		if (whole_span.y > 0.0) change.y = smoothstep(whole_span.y * detail * 0.9, whole_span.y * detail * 1.1, d);
	}
	if (own >= 0.0) {
		// a house is there as a whole or not at all: pixel by pixel its window frames far away were a cloud of white dots. Only what gives way to
		// its likeness of the far view goes in the pattern that has there.
		bool near_end = change.z > 0.0 && change.z <= 1000.0;
		if (own < change.y || own >= change.x || near_end && own < tile_fade(rel, change.z)) VERTEX = vec3(0.0);
		change = vec3(1.0, 0.0, near_end ? 0.0 : change.z);
		rel = place.xz - MAIN_CAM_INV_VIEW_MATRIX[3].xz;
	} else if (piece > 0 && (change.x <= 0.0 || change.y >= 1.0)) {
		VERTEX = vec3(0.0);
	}
	marks = vec2(-100.0);
#ifdef MANY
	if (CUSTOM0.z > 0.0) marks = CUSTOM0.zw * 255.0 / 8.0 - vec2(4.0, 0.0);
#endif
#ifndef LATE
	vcol = vec4(1.0);
	if (vertex_colour) {
		vcol = vertex_colour_of(COLOR);
	}
#endif
}

void fragment() {
	if (change.x < 1.0 || change.y > 0.0 || change.z > 0.0) {
		float g = fade_grain(FRAGCOORD.xy);
		if (g < change.y || g >= change.x || change.z > 0.0 && (change.z > 1000.0 ? fade_far(fade_patch(place.xz), FRAGCOORD.xy) : g) < tile_fade(rel, change.z)) discard;
	}
#ifdef LATE
	int row = int(round(row_of));
	vec4 tint = texelFetch(table, ivec2(0, row), 0);
	vec4 numbers = texelFetch(table, ivec2(1, row), 0);
	vec4 pictures = texelFetch(table, ivec2(2, row), 0);
	vec4 more = texelFetch(table, ivec2(3, row), 0);
	float burns = more.w;
	vec3 glow = lamps > 0.0 ? texelFetch(table, ivec2(4, row), 0).rgb : vec3(0.0);
	vec2 uv = UV * more.xy;
	vec4 vcol = more.z > 0.5 ? vertex_colour_of(COLOR) : vec4(1.0);
#else
	vec2 uv = UV;
#endif
#ifdef STONES
	bool stones = (made == 7 || made == 8) && surface < 0;
	vec2 sx = vec2(0.0), sy = vec2(0.0);
	if (stones) {
		sx = dFdx(place.xz) * 0.5;
		sy = dFdy(place.xz) * 0.5;
		uv = stones_uv(place.xz, made == 8);
	}
#endif
	bool house = surface >= WALL && surface != CELLS && surface != SHOP;
#ifndef BLEND
#ifdef SCISSOR
	bool opening = surface == OPENING;
#else
	bool opening = surface == CELLS && fract(uv.y) < 442.0 / 4096.0;
#endif
	vec4 relief = vec4(0.5, 0.5, 0.85, 0.25);
	vec3 tt = TANGENT, bb = BINORMAL;
#endif
#ifdef MANY
	vec4 c = tint * vcol;
	vec4 p = vec4(1.0);
#ifdef STONES
	if (stones) { STONE(p, pictures.x, albedo_small, albedo_big, albedo_tex) } else
#endif
	if (pictures.x > -0.5) { PICK(p, pictures.x, albedo_small, albedo_big, albedo_tex) }
	c *= p;
#elif defined(STONES)
	vec4 c = (stones ? textureGrad(albedo_tex, uv, sx, sy) : texture(albedo_tex, uv)) * tint * vcol;
#else
	vec4 c = texture(albedo_tex, uv) * tint * vcol;
#endif
#ifndef BLEND
	if (opening) {
#ifndef SCISSOR
		// these meshes may come without tangents
		vec3 px = dFdx(VERTEX), py = dFdy(VERTEX);
		vec2 ux = dFdx(uv), uy = dFdy(uv);
		float turn = ux.x * uy.y - ux.y * uy.x < 0.0 ? -1.0 : 1.0;
		tt = (px * uy.y - py * ux.y) * turn;
		bb = (px * uy.x - py * ux.x) * turn;
#endif
		tt = normalize(tt + vec3(1e-9));
		bb = normalize(bb + vec3(1e-9));
		vec3 eye = normalize(VERTEX);
		vec3 look = vec3(dot(eye, tt), dot(eye, bb), dot(eye, NORMAL));
#ifdef SCISSOR
		vec2 dx = dFdx(uv), dy = dFdy(uv);
		vec2 at = opening_uv(openings_relief, ATLAS_M, 0.27, uv, look, length(VERTEX), dx, dy);          // from a little behind the wall
		c *= vec4(textureGrad(openings_colour, at, dx, dy).rgb, texture(openings_colour, uv).a);
		relief = textureGrad(openings_relief, at, dx, dy);
#else
		vec2 fit = vec2(1.0, 1.0 / CELLS_V), dx = dFdx(uv) * fit, dy = dFdy(uv) * fit;
		vec2 at = opening_uv(cells_relief, CELLS_M, 0.40, fract(uv) * fit, look, length(VERTEX), dx, dy);          // from the casement
		c = tint * vcol * vec4(textureGrad(cells_colour, at, dx, dy).rgb, 1.0);
		relief = textureGrad(cells_relief, at, dx, dy);
#endif
	}
#endif
	ALBEDO = c.rgb;
#ifdef SCISSOR
	ALPHA = c.a;
	ALPHA_SCISSOR_THRESHOLD = cutoff;
	ALPHA_ANTIALIASING_EDGE = 0.3;
#ifdef MANY
	ALPHA_TEXTURE_COORDINATE = uv * (opening ? vec2(4096.0, 2048.0) : pictures.x < 999.5 ? vec2(1024.0) : pictures.x < 1999.5 ? vec2(2048.0) : vec2(textureSize(albedo_tex, 0)));
#else
	ALPHA_TEXTURE_COORDINATE = uv * (opening ? vec2(4096.0, 2048.0) : vec2(textureSize(albedo_tex, 0)));
#endif
#endif
#ifdef BLEND
	ALPHA = c.a;
#endif
#ifdef MANY
	p = vec4(1.0);
#ifdef STONES
	if (stones && has_orm) { STONE(p, pictures.z, orm_small, orm_big, orm_tex) } else
#endif
	if (has_orm) { PICK(p, pictures.z, orm_small, orm_big, orm_tex) }
	vec3 orm = p.rgb;
#elif defined(STONES)
	vec3 orm = !has_orm ? vec3(1.0) : stones ? textureGrad(orm_tex, uv, sx, sy).rgb : texture(orm_tex, uv).rgb;
#else
	vec3 orm = has_orm ? texture(orm_tex, uv).rgb : vec3(1.0);
#endif
#ifndef BLEND
	if (opening) orm = vec3(1.0, relief.b, 0.0);
#endif
	AO = orm.r * texture(rt_ao, SCREEN_UV).r;
	ROUGHNESS = orm.g * roughness_k;
	METALLIC = orm.b * metallic_k;
	SPECULAR = 0.4;
	if (burns > 0.0) EMISSION = c.rgb * burns;
#ifndef BLEND
	bool drawn_windows = made >= 100;            // a hand-made house or a town block: HomeLights.ATLASES and the number of its picture
	if (opening || drawn_windows) {
		if (homes > 0.0) {
			vec2 u = fract(uv), ux = dFdx(uv), uy = dFdy(uv);
#ifndef SCISSOR
			if (opening) { u.y /= CELLS_V; ux.y /= CELLS_V; uy.y /= CELLS_V; }
#endif
			vec3 px = dFdx(place), py = dFdy(place);
			// drawn panes are dark and bluish, frames, blinds and curtains are not
			vec3 w = opening ? window_in_openings(u, surface == CELLS) : window_in_atlas(u, made - 100);
			float blue = c.b / max(c.r, 0.001);
			vec2 least = fract(w.z) > 0.1 ? vec2(0.94, 1.04) : vec2(1.12, 1.30);      // a grey pane: with the limits of the blue ones it was lit in blotches
			float pane = opening ? 1.0 - smoothstep(0.08, 0.12, relief.b) : smoothstep(least.x, least.y, blue) * (1.0 - smoothstep(2.2, 3.5, blue)) * smoothstep(0.38, 0.28, c.g);
			if (pane > 0.0) {
				EMISSION = home_light(w, u, ux, uy, place, px, py, (INV_VIEW_MATRIX * vec4(VERTEX, 0.0)).xyz, normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz),
						opening ? c.rgb : w.z > 1.5 && w.z < 2.5 ? c.rgb : vec3(0.0)) * pane;
			}
		}
	} else
#endif
	if (lamps > 0.0 && glow.r > 0.0) {
		if (glow.g > 0.0) EMISSION = glow * lamps * (1.0 - smoothstep(0.10, 0.25, orm.g)) * (0.35 + 2.5 * c.rgb);
		else EMISSION = (c.rgb * c.rgb * 1.6 + c.rgb * 0.3) * glow.r * lamps;                  // a lit sign: its own picture
	}
	// the glass beads in the paint throw the headlights back to who drives behind them
	if (surface == PAINT && headlight.z * headlight.z + headlight.w * headlight.w > 0.5) {
		vec2 to = place.xz - headlight.xy;
		float reach = length(headlight.zw);
		vec2 way = headlight.zw / reach;
		float ahead = dot(to, way);
		float aside = abs(to.x * way.y - to.y * way.x);
		EMISSION += c.rgb * 0.9 * smoothstep(2.0, 7.0, ahead) * exp(-ahead / (38.0 * reach)) * smoothstep(0.62, 0.18, aside / max(ahead, 0.1));
	}
	vec3 flat_n = NORMAL;
#ifndef BLEND
	if (opening) {
		float pane = 1.0 - smoothstep(0.08, 0.12, relief.b);
		vec2 t = (relief.rg * 2.0 - 1.0) * 0.45;        // the corners' shade is in the colour; more, and slats and sills turn blue with the sky
		t.y = min(t.y, 0.10);
		// old panes are not quite flat: the sky in them bends
		t = mix(t, 0.012 * vec2(cloud_at(place.xz + place.yy, 1.5, vec2(0.002), vec2(0.002)), cloud_at(place.yx, 1.5, vec2(0.002), vec2(0.002))), pane);
		NORMAL = normalize(tt * t.x + bb * t.y + NORMAL * sqrt(max(0.0, 1.0 - dot(t, t))));
		SPECULAR = mix(0.4, 1.0, pane);
		ROUGHNESS = mix(relief.b, 0.04, pane);
		METALLIC = 0.0;
		ALBEDO *= 1.0 - 0.35 * pane;                        // by day a room is darker than the street
	}
#endif
#ifndef BLEND
	if (house && surface != OPENING) {
		vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
		vec3 colour = ALBEDO;
		float rough = 0.9;
		if (surface == WALL || surface == PLINTH) {
			// no plaster gives back more than about 0.6 of the light: the palest ones lost their tone in full sun
			float pale = max(colour.r, max(colour.g, colour.b));
			float plain = pale > 0.40 ? (0.40 + 0.22 * (1.0 - exp((0.40 - pale) / 0.22))) / pale : 1.0;
			wall_add(surface == PLINTH, made, place, vcol.rgb, marks.x, marks.y, length(VERTEX), n, colour, rough);
			colour *= plain;
		} else if (surface == BRICK || surface == PANEL) {
			colour *= surface == BRICK ? 0.62 : 0.84;              // the mean of the pictures of the packs, linear
			block_add(surface == BRICK, made, place, vcol.rgb, marks.x, marks.y, length(VERTEX), n, colour, rough);
		} else if (surface >= MASONRY) {
			roadwall_add(surface == CAST, made, uv, place, marks.x, marks.y, length(VERTEX), n, colour, rough);
		} else {
			house_add(surface, uv, vcol.rgb, place, (INV_VIEW_MATRIX * vec4(TANGENT, 0.0)).xyz, (INV_VIEW_MATRIX * vec4(BINORMAL, 0.0)).xyz,
					length(VERTEX), n, colour, rough);
		}
		ALBEDO = colour;
		ROUGHNESS = clamp(rough, 0.05, 1.0);
		SPECULAR = 0.3;
		NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	}
#endif
#ifdef SHOPS
	if (surface == SHOP) {
		vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz), look = normalize((INV_VIEW_MATRIX * vec4(VERTEX, 0.0)).xyz);
		vec3 albedo, shine;
		float rough, spec;
		shop_add(uv, COLOR * 255.0, vec3(dot(look, normalize(vec3(n.z, 0.0, -n.x))), look.y, dot(look, n)), reflect(look, n), n, place, lamps, albedo, shine, rough, spec);
		ALBEDO = albedo;
		EMISSION = shine;
		ROUGHNESS = rough;
		SPECULAR = spec;
		METALLIC = 0.0;
	}
#endif
	if (surface >= 0 && surface < WALL && surface_on > 0.0) {
		vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
		vec3 colour = ALBEDO;
		float rough = ROUGHNESS;
#ifdef BLEND
		if (surface == EDGE) {
			// across the band from a whole number to the next, and a good fifth of the bands of the map begin at -6 to -1, not at 0
			float a, across = fract(uv.x);
			if (made == 1) {
				gutter_add(place, across, colour, rough, a);
			} else {
				edge_add(place, across, length(VERTEX), n, colour, rough, a);
			}
			// where the band ends, a pixel can lie a hair past the whole number: no thread of earth there
			ALPHA = a * smoothstep(0.0, clamp(fwidth(uv.x), 0.004, 0.06), across);
		}
#else
		if (surface == PAINT) {
			paint_add(place, length(VERTEX), n, colour, rough);
		} else {
			int kind = surface;
			if (slope_earth && n.y > 0.5) {
				// the slope from the edge of the asphalt down to the ground wears the road's material
				float lip = 1.0 - smoothstep(0.935, 0.965, n.y);
				if (lip > 0.0) {
					vec2 px = dFdx(place.xz), py = dFdy(place.xz);
					float wide = cloud_at(place.zx, 2.0, px.yx, py.yx);
					vec3 side = verge_colour(0.45 + 1.6 * wide, 1.0);
					if (place.y > 1300.0) {
						// The ground cuts it in a wavy line (the zone files), and on a mountain it is meadow up to the asphalt: grass grows over it in tufts, so
						// that the line is lost in them. The mesh does not say how far down a place is.
						float tufts = wide + 0.8 * cloud_at(place.xz, 0.75, px, py);
						float grown = smoothstep(-0.34, -0.10, tufts + 0.35 * smoothstep(0.96, 0.88, n.y)) * smoothstep(1300.0, 1700.0, place.y);
						side = mix(side, vec3(0.040, 0.050, 0.011) * (1.0 + 1.2 * tufts), grown);
						if (lip > 0.5 && grown > 0.5) kind = 3;      // a meadow's relief
					}
					colour = mix(colour, side, lip);
					if (lip > 0.5 && kind != 3) kind = 5;                 // gravel: the stones of the asphalt made it a strip of concrete
				}
			}
			surface_add(kind, place, length(VERTEX), n, colour, rough);
			if (kind == 0) asphalt_add(place, n, colour);
			if (kind == 0) { SPECULAR = 0.46; rough *= 0.76; }          // asphalt: rough down into its pores, or it is white against the sun
		}
#endif
		ALBEDO = colour;
		ROUGHNESS = rough;
		NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	}
#ifdef STONES
	if (stones) {
		vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz), colour = ALBEDO;
		vec2 t = vec2(0.0);
		if (has_normal) {
#ifdef MANY
			STONE(p, pictures.y, normal_small, normal_big, normal_tex)
			t = p.rg * 2.0 - 1.0;
#else
			t = textureGrad(normal_tex, uv, sx, sy).rg * 2.0 - 1.0;
#endif
		}
		float rough = ROUGHNESS;
		// patches trodden pale, patches with dirt in the joints, over many stones
		if (surface_on > 0.0) weather_add(vec4(0.34, 0.22, 0.0, 0.0), 0.30, place.xz, false, dFdx(place.xz), dFdy(place.xz), colour, rough);
		ALBEDO = colour;
		ROUGHNESS = clamp(rough, 0.05, 1.0);
		NORMAL = normalize((VIEW_MATRIX * vec4(normalize(n + vec3(t.x, 0.0, -t.y)), 0.0)).xyz);
	}
#endif
#ifdef BLEND
	if (has_normal) {
#elif defined(STONES)
	if (has_normal && !opening && !stones) {
#else
	if (has_normal && !opening) {
#endif
		// what NORMAL_MAP does, written out: the wet road needs the normal
#ifdef MANY
		PICK(p, pictures.y, normal_small, normal_big, normal_tex)
		vec2 t = p.rg * 2.0 - 1.0;
#else
		vec2 t = texture(normal_tex, uv).rg * 2.0 - 1.0;
#endif
		NORMAL = normalize(TANGENT * t.x + BINORMAL * t.y + NORMAL * sqrt(max(0.0, 1.0 - dot(t, t))));
	}
#ifdef BLEND
	if (surface < 0 && ROUGHNESS < 0.12 && ALPHA < 0.9) {
		// clear glass (balustrades): what it reflects does not fade with what shows through it. The share of the mirror grows from 4 % seen
		// straight on to all of it along the pane (Schlick)
		float mirror = 0.05 + 0.95 * pow(1.0 - clamp(abs(dot(normalize(VERTEX), NORMAL)), 0.0, 1.0), 5.0);
		ALPHA = mix(ALPHA, 1.0, mirror);
		METALLIC = mirror / max(ALPHA, 0.01);
		ALBEDO = mix(ALBEDO, vec3(1.0), METALLIC);
	}
#endif
#ifdef SCISSOR
	if (wet > 0.0) ALBEDO *= 1.0 - 0.28 * wet * open_sky(place);
#else
	if (wet > 0.0) {
		vec3 al = ALBEDO, n = NORMAL;
		float ro = ROUGHNESS, sp = SPECULAR;
		float open_ = open_sky(place);
		make_wet(place.xz, open_, dot(flat_n, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz), flat_n, 1.0, al, ro, n, sp);
		if (rain_fall.x > 0.0) {
			vec3 up_ = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
			float level = smoothstep(0.90, 0.97, dot(flat_n, up_)) * open_;
			vec3 hit = rain_rings(place.xz, rain_fall.x, -VERTEX.z * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y)) * level;
			n = normalize(n + (VIEW_MATRIX * vec4(hit.x, 0.0, hit.y, 0.0)).xyz * 0.28);
			al = mix(al, vec3(0.45), hit.z * 0.5);
		}
		ALBEDO = al; ROUGHNESS = ro; NORMAL = n; SPECULAR = sp;
	}
#endif
	float glare = in_beam(place, normalize((INV_VIEW_MATRIX * vec4(flat_n, 0.0)).xyz));
	ALBEDO *= glare;
	SPECULAR *= glare;
	LIGHT_OF_THE_PLACE(place)
	// At the edge of a triangle smaller than a pixel everything is read beyond its corners (MSAA), where a normal can be nothing at all. What came of
	// it was no number: one pixel, and through the glow a white spot many metres wide.
	if (!(dot(NORMAL, NORMAL) > 0.25)) NORMAL = vec3(0.0, 0.0, 1.0);
	if (!(dot(ALBEDO, ALBEDO) < 100.0)) ALBEDO = vec3(0.1);
	if (!(dot(EMISSION, EMISSION) < 1e8)) EMISSION = vec3(0.0);
	if (!(ROUGHNESS * SPECULAR < 100.0)) { ROUGHNESS = 0.9; SPECULAR = 0.3; }
}
