// Fine relief, roughness and shade of roads, walls and ground, and what the weather does over many metres. Two pictures for the
// whole game, drawn by godot/texgen; laid by the place on the map, not by the uv, so nothing in the zone packs has to know.
// The scene's origin moves by whole tiles of 384 m (world_origin.gd): every size here goes into 384 a whole number of times.

global uniform sampler2DArray surface_tex : filter_linear_mipmap_anisotropic, repeat_enable;   // normal x, y, roughness, shade
global uniform sampler2D weather_tex : filter_linear_mipmap_anisotropic, repeat_enable;        // clouds, stains, streaks, moss
global uniform float lamps;            // 1 when the street lamps are on
global uniform float surface_on;       // 0: none of it (Bassa, and before the pictures are there)

const float GRAIN = 0.55;              // how strong the stones of the asphalt are some metres ahead
const float RELIEF_M = 55.0;           // beyond it a pixel is wider than the relief, and nothing is read

// in the order of world/surfaces.gd, KINDS: asphalt, concrete, plaster, grass, litter, gravel, rock, soil, (paint, edge,) pavement
const float SURFACE_M[11] = {2.0, 3.0, 2.0, 3.0, 3.0, 2.0, 6.0, 3.0, 2.0, 2.0, 2.0};
const float SURFACE_BUMP[11] = {1.6, 1.1, 0.8, 1.2, 1.2, 1.2, 1.1, 1.3, 0.0, 0.0, 1.0};
// how strong the shade is, and how strong the patches of half a metre to three metres are that still show where the relief is too fine to see
const float SURFACE_SHADE[11] = {2.1, 1.2, 1.0, 1.5, 1.3, 1.2, 1.2, 1.3, 0.0, 0.0, 1.0};
const float SURFACE_PATCH[11] = {0.12, 0.12, 0.00, 0.85, 0.75, 0.45, 0.45, 0.60, 0.0, 0.0, 0.04};
const vec4 SURFACE_WEATHER[11] = {
	vec4(0.24, 0.42, 0.00, 0.00), vec4(0.30, 0.25, 0.30, 0.30), vec4(0.12, 0.00, 0.18, 0.05), vec4(0.60, 0.00, 0.00, 0.00),
	vec4(0.36, 0.00, 0.00, 0.30), vec4(0.26, 0.10, 0.00, 0.12), vec4(0.34, 0.00, 0.24, 0.45), vec4(0.36, 0.14, 0.00, 0.10),
	vec4(0.0), vec4(0.0), vec4(0.08, 0.10, 0.00, 0.00)};

// one kind of surface near by: slope of the normal in the picture's axes (x right, y up), roughness, shade as a factor
vec4 surface_read(int kind, vec2 at, vec2 dx, vec2 dy) {
	float k = 1.0 / SURFACE_M[kind];
	vec4 t = textureGrad(surface_tex, vec3(at * k, float(kind == 10 ? 0 : kind)), dx * k, dy * k);
	// Lamps and headlights come in low, and no light goes from stone to stone here: the relief that suits the sun makes the ground
	// black flakes at night. The stones of gravel are the steepest. Walls and rock face the light.
	float low = kind == 2 || kind == 6 ? 1.0 : (kind == 5 ? 0.14 : 0.5);
	return vec4((t.rg * 2.0 - 1.0) * SURFACE_BUMP[kind] * mix(1.0, low, lamps), t.b - 0.5, 1.0 + (t.a * 2.0 - 1.0) * SURFACE_SHADE[kind]);
}

float relief_left(float far_m) {
	return surface_on * (1.0 - smoothstep(RELIEF_M * 0.5, RELIEF_M, far_m));
}

