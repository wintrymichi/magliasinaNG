// The houses: plaster, stone, roofs and openings over what the packs bring. The pictures are the game's own (tools/make_house_textures.py), so every
// pack has them, old or new. Kinds of world/surfaces.gd from WALL on; the pack's own pictures are switched off for these materials there.

global uniform sampler2DArray house_colour : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
global uniform sampler2DArray house_relief : filter_linear_mipmap_anisotropic, repeat_enable;     // normal x, y, roughness
// the uv of an opening has whole numbers on top of its place in the atlas
global uniform sampler2D openings_colour : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
global uniform sampler2D openings_relief : filter_linear_mipmap_anisotropic, repeat_enable;      // normal x, y, roughness, depth
// the upper strip of bld_house_atlas, twice as fine: casements, shutters and doors without frame and reveal, those are in the mesh
global uniform sampler2D cells_colour : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
global uniform sampler2D cells_relief : filter_linear_mipmap_anisotropic, repeat_enable;

const int WALL = 11;                    // plaster in the colour of the vertices
const int RUBBLE = 12;                  // then the layers of house_colour from 2 on
const int PIODE = 13;
const int COPPI = 14;
const int TEGOLE = 15;
const int OPENING = 16;
const int PLINTH = 17;                  // the rendered base of a house: cement, dirtier than the wall

const int CELLS = 18;                    // windows and doors of the houses from the plan of the map (bld_house_atlas)
const int BRICK = 19;                   // walls of the town blocks: the colour of the house also picks the pattern
const int PANEL = 20;
const int SHOP = 21;                    // the panes of shops (shopwin.gdshaderinc)

const float WALL_M = 4.8;               // goes into 384 (detail.gdshaderinc)
const float DEPTH_M = 0.32;             // openings_relief.a: 0 is 8 cm in front of the wall, 1 is 24 cm behind it
const vec2 ATLAS_M = vec2(4096.0, 2048.0) / 136.0;
const float CELLS_V = 444.0 / 4096.0;     // the strip's part of the atlas
const vec2 CELLS_M = vec2(4096.0, 444.0) / 256.0;

// a number of the house from its colour. The walls get darker towards the ground in the vertices, so only the ratios count, and nothing may
// jump with them: a small error has to stay a small one
float hash_of(vec3 c, float s) {
	vec2 q = log(max(c.rb, vec2(0.004)) / max(c.g, 0.004));
	return 0.5 + 0.5 * sin(q.x * (23.0 + 9.0 * s) + q.y * (17.0 + 5.0 * s) + s * 2.4);
}

float hash_at(vec2 c, float s) {
	return fract(sin(dot(c, vec2(127.1, 311.7)) + s * 74.7) * 43758.5453);
}

// The house's own number of years, 0 to 1. `years`: 2 a recent house, 3 a kept one, 4 an old one, else the colour decides
float wall_age(int years, float h1, float h2) {
	if (years == 2) return 0.04 + 0.14 * h1;
	if (years == 3) return 0.22 + 0.16 * h1;
	if (years == 4) return 0.60 + 0.30 * h1;
	return 0.10 + 0.28 * h1 * h1 + 0.14 * h2;
}

