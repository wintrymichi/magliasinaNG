// Walls along the roads: masonry and concrete out of walls.png (godot/texgen, src/walls.rs), 4 m a layer. Normal x, y, tone (0.5: nothing), and
// the stone's own number, 0 in a joint. Masonry has two layers that fit beside each other: which of them lies on a piece of 4 m a dice says.
// What kind a wall is its material says (Surfaces.AGES), and where the map does not, the place: each piece of country of 96 m has its masons.

global uniform sampler2DArray wall_tex : filter_linear_mipmap_anisotropic, repeat_enable;

const int MASONRY = 22;
const int CAST = 23;
const float COURSE_M = 4.0;             // goes into 384
const float COUNTRY_M = 96.0;
const float STONE_TILE = 3.0;           // metres a repeat of the map's uv: walls.py, WALL_TILE ...
const float CAST_TILE = 4.0;            // ... and of every wall whose look has a name (wall_looks.py)

// at: metres, x along the wall and y down; top: seen from above
void roadwall_add(bool cast, int look, vec2 uv, vec3 place, float foot, float eave, float far_m, inout vec3 n, inout vec3 colour, inout float rough) {
	vec3 px = dFdx(place), py = dFdy(place);
	bool top = n.y > 0.6;
	vec2 at, dx, dy;
	vec3 right, up = vec3(0.0, 1.0, 0.0);
	if (top) {
		at = place.xz; dx = px.xz; dy = py.xz; right = vec3(1.0, 0.0, 0.0); up = vec3(0.0, 0.0, -1.0);
	} else if (look == 9) {
		if (abs(n.x) > abs(n.z)) { at = vec2(place.z, -place.y); dx = vec2(px.z, -px.y); dy = vec2(py.z, -py.y); right = vec3(0.0, 0.0, 1.0); }
		else { at = vec2(place.x, -place.y); dx = vec2(px.x, -px.y); dy = vec2(py.x, -py.y); right = vec3(1.0, 0.0, 0.0); }
	} else {
		float m = cast || look > 0 ? CAST_TILE : STONE_TILE;
		at = vec2(uv.x * m, -place.y); dx = vec2(dFdx(uv.x) * m, -px.y); dy = vec2(dFdy(uv.x) * m, -py.y);
		right = normalize(vec3(n.z, 0.0, -n.x) + vec3(1e-6, 0.0, 0.0));
		if (dot(right, px) * dx.x + dot(right, py) * dy.x < 0.0) right = -right;
	}
	vec2 country = mod(floor(place.xz / COUNTRY_M), 384.0 / COUNTRY_M);
	float h1 = hash_at(country, 1.0), h2 = hash_at(country, 2.0), h3 = hash_at(country, 3.0);
	if (look == 0 || look == 9) look = cast ? (h1 < 0.38 ? 1 : h1 < 0.70 ? 2 : 4) : (h1 < 0.45 ? 1 : h1 < 0.75 ? 2 : 3);
	// the top: stone slabs, or a beam of concrete cast on the wall
	bool beam = !cast && top && h3 > 0.45;
	if (top && !cast) look = 2;
	if (beam || cast && top) { cast = true; look = 4; }

	vec2 cell = floor(at / COURSE_M);
	float layer = cast ? float(7 + look) : float(look * 2 - 2) + step(0.5, hash_at(mod(cell, 64.0) + country * 7.0, 4.0));
	vec4 t = textureGrad(wall_tex, vec3(at / COURSE_M, layer), dx / COURSE_M, dy / COURSE_M);
	float tone = t.b * 2.0, joint = cast ? 0.0 : 1.0 - smoothstep(0.10, 0.30, t.a), stone = clamp((t.a - 0.35) / 0.65, 0.0, 1.0);

	vec3 c;
	if (cast) {
		c = mix(vec3(0.300, 0.290, 0.265), vec3(0.225, 0.225, 0.220), h2) * (look == 4 ? vec3(0.94, 0.90, 0.82) : vec3(1.0));
		rough = 0.88;
	} else {
		// gneiss of the valleys: grey and bluish, grey and rusty, pale granite
		vec3 a, b;
		if (h2 < 0.40) { a = vec3(0.150, 0.162, 0.172); b = vec3(0.235, 0.215, 0.180); }
		else if (h2 < 0.75) { a = vec3(0.160, 0.155, 0.145); b = vec3(0.265, 0.195, 0.125); }
		else { a = vec3(0.265, 0.265, 0.255); b = vec3(0.200, 0.190, 0.170); }
		c = mix(a, b, smoothstep(0.25, 0.95, stone));
		c = mix(c, look == 3 || look == 4 ? vec3(0.150, 0.140, 0.120) : vec3(0.290, 0.270, 0.235) * (0.75 + 0.5 * h3), joint);
		rough = mix(0.82, 0.95, joint);
	}
	colour = c * (cast ? 1.0 + 1.35 * (tone - 1.0) : 1.00 * tone);
	vec2 s = (t.rg * 2.0 - 1.0) * (cast ? 1.0 : 1.25) * (1.0 - smoothstep(60.0, 180.0, far_m));
	vec3 flat_n = n;
	n = normalize(n * sqrt(max(0.04, 1.0 - dot(s, s))) + right * s.x + up * s.y);
	if (surface_on <= 0.0) return;

	float near = relief_left(far_m);
	if (near > 0.0) {
		vec4 d = surface_read(cast ? 1 : 2, at, dx, dy);
		n = normalize(n + (right * d.x + up * d.y) * near * (cast ? 0.6 : 0.9));
		colour *= mix(1.0, d.w, near * 0.6);
	}
	// what the weather does, in clouds of 24, 6 and 2 m, and in streaks from above to below
	float w1 = clamp((textureGrad(weather_tex, at / 24.0, dx / 24.0, dy / 24.0).r - 0.5) * 5.0, -1.0, 1.0);
	// The grain of the moss is square and lay level on the wall, and the steep step below made big pixels of it: turned by 3-4-5 (a whole number of
	// repeats in 384 m still), read no finer than 2.5 cm, and its edge is broken by the wall's own grain.
	const mat2 SKEW = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * (13.0 / 76.8);
	float soft = max(2.0, 0.025 / max(max(length(dx), length(dy)), 1e-5));
	vec4 b6 = textureGrad(weather_tex, SKEW * at + 0.37, SKEW * dx * soft, SKEW * dy * soft);
	float w2 = clamp((b6.r - 0.5) * 5.0, -1.0, 1.0);
	float run = clamp((textureGrad(weather_tex, at / 8.0, dx / 8.0, dy / 8.0).b - 0.5) * 4.5, -1.0, 1.0);
	run *= 0.55 + 0.55 * w1 + 0.35 * h3;                                            // not the same all along
	colour *= 1.0 + 0.20 * w1 + 0.13 * w2;
	float shade = clamp(-flat_n.z, 0.0, 1.0);                                          // the north side stays damp
	if (top) {
		colour *= 1.0 - 0.10 * clamp(w2 + 0.3, 0.0, 1.0);
	} else {
		colour *= 1.0 + (cast ? 0.30 : 0.14) * min(run, 0.3);
		if (cast) colour = mix(colour, colour * vec3(1.16, 0.98, 0.76), clamp(run * w1, 0.0, 1.0) * 0.5);           // rust and lime
	}
	float moss = smoothstep(0.15, 0.85, b6.a * (0.65 + 0.5 * w1 + 0.45 * shade + (top ? 0.25 : 0.0) + 0.25 * joint + 1.2 * (tone - 1.0)));
	if (foot > -50.0 && !top) {
		float damp = 1.0 - smoothstep(0.10, 0.75 + 0.45 * w2, foot);
		colour *= 1.0 - damp * vec3(0.34, 0.33, 0.38);
		moss = max(moss, damp * smoothstep(0.35, 0.75, b6.a + 0.25 * shade));
		colour *= 1.0 - (1.0 - smoothstep(0.0, 0.25 + 0.9 * clamp(0.3 - run, 0.0, 1.0), eave)) * 0.30;      // what runs from the top
		rough -= 0.10 * damp;
	}
	moss *= cast ? 0.55 : 0.75;
	colour = mix(colour, vec3(0.052, 0.066, 0.024) * (0.5 + tone) + colour * 0.22, moss);
	rough = clamp(mix(rough, 0.97, moss), 0.05, 1.0);
}