// `at`: metres in the picture's plane (x right, y down), `upright`: a wall
void weather_add(vec4 amount, float patches, vec2 at, bool upright, vec2 dx, vec2 dy, inout vec3 colour, inout float rough) {
	// two sizes that do not fit into each other soon, so that no pattern shows from a hill
	vec4 a = textureGrad(weather_tex, at / 24.0, dx / 24.0, dy / 24.0);
	float wide = textureGrad(weather_tex, at.yx / 128.0, dx.yx / 128.0, dy.yx / 128.0).r;
	float c = (a.r - 0.5) + 1.2 * (wide - 0.5);
	colour *= 1.0 + amount.x * c * vec3(1.12, 1.0, 0.86);
	if (patches > 0.0) {
		float p = textureGrad(weather_tex, at / 6.0, dx / 6.0, dy / 6.0).r - 0.5;
		colour *= max(vec3(0.0), 1.0 + patches * p * vec3(1.25, 1.0, 0.8));
	}
	float s = a.g * amount.y;
	colour *= 1.0 - s;
	rough -= s * 0.5;
	if (upright && amount.z > 0.0) {
		colour *= 1.0 + amount.z * 1.6 * (textureGrad(weather_tex, at / 8.0, dx / 8.0, dy / 8.0).b - 0.5);
	}
	float m = a.a * amount.w;
	colour = mix(colour, vec3(0.055, 0.075, 0.022) * (0.6 + 1.6 * dot(colour, vec3(0.33))) + colour * 0.35, m);
	rough = mix(rough, 0.95, m);
}

// Setts and cobbles: the picture is of one or two square metres, and a street of it shows the same brown stone again and again. Its stones
// lie in rows of nearly one height, so every row on the map takes any row of the picture, pushed along by any length: no two places
// are alike, and the rows meet in the joint between them. By the place and not the uv (the map lays them by the place too).
vec2 stones_uv(vec2 at, bool cobble) {
	float rows = cobble ? 5.0 : 12.0;              // in a metre; the picture is two metres wide
	float first = cobble ? 0.016 : 0.0045;         // where its first joint lies
	float v = at.y * rows;
	float row = mod(floor(v), 384.0 * rows);
	vec2 h = fract(sin(vec2(row, row + 0.5) * vec2(12.9898, 78.233)) * 43758.5453);
	return vec2(at.x * 0.5 + h.x, (floor(h.y * rows * 2.0) + fract(v)) / (rows * 2.0) + first);
}

// For a mesh of the map: `place` in the scene's axes, `n` the smooth normal there; changes the normal too.
void surface_add(int kind, vec3 place, float far_m, inout vec3 n, inout vec3 colour, inout float rough) {
	vec3 px = dFdx(place), py = dFdy(place);
	vec3 a = abs(n);
	vec2 at, dx, dy;
	vec3 right = vec3(1.0, 0.0, 0.0), up = vec3(0.0, 1.0, 0.0);
	bool upright = a.y < 0.6;
	if (!upright) {
		at = place.xz; dx = px.xz; dy = py.xz;
		up = vec3(0.0, 0.0, -1.0);
	} else if (a.x > a.z) {
		at = vec2(place.z, -place.y); dx = vec2(px.z, -px.y); dy = vec2(py.z, -py.y);
		right = vec3(0.0, 0.0, 1.0);
	} else {
		at = vec2(place.x, -place.y); dx = vec2(px.x, -px.y); dy = vec2(py.x, -py.y);
	}
	float near = relief_left(far_m);
	if (near > 0.0) {
		vec4 d = surface_read(kind, at, dx, dy);
		n = normalize(n + (right * d.x + up * d.y) * near);
		rough += d.z * near;
		colour *= mix(1.0, d.w, near);
	}
	weather_add(SURFACE_WEATHER[kind] * surface_on, SURFACE_PATCH[kind] * surface_on, at, upright, dx, dy, colour, rough);
	rough = clamp(rough, 0.05, 1.0);
}

float cloud_at(vec2 at, float size_m, vec2 dx, vec2 dy) {
	return textureGrad(weather_tex, at / size_m, dx / size_m, dy / size_m).r - 0.5;
}

// 0 where a pixel is as wide as the mark it should show, 1 near by: a threshold on a picture must soften with it, or it flickers
float marks_left(vec2 dx, vec2 dy, float mark_m) {
	return 1.0 - smoothstep(0.35, 1.0, max(length(dx), length(dy)) / mark_m);
}

// Turned by the triangle 3, 4, 5: a grid of 4.8 m or 6 cm laid like this still meets itself after the 384 m of a tile
const mat2 TURN = mat2(vec2(0.6, 0.8), vec2(-0.8, 0.6));