// Plaster. `own`: the colour of the house (the same over all of it); `foot`, `eave`: metres over the ground and under the top of the wall, -100: not known.
// A front is calm: one tone with faint clouds, and fine wear where water runs, under the eaves and at the foot. Clouds strong enough to be
// seen one by one read as dirt from across the street, and made every house of a town look derelict. Only the old ones (years 4) show more
void wall_add(bool base, int years, vec3 place, vec3 own, float foot, float eave, float far_m, inout vec3 n, inout vec3 colour, inout float rough) {
	vec3 px = dFdx(place), py = dFdy(place), a = abs(n);
	vec2 at, dx, dy;
	vec3 right, up = vec3(0.0, 1.0, 0.0);
	bool upright = a.y < 0.6;
	if (!upright) {
		at = place.xz; dx = px.xz; dy = py.xz; right = vec3(1.0, 0.0, 0.0); up = vec3(0.0, 0.0, -1.0);
	} else if (a.x > a.z) {
		at = vec2(place.z, -place.y); dx = vec2(px.z, -px.y); dy = vec2(py.z, -py.y); right = vec3(0.0, 0.0, 1.0);
	} else {
		at = vec2(place.x, -place.y); dx = vec2(px.x, -px.y); dy = vec2(py.x, -py.y); right = vec3(1.0, 0.0, 0.0);
	}
	float h1 = hash_of(own, 1.0), h2 = hash_of(own, 2.0), h3 = hash_of(own, 3.0);
	float age = wall_age(years, h1, h2);
	if (base) {
		colour = mix(vec3(dot(colour, vec3(0.30, 0.59, 0.11))), colour, 0.30) * vec3(0.86, 0.84, 0.80);
		age = 0.20 + 0.5 * age;
	} else {
		// lime and silicate paints are never as pure as the colour in the plan: the strongest tones come down to those of real fronts
		float most = max(colour.r, max(colour.g, colour.b)), least = min(colour.r, min(colour.g, colour.b));
		float pure = (most - least) / max(most, 0.001);
		float kept = pure < 0.40 ? pure : 0.40 + 0.32 * (1.0 - exp(-(pure - 0.40) / 0.32));
		vec3 soft = most - (most - colour) * kept / max(pure, 0.001);
		colour = soft * pow(dot(colour, vec3(0.30, 0.59, 0.11)) / max(dot(soft, vec3(0.30, 0.59, 0.11)), 0.001), 0.45);
	}
	float layer = years == 4 && !base ? 1.0 : 0.0;
	vec2 uv = at / WALL_M;
	vec3 c = textureGrad(house_colour, vec3(uv, layer), dx / WALL_M, dy / WALL_M).rgb / 0.775;          // 1 in the mean
	vec3 r = textureGrad(house_relief, vec3(uv, layer), dx / WALL_M, dy / WALL_M).rgb;
	colour *= max(vec3(0.05), 1.0 + (c - 1.0) * mix(0.35, 0.75, age));
	rough = clamp(0.90 + (r.b - 0.6) * 0.3, 0.7, 1.0);
	n = normalize(n + (right * (r.r * 2.0 - 1.0) + up * (r.g * 2.0 - 1.0)) * mix(0.5, 1.1, age) * (1.0 - smoothstep(40.0, 120.0, far_m)));
	if (surface_on <= 0.0) return;

	colour *= 1.0 + 0.10 * (h3 - 0.5) * vec3(1.0, 0.9, 0.7);              // a house's tone is never quite the neighbour's
	float near = relief_left(far_m);
	if (near > 0.0) {
		vec4 d = surface_read(2, at, dx, dy);
		float k = mix(0.5, 1.35, h2);                          // floated smooth to rough cast
		n = normalize(n + (right * d.x + up * d.y) * near * k);
		rough += d.z * near;
		colour *= mix(1.0, d.w, near * k);
	}
	if (!upright) return;
	// clouds, 1 the strongest: of 6 m, of 2 to 3 m, and small ones for ragged edges; the picture's own spread is a tenth
	float w1 = clamp((textureGrad(weather_tex, at / 24.0, dx / 24.0, dy / 24.0).r - 0.5) * 5.0, -1.0, 1.0);
	float w2 = clamp((textureGrad(weather_tex, at.yx / 8.0 + 0.31, dx.yx / 8.0, dy.yx / 8.0).r - 0.5) * 5.0, -1.0, 1.0);
	float w3 = clamp((textureGrad(weather_tex, at / 2.0, dx / 2.0, dy / 2.0).r - 0.5) * 5.0, -1.0, 1.0);
	float run = clamp((textureGrad(weather_tex, at / 8.0, dx / 8.0, dy / 8.0).b - 0.5) * 4.5, -1.0, 1.0);       // streaks from above to below
	float cloud = 0.60 * w1 + 0.40 * w2;

	// lime wash fades in clouds: where it is thin the pale ground shows, where it is thick the tone is full
	float grey = dot(colour, vec3(0.30, 0.59, 0.11));
	vec3 pale = mix(colour, vec3(grey) * vec3(1.10, 1.07, 1.00), 0.55) * 1.16;
	float sun = clamp(n.z * 0.9 - abs(n.x) * 0.1, 0.0, 1.0), shade = clamp(-n.z, 0.0, 1.0);
	colour = mix(colour, pale, clamp((0.04 + 0.42 * age) * (0.45 + 0.45 * cloud + 0.30 * sun), 0.0, 0.5));
	colour *= 1.0 + mix(0.015, 0.11, age) * (0.65 * w1 + 0.55 * w2) + mix(0.010, 0.045, age) * w3;
	colour *= 1.0 + mix(0.010, 0.070, age) * run;
	// the north side stays damp and greens
	colour = mix(colour, colour * vec3(0.74, 0.79, 0.64), shade * smoothstep(0.05, 0.8, 0.8 * w1 + 0.5 * w2 + 0.5 * (age - 0.4)) * (0.03 + 0.30 * age * age));

	// pieces mended: cement that nobody painted, or paint that is not quite the same. Half a metre to one and a half, by hand
	vec2 g = at / vec2(4.8, 3.2), id = floor(g);
	if (years == 4 && hash_at(id, 1.0) < 0.16) {
		vec2 half_m = vec2(0.22 + 0.50 * hash_at(id, 4.0), 0.18 + 0.42 * hash_at(id, 5.0));
		vec2 mid = vec2(1.0 + 2.8 * hash_at(id, 2.0), 0.9 + 1.4 * hash_at(id, 3.0));
		vec2 off = fract(g) * vec2(4.8, 3.2) - mid;
		off.x += off.y * 0.5 * (hash_at(id, 7.0) - 0.5);                              // never square
		float ragged = clamp((textureGrad(weather_tex, at / 0.75, dx / 0.75, dy / 0.75).r - 0.5) * 5.0, -1.0, 1.0);
		vec2 o = abs(off) - half_m + 0.22;
		float rim = length(max(o, vec2(0.0))) + min(max(o.x, o.y), 0.0) - 0.22 + 0.13 * w3 + 0.07 * ragged;      // m, 0 at the edge
		float soft_m = 0.03 + length(abs(dx) + abs(dy));
		float h = hash_at(id, 6.0);
		vec3 other = h < 0.45 ? mix(colour, vec3(0.44, 0.43, 0.40) * (0.9 + 0.2 * h1), 0.45) : colour * (h < 0.75 ? 1.10 : 0.90);
		colour = mix(colour, other, 1.0 - smoothstep(-soft_m, soft_m, rim));
	}
	if (foot < -50.0) return;

	// damp climbs from the ground: dark and ragged, with a pale rim of salts where it dries
	float reach = (years == 2 ? 0.20 : mix(0.25, 0.95, age)) * (1.0 + 0.40 * w2 + 0.30 * w3 + 0.20 * w1);
	float damp = 1.0 - smoothstep(reach * 0.55, reach, foot);
	float salt = smoothstep(reach * 0.8, reach, foot) * (1.0 - smoothstep(reach, reach * 1.35 + 0.05, foot));
	colour = mix(colour, colour * vec3(0.60, 0.57, 0.50), damp * (0.18 + 0.50 * age));
	colour *= 1.0 + 0.13 * salt * age;
	rough -= 0.12 * damp;
	if (!base) {
		// under the eaves: soot and dust, that the rain draws down in tongues
		float tongue = 0.25 + (0.5 + 1.5 * age) * clamp(0.40 + 0.80 * run + 0.15 * w3, 0.0, 1.4);
		float under = 1.0 - smoothstep(0.0, tongue, eave);
		colour *= 1.0 - under * (0.07 + 0.24 * age) * vec3(0.92, 1.0, 1.08);
	}
	// where the plaster of an old house has come off, the wall of field stones shows, low down: higher up the spots were so small
	// that from across the street only their dark rim was seen, like black leaves
	if (years == 4) {
		float fall = 0.65 * w1 + 0.80 * w2 + 0.16 * w3 + 0.85 * (1.0 - smoothstep(0.2, 2.2, foot)) - 1.5 * smoothstep(1.4, 2.2, foot) - 0.25 * step(0.0, eave) * (1.0 - smoothstep(0.0, 1.0, eave));
		float edge = 1.22 - 0.25 * (age - 0.7);
		float wide = 0.05 + 0.25 * length(abs(dx) + abs(dy));
		float gone = smoothstep(edge, edge + wide, fall);
		if (gone > 0.0) {
			vec2 su = at / 2.4;
			vec3 sc = textureGrad(house_colour, vec3(su, 2.0), dx / 2.4, dy / 2.4).rgb, sr = textureGrad(house_relief, vec3(su, 2.0), dx / 2.4, dy / 2.4).rgb;
			float lip = (1.0 - smoothstep(edge, edge + wide * 3.0, fall));                // the plaster's thickness throws a shadow
			colour = mix(colour, sc * vec3(1.45, 1.40, 1.32) * (1.0 - 0.40 * lip), gone);
			n = normalize(n + (right * (sr.r * 2.0 - 1.0) + up * (sr.g * 2.0 - 1.0)) * 1.3 * gone * (1.0 - smoothstep(40.0, 120.0, far_m)));
			rough = mix(rough, 0.95, gone);
		}
	}
}

