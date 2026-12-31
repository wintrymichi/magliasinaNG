// The houses: plaster, stone, roofs and openings over what the packs bring. The pictures are the game's own (tools/make_house_textures.py), so every
// pack has them, old or new. Kinds of world/surfaces.gd from WALL on; the pack's own pictures are switched off for these materials there.

global uniform sampler2DArray house_colour : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
global uniform sampler2DArray house_relief : filter_linear_mipmap_anisotropic, repeat_enable;     // normal x, y, roughness
// the uv of an opening has whole numbers on top of its place in the atlas
global uniform sampler2D openings_colour : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
global uniform sampler2D openings_relief : filter_linear_mipmap_anisotropic, repeat_enable;      // normal x, y, roughness, depth

const int WALL = 11;                    // plaster in the colour of the vertices
const int RUBBLE = 12;                  // then the layers of house_colour from 2 on
const int PIODE = 13;
const int COPPI = 14;
const int TEGOLE = 15;
const int OPENING = 16;
const int PLINTH = 17;                  // the rendered base of a house: cement, dirtier than the wall

const float WALL_M = 4.8;               // goes into 384 (detail.gdshaderinc)
const float DEPTH_M = 0.32;             // openings_relief.a: 0 is 8 cm in front of the wall, 1 is 24 cm behind it
const vec2 ATLAS_M = vec2(4096.0, 2048.0) / 136.0;

// a number of the house from its colour. The walls get darker towards the ground in the vertices, so only the ratios count, and nothing may
// jump with them: a small error has to stay a small one
float hash_of(vec3 c, float s) {
	vec2 q = log(max(c.rb, vec2(0.004)) / max(c.g, 0.004));
	return 0.5 + 0.5 * sin(q.x * (23.0 + 9.0 * s) + q.y * (17.0 + 5.0 * s) + s * 2.4);
}

float hash_at(vec2 c, float s) {
	return fract(sin(dot(c, vec2(127.1, 311.7)) + s * 74.7) * 43758.5453);
}

// Plaster. `own`: the colour of the house (the same over all of it); `foot`, `eave`: metres over the ground and under the top of the wall, -100: not known
void wall_add(bool base, vec3 place, vec3 own, float foot, float eave, float far_m, inout vec3 n, inout vec3 colour, inout float rough) {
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
	float age = h1 * h1 * 0.85 + 0.15 * h2;                       // most houses are kept well
	if (base) {
		colour = mix(vec3(dot(colour, vec3(0.30, 0.59, 0.11))), colour, 0.30) * vec3(0.86, 0.84, 0.80);
		age = 0.45 + 0.5 * age;
	}
	float layer = age > 0.42 ? 1.0 : 0.0;
	vec2 uv = at / WALL_M;
	vec3 c = textureGrad(house_colour, vec3(uv, layer), dx / WALL_M, dy / WALL_M).rgb / 0.775;          // 1 in the mean
	vec3 wide = textureGrad(house_colour, vec3(uv.yx * 0.25 + 0.37, 1.0), dx.yx / WALL_M * 0.25, dy.yx / WALL_M * 0.25).rgb / 0.775;
	vec3 r = textureGrad(house_relief, vec3(uv, layer), dx / WALL_M, dy / WALL_M).rgb;
	float strong = mix(0.55, 1.25, age);
	colour *= max(vec3(0.05), 1.0 + (c - 1.0) * strong) * max(vec3(0.05), 1.0 + (wide - 1.0) * mix(0.18, 0.42, age));
	rough = clamp(0.90 + (r.b - 0.6) * 0.3, 0.7, 1.0);
	n = normalize(n + (right * (r.r * 2.0 - 1.0) + up * (r.g * 2.0 - 1.0)) * mix(0.9, 1.3, age) * (1.0 - smoothstep(40.0, 120.0, far_m)));
	if (surface_on <= 0.0) return;

	// lime and silicate paints are never as pure as the colour in the plan: the strongest tones come down to those of real fronts
	float most = max(colour.r, max(colour.g, colour.b)), least = min(colour.r, min(colour.g, colour.b));
	float pure = (most - least) / max(most, 0.001);
	colour = mix(vec3(mix(dot(colour, vec3(0.30, 0.59, 0.11)), most, 0.65)), colour, 1.0 - 0.20 * smoothstep(0.55, 1.0, pure));
	// a house's tone is never quite the neighbour's
	colour *= 1.0 + 0.10 * (h3 - 0.5) * vec3(1.0, 0.9, 0.7);
	float near = relief_left(far_m);
	if (near > 0.0) {
		vec4 d = surface_read(2, at, dx, dy);
		float k = mix(0.5, 1.35, h2);                          // floated smooth to rough cast
		n = normalize(n + (right * d.x + up * d.y) * near * k);
		rough += d.z * near;
		colour *= mix(1.0, d.w, near * k);
	}
	if (!upright) return;
	float w1 = textureGrad(weather_tex, at / 24.0, dx / 24.0, dy / 24.0).r - 0.5;
	float w2 = textureGrad(weather_tex, at.yx / 6.0, dx.yx / 6.0, dy.yx / 6.0).r - 0.5;
	// the sun bleaches the south side, the north side stays damp and greens
	float sun = clamp(n.z * 0.9 - abs(n.x) * 0.1, 0.0, 1.0), shade = clamp(-n.z, 0.0, 1.0);
	float grey = dot(colour, vec3(0.30, 0.59, 0.11));
	colour = mix(colour, mix(vec3(grey), vec3(0.75, 0.73, 0.68), 0.25) , sun * (0.07 + 0.13 * age));
	float algae = shade * smoothstep(0.02, 0.35, w1 + 0.8 * w2 + 0.35 * (age - 0.5)) * (0.15 + 0.45 * age);
	colour = mix(colour, colour * vec3(0.72, 0.77, 0.64), algae);
	// rain runs down in streaks that begin high and fade
	float run = textureGrad(weather_tex, at / 8.0, dx / 8.0, dy / 8.0).b - 0.5;
	colour *= 1.03 + run * mix(0.10, 0.36, age);
	// pieces of the wall mended or painted over in a tone that is not quite the same
	vec2 g = at / vec2(3.2, 2.4), id = floor(g), q = fract(g);
	float mended = step(1.0 - 0.10 * age, hash_at(id, 1.0));
	if (mended > 0.0) {
		vec2 lo = vec2(hash_at(id, 2.0), hash_at(id, 3.0)) * 0.4, hi = 1.0 - vec2(hash_at(id, 4.0), hash_at(id, 5.0)) * 0.4;
		vec2 soft = max(vec2(0.012), fwidth(g)) ;
		vec2 e = smoothstep(lo, lo + soft, q + 0.05 * w2) * (1.0 - smoothstep(hi - soft, hi, q + 0.05 * w2));
		colour *= 1.0 + e.x * e.y * (0.16 * (hash_at(id, 6.0) - 0.35));
	}
	if (foot > -50.0) {
		// splashes and damp at the foot, with an edge that climbs and falls; the top stays dry and clean under the eaves, dirty just below them
		float damp = 1.0 - smoothstep(0.05, 0.55 + 0.9 * age + 1.2 * w2 + 0.8 * w1, foot);
		colour = mix(colour, colour * vec3(0.56, 0.52, 0.45), damp * (0.45 + 0.35 * age));
		rough -= 0.10 * damp;
		float under = (1.0 - smoothstep(0.0, 0.7 + 0.8 * w2, eave)) * (0.18 + 0.30 * age);
		if (!base) colour *= 1.0 - under;
		// one floor weathers a little differently from the next
		colour *= 1.0 + 0.05 * (hash_at(vec2(floor(foot / 2.9), 0.0), 9.0) - 0.5);
	}
}