float chance(vec2 cell, vec2 by) {
	return fract(sin(dot(cell, by)) * 43758.5453);
}

// Soft hills with a height in every cell corner (repeats after 16 cells): height 0 to 1, slope a cell
vec3 hills(vec2 p) {
	vec2 i = floor(p), f = p - i, w = f * f * (3.0 - 2.0 * f), d = 6.0 * f * (1.0 - f);
	const vec2 by = vec2(12.9898, 78.233), o = vec2(1.0, 0.0);
	float a = chance(mod(i, 16.0), by), b = chance(mod(i + o.xy, 16.0), by);
	float c = chance(mod(i + o.yx, 16.0), by), e = chance(mod(i + o.xx, 16.0), by);
	return vec3(mix(mix(a, b, w.x), mix(c, e, w.x), w.y), d * vec2(mix(b - a, e - c, w.y), mix(c - a, e - b, w.x)));
}

// What makes asphalt out of a grey surface, after surface_add: stones that still show some metres ahead, and a few thin cracks.
// The relief's stones of 5 to 10 mm are finer than a pixel from 6 m on and fade into an even grey. So the same picture is laid larger,
// twice at a time, as the pixel grows: the grain stays two or three pixels wide up to some 40 m and then goes.
void asphalt_add(vec3 place, vec3 n, inout vec3 colour) {
	vec2 at = place.xz, dx = dFdx(at), dy = dFdy(at);
	float pixel = sqrt(abs(dx.x * dy.y - dx.y * dy.x));                    // m, the mean of its two sides
	float level = log2(max(pixel, 1e-5) / 0.0025);
	float grain = smoothstep(-0.5, 1.0, level) * (1.0 - smoothstep(2.6, 4.2, level)) * surface_on;
	if (grain > 0.0) {
		float l = clamp(level, 0.0, 3.99), i = floor(l), k = exp2(-i) / SURFACE_M[0];
		float a = textureGrad(surface_tex, vec3(at * k, 0.0), dx * k, dy * k).a;
		k *= 0.5;
		float b = textureGrad(surface_tex, vec3(at.yx * k, 0.0), dx.yx * k, dy.yx * k).a;
		float s = mix(a, b, l - i) * 2.0 - 1.0;
		colour *= max(0.25, 1.0 + GRAIN * grain * s);
	}
	// A crack is where soft hills cross a height: thin, winding, and only in some places. The hills are worked out here and not read from a
	// picture: with 8 bits the way to the line jumps by centimetres, and the line falls into crumbs. Small bends move the place instead.
	float mm = marks_left(dx, dy, 0.045) * surface_on;
	if (mm > 0.0) {
		float old = cloud_at(at.yx + 61.0, 48.0, vec2(1.2, 0.0), vec2(0.0, 1.2));
		if (old > -0.04) {
			vec2 a = vec2(0.12, 0.0), b = vec2(0.03, 0.0);
			vec2 bent = at + 0.9 * vec2(cloud_at(at, 1.5, a, a.yx), cloud_at(at.yx + 7.0, 1.5, a, a.yx))
					+ 0.16 * vec2(cloud_at(at, 0.375, b, b.yx), cloud_at(at.yx + 7.0, 0.375, b, b.yx));
			vec3 h = hills(TURN * bent / 4.8);
			float off = abs(h.x - 0.5) * 4.8 / max(length(h.yz), 0.15);
			float wide = 0.004 + 0.003 * clamp(1.0 + 4.0 * old, 0.0, 2.0);                 // m, half of it
			float line = (1.0 - smoothstep(wide, wide + max(pixel, 0.003), off)) * min(1.0, 2.5 * wide / max(pixel, 0.001));
			colour *= 1.0 - 0.65 * line * mm * smoothstep(-0.04, 0.02, old) * smoothstep(0.15, 0.4, length(h.yz));
		}
	}
}

// ---------------------------------------------------------------- roads: paint, edges and verges
// Kinds of surface that have no layer of their own in surface_tex (world/surfaces.gd, KINDS).
const int PAINT = 8;
const int EDGE = 9;
const vec3 WORN = vec3(0.048, 0.050, 0.054);      // the asphalt under the paint, a little darker than the road (TONES in world/surfaces.gd)
const vec3 EARTH = vec3(0.098, 0.082, 0.058);
const vec3 GRIT = vec3(0.180, 0.170, 0.148);