// How much of a pixel (px metres wide) a joint covers, whose middle is d away; joints come every `pitch` metres
float joint_in(float d, float wide, float px, float pitch) {
	return mix(clamp((wide * 0.5 - d) / max(px, 1e-4) + 0.5, 0.0, 1.0), wide / pitch, smoothstep(0.35 * pitch, pitch, px));
}

// The colours that the city gives its houses (citta.py, STONE and BRICK) lie in groups; within a group they are too close to
// be told apart by the vertices' eight bits. Slabs: 1 gneiss, 2 travertine, 3 concrete, 4 pale plates, 5 dark plates.
// Bricks: 1 dark, 2 red, 3 the colour of the house, 4 yellow, 5 whitewashed.
int look_of(bool brick, vec3 own) {
	vec2 q = log(max(own.rb, vec2(0.004)) / max(own.g, 0.004));
	if (brick) return q.x > 1.0 ? 1 : q.x > 0.83 ? 2 : q.x > 0.66 ? 3 : q.x > 0.50 ? 4 : 5;
	return q.x > 0.14 ? 2 : q.y < -0.163 ? 1 : q.y > -0.11 ? 3 : 4;
}

// Bricks and slabs, laid by the place on the map. look: as above, 0: the colour of the house decides
void block_add(bool brick, int look, vec3 place, vec3 own, float foot, float eave, float far_m, inout vec3 n, inout vec3 colour, inout float rough) {
	vec3 px = dFdx(place), py = dFdy(place), a = abs(n), right, up = vec3(0.0, 1.0, 0.0);
	vec2 at, dx, dy;
	if (a.y > 0.6) {
		at = place.xz; dx = px.xz; dy = py.xz; right = vec3(1.0, 0.0, 0.0); up = vec3(0.0, 0.0, -1.0);
	} else if (a.x > a.z) {
		at = vec2(place.z, -place.y); dx = vec2(px.z, -px.y); dy = vec2(py.z, -py.y); right = vec3(0.0, 0.0, 1.0);
	} else {
		at = vec2(place.x, -place.y); dx = vec2(px.x, -px.y); dy = vec2(py.x, -py.y); right = vec3(1.0, 0.0, 0.0);
	}
	if (look == 0) look = look_of(brick, own);
	float h1 = hash_of(own, 1.0);
	// its own colour, as light or dark as the house's (the vertices darken towards the ground)
	vec4 mine = brick ? (look == 1 ? vec4(0.13, 0.055, 0.045, 0.13) : look == 2 ? vec4(0.34, 0.105, 0.055, 0.18) : look == 4 ? vec4(0.50, 0.35, 0.17, 0.27) :
			look == 5 ? vec4(0.60, 0.58, 0.53, 0.38) : vec4(0.0)) :
			look == 1 ? vec4(0.235, 0.255, 0.265, 0.53) : look == 2 ? vec4(0.62, 0.49, 0.33, 0.46) : look == 3 ? vec4(0.34, 0.34, 0.32, 0.32) :
			look == 4 ? vec4(0.66, 0.67, 0.66, 0.47) : vec4(0.075, 0.080, 0.088, 0.47);
	if (mine.a > 0.0) colour = mix(colour, mine.rgb * clamp(colour.g / mine.a, 0.45, 1.35), 0.85);
	// size of a block, joint, how far each row is moved, how different the blocks are, how rough
	vec2 size = vec2(0.25, 0.075);
	float wide = 0.011, slide = 0.5, differ = 0.20, holes = 0.0;
	vec3 joint = vec3(0.40, 0.38, 0.34);
	rough = 0.88;
	if (!brick) {
		joint = colour * 0.30;
		if (look == 1) { size = vec2(1.20, 0.60); wide = 0.010; differ = 0.13; rough = 0.62; }                           // gneiss
		else if (look == 2) { size = vec2(0.96, 0.48); wide = 0.006; slide = 0.0; differ = 0.08; rough = 0.55; }          // travertine
		else if (look == 3) { size = vec2(2.40, 1.20); wide = 0.014; slide = 0.0; differ = 0.05; rough = 0.80; holes = 1.0; }   // concrete
		else { size = vec2(0.60, 3.00); wide = 0.012; slide = 0.0; differ = 0.035; rough = 0.42; }                        // tall plates
	}
	vec2 g = at / size;
	float row = floor(g.y);
	g.x += slide * mod(row, 2.0);
	vec2 id = vec2(floor(g.x), row), q = fract(g), pw = abs(dx) + abs(dy);
	vec2 d = (0.5 - abs(q - 0.5)) * size;                                      // to the nearest joints, m
	float j = max(joint_in(d.x, wide, pw.x, size.x), joint_in(d.y, wide, pw.y, size.y));
	float seen = 1.0 - smoothstep(0.3, 1.0, max(pw.x / size.x, pw.y / size.y));             // can single blocks be told apart
	float tone = hash_at(id, 1.0) - 0.5, kind = hash_at(id, 2.0);
	vec3 one = vec3(1.0 + 2.0 * differ * tone);
	if (brick) one *= mix(vec3(1.0), kind > 0.86 ? vec3(0.62, 0.60, 0.66) : kind < 0.14 ? vec3(1.16, 1.08, 0.94) : vec3(1.0), 0.8);
	else one *= 1.0 + 0.05 * (kind - 0.5) * vec3(1.0, 0.0, -1.0);
	colour *= mix(vec3(1.0), one, seen);

	// the grain: of gneiss in stretched clouds, of travertine in level bands with pores
	vec2 gs = brick ? vec2(0.9, 0.9) : look == 1 ? vec2(2.4, 0.6) : look == 2 ? vec2(4.0, 0.25) : vec2(2.0, 2.0);
	vec2 own_at = at + (brick ? vec2(0.0) : vec2(hash_at(id, 3.0), hash_at(id, 4.0)) * 7.0);
	float grain = clamp((textureGrad(weather_tex, own_at / gs, dx / gs, dy / gs).r - 0.5) * 5.0, -1.0, 1.0);
	colour *= 1.0 + grain * (brick ? 0.10 : look <= 2 ? 0.13 : 0.06);
	if (holes > 0.0) {
		vec2 t = abs(abs(q - 0.5) - vec2(0.25, 0.30)) * size;
		float r = length(t);
		float dot_ = (1.0 - smoothstep(0.014 - 0.5 * pw.x, 0.018 + 0.5 * pw.x, r)) * (1.0 - smoothstep(0.02, 0.06, pw.x));
		colour *= 1.0 - 0.55 * dot_;
	}
	float near = relief_left(far_m);
	if (near > 0.0) {
		vec4 s = surface_read(1, at, dx, dy);
		n = normalize(n + (right * s.x + up * s.y) * near * (brick ? 1.0 : 0.45));
		colour *= mix(1.0, s.w, near * 0.7);
	}
	// no slab hangs quite in line with the next: the sky in them jumps; and the rims are round
	n = normalize(n + (right * (hash_at(id, 5.0) - 0.5) + up * (hash_at(id, 6.0) - 0.5)) * (brick ? 0.05 : 0.018) * seen);
	vec2 rim = (1.0 - smoothstep(vec2(wide * 0.5), vec2(wide * 0.5 + 0.007), d)) * sign(q - 0.5);
	n = normalize(n + (right * rim.x - up * rim.y) * 0.5 * (1.0 - smoothstep(0.004, 0.012, max(pw.x, pw.y))));
	colour = mix(colour, joint, j * (brick ? 0.85 : 0.75));
	rough = mix(rough, 0.95, j);
	if (surface_on <= 0.0 || a.y > 0.6) return;

	// weather: clouds, streaks, a dark foot and rim
	float w1 = clamp((textureGrad(weather_tex, at / 24.0, dx / 24.0, dy / 24.0).r - 0.5) * 5.0, -1.0, 1.0);
	float w3 = clamp((textureGrad(weather_tex, at / 6.0, dx / 6.0, dy / 6.0).r - 0.5) * 5.0, -1.0, 1.0);
	float run = clamp((textureGrad(weather_tex, at / 8.0, dx / 8.0, dy / 8.0).b - 0.5) * 4.5, -1.0, 1.0);
	float age = 0.25 + 0.65 * h1;
	colour *= 1.0 + age * (0.13 * w1 + 0.07 * w3 + (holes > 0.0 ? 0.16 : 0.08) * run);
	if (foot > -50.0) {
		float damp = 1.0 - smoothstep(0.15, 0.55 + 0.4 * w3, foot);
		colour *= 1.0 - damp * 0.30 * vec3(0.9, 1.0, 1.15);
		colour *= 1.0 - (1.0 - smoothstep(0.0, 0.5 + 1.2 * age * clamp(0.4 + 0.8 * run, 0.0, 1.3), eave)) * 0.28 * age;
	}
}