// Stone and roofs: the layer on the uv of the mesh (its courses follow the fall of the roof), in the colour of the vertices
void house_add(int kind, vec2 uv, vec3 own, vec3 place, vec3 t, vec3 b, float far_m, inout vec3 n, inout vec3 colour, inout float rough) {
	float l = float(kind - RUBBLE + 2);
	vec3 r = texture(house_relief, vec3(uv, l)).rgb;
	vec3 c = texture(house_colour, vec3(uv, l)).rgb;
	colour *= c;
	rough = clamp(0.55 + 0.5 * r.b, 0.6, 1.0);
	vec2 s = (r.rg * 2.0 - 1.0) * 1.3 * (1.0 - smoothstep(60.0, 200.0, far_m));
	bool roof = kind != RUBBLE;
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

// Windows, shutters, doors. The atlas has a depth: near by the eye sees past the reveal onto the pane, and through the pane to the
// curtain. `v`: from the eye to the pixel, in the axes t, b, n of the quad (n towards the eye)
vec2 opening_uv(vec2 uv, vec3 v, float far_m, vec2 dx, vec2 dy) {
	float k = 1.0 - smoothstep(18.0, 30.0, far_m);
	if (k <= 0.0 || v.z > -0.05) return uv;
	const float WALL_AT = 0.27;                                 // a little behind the wall; what stands out of it is in the mesh
	vec2 slide = v.xy / -v.z * vec2(1.0, -1.0) * DEPTH_M / ATLAS_M * k;           // for a depth of 1
	const int N = 10;
	float at = WALL_AT, step_d = (1.0 - WALL_AT) / float(N), before = 0.0;
	vec2 p = uv;
	for (int i = 0; i < N; i++) {
		float d = max(WALL_AT, textureGrad(openings_relief, p, dx, dy).a);
		if (d <= at) {
			float over = at - d, under = max(before, 1e-4);
			return p - slide * step_d * (over / (over + under)) * step(1.0, float(i));
		}
		before = d - at;
		at += step_d;
		p += slide * step_d;
	}
	return p;
}