// Paint on the road: rubbed off the stones, chipped, and gone for whole patches. What is gone shows asphalt and is no hole,
// so the edge of a chip costs nothing and stands still in the distance.
void paint_add(vec3 place, float far_m, inout vec3 n, inout vec3 colour, inout float rough) {
	vec2 at = place.xz, dx = dFdx(at), dy = dFdy(at);
	float near = relief_left(far_m);
	vec4 d = vec4(0.0, 0.0, 0.0, 1.0);
	if (near > 0.0) d = surface_read(0, at, dx, dy);
	float old = 0.5 + 1.5 * cloud_at(at.yx, 24.0, dx.yx, dy.yx) + 0.9 * cloud_at(at, 6.0, dx, dy);       // how worn it is here
	float chip = 1.7 * cloud_at(at, 0.75, dx, dy) + 1.7 * cloud_at(at.yx, 0.375, dx.yx, dy.yx) + 0.9 * cloud_at(at.yx, 3.0, dx.yx, dy.yx) + 0.30 * (d.w - 1.0) * near;
	float limit = mix(0.55, 0.10, clamp(old, 0.0, 1.0));
	float sharp = marks_left(dx, dy, 0.03);
	float gone = mix(0.10 + 0.10 * clamp(old, 0.0, 1.0), smoothstep(limit - 0.03, limit + 0.05, chip), sharp);
	// thin where it is not gone: the dark of the road comes through between the stones
	float thin = clamp(0.10 + 0.35 * old + 0.55 * (1.0 - d.w) * near, 0.0, 0.55);
	vec3 road = WORN * mix(1.0, d.w, near);
	colour = mix(colour * (1.0 - 0.10 * clamp(old, 0.0, 1.0)), road, max(gone, thin * 0.6));
	rough = mix(rough + 0.10 * old, 0.9 + d.z * near, gone);
	n = normalize(n + vec3(d.x, 0.0, -d.y) * near * mix(0.45, 1.0, gone));
}

// earth with small stones in it: colour, and its relief
vec3 verge_colour(float stones, float shade) {
	return mix(EARTH, GRIT, clamp(stones, 0.0, 1.0)) * shade;
}

// The band along the edge of the asphalt: `u` 0 at the edge, 1 half a metre inside. Crumbled at the edge, with earth and grit in
// the gaps, dust farther in.
void edge_add(vec3 place, float u, float far_m, inout vec3 n, out vec3 colour, out float rough, out float alpha) {
	vec2 at = place.xz, dx = dFdx(at), dy = dFdy(at);
	float near = relief_left(far_m);
	vec4 g = vec4(0.0, 0.0, 0.0, 1.0);
	if (near > 0.0) g = surface_read(5, at, dx, dy);
	float wide = cloud_at(at, 6.0, dx, dy), fine = cloud_at(at.yx, 0.75, dx.yx, dy.yx), mid = cloud_at(at, 2.0, dx, dy);
	float reach = 0.13 + 0.55 * wide + 0.45 * mid + 0.35 * fine;          // how far in the asphalt is broken
	float soft = mix(0.25, 0.035, marks_left(dx, dy, 0.06));
	float broken = 1.0 - smoothstep(reach - soft, reach + soft, u);
	float dust = (1.0 - smoothstep(0.0, clamp(0.75 + 1.2 * wide + 0.8 * fine, 0.2, 1.0), u)) * (0.42 + 0.9 * fine);
	colour = verge_colour(0.45 + 1.6 * mid + 0.6 * (g.w - 1.0), mix(1.0, g.w, near));
	// the broken side of the asphalt is dark
	float rim = broken * (1.0 - smoothstep(0.0, 0.07, reach - u)) * marks_left(dx, dy, 0.06);
	colour *= 1.0 - 0.6 * rim;
	alpha = clamp(max(broken, dust), 0.0, 1.0) * surface_on;
	rough = 0.95;
	n = normalize(n + vec3(g.x, 0.0, -g.y) * near * broken);
}