// Stone and roofs: the layer on the uv of the mesh (its courses follow the fall of the roof), in the colour of the vertices
void house_add(int kind, vec2 uv, vec3 own, vec3 place, vec3 t, vec3 b, float far_m, inout vec3 n, inout vec3 colour, inout float rough) {
	float l = float(kind - RUBBLE + 2);
	vec3 r = texture(house_relief, vec3(uv, l)).rgb;
	vec3 c = texture(house_colour, vec3(uv, l)).rgb;
	colour *= c;
	rough = clamp(0.55 + 0.5 * r.b, 0.6, 1.0);
	bool roof = kind != RUBBLE, tiles = kind == COPPI || kind == TEGOLE;
	vec2 s = (r.rg * 2.0 - 1.0) * (tiles ? 2.0 : 1.3) * (1.0 - smoothstep(tiles ? 120.0 : 60.0, tiles ? 320.0 : 200.0, far_m));
	if (tiles) {
		// curved tiles of clay: the channel between two rows lies in its own shade, and the clay is red under the dust of the photo
		colour *= 1.0 - 0.62 * smoothstep(0.25, 0.95, length(r.rg * 2.0 - 1.0));
		colour *= mix(vec3(1.0), vec3(0.98, 0.64, 0.47), 0.45 + 0.50 * hash_of(own, 5.0));
	}
	vec3 flat_n = n;
	n = normalize(n * sqrt(max(0.04, 1.0 - dot(s, s))) + t * s.x + b * s.y);
	if (surface_on <= 0.0) return;
	vec2 at = roof ? place.xz : (abs(n.x) > abs(n.z) ? vec2(place.z, -place.y) : vec2(place.x, -place.y));
	vec2 dx = dFdx(at), dy = dFdy(at);
	float w1 = textureGrad(weather_tex, at / 24.0, dx / 24.0, dy / 24.0).r - 0.5, w2 = textureGrad(weather_tex, at / 3.0, dx / 3.0, dy / 3.0).r - 0.5;
	float old = hash_of(own, 1.0);
	// no two roofs were laid in the same year; one slope is darker where it stays wet
	colour *= 1.0 + 0.18 * (hash_of(own, 2.0) - 0.5) + (0.5 + 0.5 * old) * (0.50 * w1 + 0.45 * w2);
	float moss = textureGrad(weather_tex, at / 12.0, dx / 12.0, dy / 12.0).a * smoothstep(0.25, 1.0, old) * (roof ? 0.35 + 0.65 * clamp(-flat_n.z * 2.0, 0.0, 1.0) : 0.35);
	colour = mix(colour, vec3(0.060, 0.070, 0.030) + colour * 0.30, moss * 0.75);
	rough = mix(rough, 0.97, moss);
}

