// Fine relief, roughness and shade of roads, walls and ground, and what the weather does over many metres. Two pictures for the
// whole game, drawn by godot/texgen; laid by the place on the map, not by the uv, so nothing in the zone packs has to know.
// The scene's origin moves by whole tiles of 384 m (world_origin.gd): every size here goes into 384 a whole number of times.

global uniform sampler2DArray surface_tex : filter_linear_mipmap_anisotropic, repeat_enable;   // normal x, y, roughness, shade
global uniform sampler2D weather_tex : filter_linear_mipmap_anisotropic, repeat_enable;        // clouds, stains, streaks, moss
global uniform float surface_on;       // 0: none of it (Bassa, and before the pictures are there)

const float RELIEF_M = 55.0;           // beyond it a pixel is wider than the relief, and nothing is read

// in the order of world/surfaces.gd, KINDS: asphalt, concrete, plaster, grass, litter, gravel, rock, soil
const float SURFACE_M[8] = {2.0, 3.0, 2.0, 3.0, 3.0, 2.0, 6.0, 3.0};
const float SURFACE_BUMP[8] = {1.3, 1.1, 0.8, 1.2, 1.2, 1.2, 1.1, 1.3};
// how strong the shade is, and how strong the patches of half a metre to three metres are that still show where the relief is too fine to see
const float SURFACE_SHADE[8] = {1.35, 1.2, 1.0, 1.5, 1.3, 1.2, 1.2, 1.3};
const float SURFACE_PATCH[8] = {0.22, 0.12, 0.00, 0.85, 0.75, 0.45, 0.45, 0.60};
const vec4 SURFACE_WEATHER[8] = {
	vec4(0.40, 0.42, 0.00, 0.00), vec4(0.30, 0.25, 0.30, 0.30), vec4(0.12, 0.00, 0.18, 0.05), vec4(0.60, 0.00, 0.00, 0.00),
	vec4(0.36, 0.00, 0.00, 0.30), vec4(0.26, 0.10, 0.00, 0.12), vec4(0.34, 0.00, 0.24, 0.45), vec4(0.36, 0.14, 0.00, 0.10)};

// one kind of surface near by: slope of the normal in the picture's axes (x right, y up), roughness, shade as a factor
vec4 surface_read(int kind, vec2 at, vec2 dx, vec2 dy) {
	float k = 1.0 / SURFACE_M[kind];
	vec4 t = textureGrad(surface_tex, vec3(at * k, float(kind)), dx * k, dy * k);
	return vec4((t.rg * 2.0 - 1.0) * SURFACE_BUMP[kind], t.b - 0.5, 1.0 + (t.a * 2.0 - 1.0) * SURFACE_SHADE[kind]);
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