// The same band where a kerb holds the edge: water runs there, the asphalt is dark and smoother for a hand's width or two, and a thin
// line of sand lies in the corner.
void gutter_add(vec3 place, float u, out vec3 colour, out float rough, out float alpha) {
	vec2 at = place.xz, dx = dFdx(at), dy = dFdy(at);
	float m = u * 0.55;
	float wide = cloud_at(at, 6.0, dx, dy), fine = cloud_at(at.yx, 0.75, dx.yx, dy.yx);
	float moist = 1.0 - smoothstep(0.15, 0.25, m + 0.06 * wide + 0.03 * fine);
	float corner = 1.0 - smoothstep(0.008, 0.028, m);
	colour = mix(vec3(0.021, 0.022, 0.024), vec3(0.035, 0.032, 0.027), corner);
	alpha = clamp(0.52 * moist * (0.9 + 0.5 * wide) + 0.35 * corner, 0.0, 0.85) * surface_on;
	rough = 0.82;
	// dry leaves and grit, swept together against the kerb, in drifts some metres long: in a cell of 6 cm a leaf with two pointed ends, flat or
	// curled, whole or a crumb of one, yellow, brown or grey with a paler rib
	float drift = smoothstep(-0.06, 0.16, cloud_at(at, 12.0, dx, dy) + 0.5 * cloud_at(at.yx, 1.5, dx.yx, dy.yx));
	float full = (0.55 + 0.45 * drift) * (1.0 - smoothstep(0.06, 0.13 + 0.14 * drift, m));
	float near = marks_left(dx, dy, 0.05);
	vec2 c = TURN * at / 0.06, id = floor(c), cell = mod(id, 1280.0);
	vec3 r = vec3(chance(cell, vec2(12.9898, 78.233)), chance(cell, vec2(39.346, 11.135)), chance(cell, vec2(73.156, 52.235)));
	vec3 k = fract(r.yzx * 17.31 + r.zxy * 5.7);                        // three more of them
	float size = mix(0.14, 0.48, k.x * (1.3 - 0.3 * k.x));
	vec2 o = c - id - 0.5 - (0.96 - 2.0 * size) * (r.yz - 0.5);
	float turn = 6.2832 * r.y;
	o = mat2(vec2(cos(turn), sin(turn)), vec2(-sin(turn), cos(turn))) * o / size;
	o.y += (k.y - 0.5) * 0.9 * (o.x * o.x - 0.35);                      // curled
	float wide_at = mix(0.22, 0.62, r.z) * (1.0 - o.x * o.x) * (1.0 + 0.35 * o.x);
	float soft = clamp(0.5 * (length(dx) + length(dy)) / (0.06 * size), 0.06, 0.5);
	float leaf = smoothstep(-soft, soft, wide_at - abs(o.y)) * step(r.x, full);
	float rib = (1.0 - smoothstep(0.02, 0.05 + soft, abs(o.y))) * step(0.3, size);
	float lies = mix(0.3 * full, leaf, near) * surface_on;
	vec3 brown = mix(vec3(0.07, 0.038, 0.017), k.z < 0.3 ? vec3(0.27, 0.17, 0.05) : k.z < 0.55 ? vec3(0.16, 0.13, 0.095) : vec3(0.19, 0.09, 0.035), r.z);
	brown *= 1.0 + 0.45 * rib - 0.35 * smoothstep(0.0, 0.7, o.y);       // one half in its own shade
	brown = mix(vec3(0.14, 0.08, 0.035), brown, near);
	colour = mix(colour, brown, lies);
	alpha = max(alpha, 0.95 * lies);
}

// How much earth and grit lies on a verge at this place, 0 to 1; `amount` 0: none anywhere
float verge_at(float amount, vec2 at, vec2 dx, vec2 dy) {
	float c = 1.5 * cloud_at(at, 6.0, dx, dy) + 0.9 * cloud_at(at.yx, 1.5, dx.yx, dy.yx) + 0.5 * cloud_at(at, 24.0, dx, dy);
	return smoothstep(0.42, 0.62, amount + c) * step(0.001, amount);
}