// Windows, shutters, doors. The atlas has a depth: near by the eye sees past the reveal onto the bars and panes.
// `v`: from the eye to the pixel, in the axes t, b, n of the quad (n towards the eye); `start`: the depth at which the look
// begins, what stands farther out is flat.
// Bars, panes and curtains lie in one plane, at the depth of the glass: the bars are not 2 cm in front of it, and the picture does not
// hold what is behind them. A search for each tore the curtains, and a choice for each pixel gave the bars teeth; in one plane the
// filter of the picture keeps the edges smooth. Only what stands clearly in front, reveal and shutter box, is searched for.
const float GLASS = 0.40;               // every casement of the two atlases is there

vec2 opening_uv(sampler2D relief, vec2 size_m, float start, vec2 uv, vec3 v, float far_m, vec2 dx, vec2 dy) {
	float k = 1.0 - smoothstep(18.0, 30.0, far_m);
	if (k <= 0.0 || v.z > -0.05) return uv;
	vec2 slide = v.xy / -v.z * vec2(1.0, -1.0) * DEPTH_M / size_m * k;           // for a depth of 1
	const int N = 5;
	float step_d = (GLASS - start) / float(N), at = start, before = 0.0;
	if (step_d <= 0.0) return uv;
	vec2 p = uv;
	for (int i = 0; i < N; i++) {
		float d = max(start, textureGrad(relief, p, dx, dy).a);
		if (d <= at && d < 0.34) {
			float over = at - d, under = max(before, 1e-4);
			return p - slide * step_d * (over / (over + under)) * step(1.0, float(i));
		}
		before = max(d - at, 0.0);
		at += step_d;
		p += slide * step_d;
	}
	return p;
}
