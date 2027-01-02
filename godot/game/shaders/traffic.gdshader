shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;
#include "res://shaders/traffic_move.gdshaderinc"
#include "res://shaders/light_field.gdshaderinc"

global uniform float lamps;
global uniform sampler2D surface_noise : filter_linear_mipmap, repeat_enable;     // see daylight.gd
uniform float burnt = 0.0;
uniform vec4 paints[16] : source_color;
uniform sampler2D glyphs : source_color, filter_linear_mipmap_anisotropic, repeat_disable;     // 0-9, A-Z, the two arms, a dot, nothing

uniform sampler2DArray liveries : source_color, filter_linear_mipmap_anisotropic, repeat_disable;

// Width, height and length that the pictures of a livery span; SIZES in godot/cars/traffic/make_liveries.py, in the same order.
const vec3 SPAN[5] = {vec3(1.90, 1.60, 4.80), vec3(1.94, 1.78, 4.58), vec3(2.60, 3.30, 12.0), vec3(2.60, 3.50, 12.3), vec3(2.60, 3.50, 12.3)};

// One view of a livery: where it lies in the picture, its middle, and what a metre to the right and down is there.
vec3 seen(float k, vec4 view, vec2 mid, vec3 across, vec3 down, vec3 dx, vec3 dy) {
	vec2 uv = clamp(mid + vec2(dot(spot, across), dot(spot, down)), vec2(0.004), vec2(0.996));
	return textureGrad(liveries, vec3(view.xy + uv * view.zw, k), vec2(dot(dx, across), dot(dx, down)) * view.zw, vec2(dot(dy, across), dot(dy, down)) * view.zw).rgb;
}

// Police and buses: the picture of the side that the face looks to (VIEWS in make_liveries.py). All three are read and one is taken: chosen
// before reading, the four pixels of a group can ask for different pictures, and a dotted line ran along every corner.
vec3 livery(int k) {
	vec3 span = SPAN[clamp(k, 0, 4)];
	vec3 n = abs(faces);
	vec3 dx = dFdx(spot);
	vec3 dy = dFdy(spot);
	vec3 down = vec3(0.0, -1.0 / span.y, 0.0);
	float right = faces.x > 0.0 ? 1.0 : 0.0;
	float back = faces.z > 0.0 ? 1.0 : 0.0;
	vec3 top = seen(float(k), vec4(0.0, 0.54, 1.0, 0.16), vec2(0.5), vec3(0.0, 0.0, 1.0 / span.z), vec3(-1.0 / span.x, 0.0, 0.0), dx, dy);
	vec3 side = seen(float(k), vec4(0.0, 0.27 - 0.27 * right, 1.0, 0.27), vec2(0.5, 1.0), vec3(0.0, 0.0, (1.0 - 2.0 * right) / span.z), down, dx, dy);
	vec3 end = seen(float(k), vec4(0.5 * back, 0.70, 0.5, 0.30), vec2(0.5, 1.0), vec3((2.0 * back - 1.0) / span.x, 0.0, 0.0), down, dx, dy);
	return faces.y > max(n.x, n.z) ? top : (n.x > n.z ? side : end);
}

// From some way off a bus has no inside: rows of seats, dark below and between them, somebody here and there, light under the roof.
float behind_panes() {
	float sill = inst.x < 18.5 ? 1.16 : 1.62;
	float row = spot.z / 0.88;
	float gap = abs(fract(row) - 0.5);
	float soft = fwidth(row);
	float seat = sill + 0.38 - 0.5 * smoothstep(0.33 - soft, 0.33 + soft, gap);
	float who = fract(sin(floor(row) * 12.9898 + floor(inst.y / 8.0) * 0.37) * 43758.5453);
	float head = who < 0.35 ? 1.0 - smoothstep(0.10, 0.13 + soft, length(vec2((fract(row) - 0.5) * 0.88, spot.y - sill - 0.50))) : 0.0;
	float high = smoothstep(seat - 0.03, seat + 0.05, spot.y);
	return mix(0.10, 0.45 + 0.75 * smoothstep(sill + 0.5, sill + 1.25, spot.y), high) * (1.0 - 0.85 * head);
}

// Which sign stands at place k. Swiss: arms TI.123456 arms, in front without the arms. Italian: AB 123 CD.
int sign_at(int k, int number, bool italian, bool rear) {
	if (italian) {
		int n = number - 1000000;
		int letter = k == 0 ? 6 : (k == 1 ? n % 20 : (k == 7 ? (n / 20) % 20 : (n / 400) % 20));
		if (k == 2 || k == 6) {
			return 39;
		}
		return k > 2 && k < 6 ? (n / (k == 3 ? 1 : (k == 4 ? 17 : 230))) % 10 : 10 + letter;
	}
	k -= rear ? 1 : 0;
	if (k < 0 || k == 9) {
		return k < 0 ? 36 : 37;
	}
	if (k < 3) {
		return k == 0 ? 29 : (k == 1 ? 18 : 38);
	}
	int n = 100000 + number % 270000;
	for (int i = k; i < 8; i++) {
		n /= 10;
	}
	return n % 10;
}

vec3 plate(vec2 uv, int number, bool rear) {
	bool italian = number >= 1000000;
	vec2 dx = dFdx(uv);
	vec2 dy = dFdy(uv);
	float edge = italian ? 0.095 : 0.03;
	float cells = italian || !rear ? 9.0 : 11.0;
	if (italian && abs(uv.x - 0.5) > 0.42) {
		return vec3(0.01, 0.06, 0.38);
	}
	vec2 size = vec2((1.0 - 2.0 * edge) / cells, 0.78);
	vec2 q = (uv - vec2(edge, 0.11)) / size;
	if (q.x < 0.0 || q.x >= cells || q.y < 0.0 || q.y >= 1.0) {
		return vec3(0.78);
	}
	int g = sign_at(int(q.x), number, italian, rear);
	vec2 cell = vec2(1.0 / 8.0, 1.0 / 5.0);
	return textureGrad(glyphs, (vec2(float(g % 8), float(g / 8)) + vec2(fract(q.x), q.y)) * cell, dx / size * cell, dy / size * cell).rgb * 0.8;
}

void fragment() {
	int number = int(inst.y) >> 3;                      // whole numbers up to 16 million: adding 0.5 would round to the next
	int bits = int(inst.y) & 7;
	bool on = lamps > 0.0;
	METALLIC = 0.0;
	SPECULAR = 0.5;
	float blink = step(0.5, fract(TIME * 1.5));
	if (part == 0) {
		int paint = int(inst.x + 0.5);
		if (paint < 16) {
			ALBEDO = paints[paint].rgb;
		} else {
			ALBEDO = livery(paint - 16);
		}
		ROUGHNESS = 0.34;
		CLEARCOAT = 0.9;
		CLEARCOAT_ROUGHNESS = 0.06;
	} else if (part == 1) {
		ALBEDO = vec3(0.012, 0.015, 0.017);
		ROUGHNESS = 0.05;
		SPECULAR = 0.7;
	} else if (part == 2) {
		ALBEDO = vec3(0.018);
		ROUGHNESS = 0.62;
	} else if (part == 3) {
		ALBEDO = vec3(0.55, 0.58, 0.60);
		ROUGHNESS = 0.12;
		METALLIC = 0.5;
		EMISSION = vec3(1.0, 0.95, 0.86) * (on ? 7.0 : 1.6);          // lit by day too, as the law wants
	} else if (part == 4) {
		ALBEDO = vec3(0.30, 0.008, 0.010);
		ROUGHNESS = 0.15;
		EMISSION = vec3(1.0, 0.02, 0.015) * ((bits & 1) > 0 ? (on ? 2.6 : 1.5) : (on ? 0.6 : 0.0));
	} else if (part == 5 || part == 6) {
		ALBEDO = vec3(0.45, 0.16, 0.02);
		ROUGHNESS = 0.2;
		EMISSION = vec3(1.0, 0.33, 0.02) * ((bits & (part == 5 ? 2 : 4)) > 0 ? 6.0 * blink : 0.0);
	} else if (part == 7) {
		ALBEDO = vec3(0.022);
		ROUGHNESS = 0.88;
	} else if (part == 8) {
		ALBEDO = vec3(0.50, 0.51, 0.53);
		METALLIC = 0.75;
		ROUGHNESS = 0.32;
	} else if (part == 9) {
		ALBEDO = vec3(0.60, 0.61, 0.63);
		METALLIC = 0.9;
		ROUGHNESS = 0.22;
	} else if (part == 11) {
		ALBEDO = rub.x < -0.5 ? plate(vec2(-1.0 - rub.x, fract(rub.y * 0.5) * 2.0), number, rub.y > 1.5) : vec3(0.58);
		ROUGHNESS = 0.4;
	} else if (part == 12) {
		ALBEDO = vec3(0.70, 0.71, 0.71);
		ROUGHNESS = 0.45;
	} else if (part == 18) {
		ALBEDO = vec3(0.045, 0.045, 0.048);
		ROUGHNESS = 0.8;
	} else if (part == 19) {
		ALBEDO = vec3(0.080, 0.082, 0.090);
		ROUGHNESS = 0.95;
	} else if (part == 20) {
		ALBEDO = vec3(0.45, 0.26, 0.18);
		ROUGHNESS = 0.6;
	} else if (part == 21) {
		ALBEDO = vec3(0.33, 0.34, 0.35);                  // zinc of poles
		METALLIC = 0.35;
		ROUGHNESS = 0.55;
	} else if (part == 22) {
		ALBEDO = vec3(0.86, 0.52, 0.01);                  // the sign of the priority road
		ROUGHNESS = 0.45;
	} else if (part == 23) {
		ALBEDO = vec3(0.010, 0.085, 0.52);                // the blue lamps of the police, not lit
		ROUGHNESS = 0.08;
		SPECULAR = 0.7;
	} else if (part == 24) {
		// where a bus goes: a number of its own and STAZIONE in dots of light
		ALBEDO = vec3(0.010);
		ROUGHNESS = 0.12;
		const int WORD[12] = {0, 0, 0, 39, 28, 29, 10, 35, 18, 24, 23, 14};
		vec2 q = vec2((0.92 - spot.x) * 6.5, (inst.x < 18.5 ? 2.77 : 2.95) - spot.y) * vec2(1.0, 1.0 / 0.17);
		if (faces.z < 0.0 && q.x > 0.0 && q.x < 12.0 && q.y > 0.0 && q.y < 1.0) {
			int k = int(q.x);
			int g = k == 0 ? 2 + number % 3 : (k == 1 ? (number / 7) % 10 : (k == 2 ? (number / 70) % 10 : WORD[k]));
			vec2 cell = vec2(1.0 / 8.0, 1.0 / 5.0);
			vec2 per = vec2(6.5, 1.0 / 0.17) * cell;
			vec2 dx = vec2(dFdx(spot.x), dFdx(spot.y)) * per;
			vec2 dy = vec2(dFdy(spot.x), dFdy(spot.y)) * per;
			float ink = 1.0 - textureGrad(glyphs, (vec2(float(g % 8), float(g / 8)) + vec2(fract(q.x), q.y)) * cell, dx, dy).r;
			EMISSION = vec3(1.0, 0.36, 0.03) * ink * (on ? 1.2 : 2.5);
		}
	} else if (part >= 14 && part <= 16) {
		// a traffic light: red, yellow, green
		vec3 c = part == 14 ? vec3(1.0, 0.03, 0.02) : (part == 15 ? vec3(1.0, 0.45, 0.02) : vec3(0.03, 1.0, 0.35));
		ALBEDO = c * 0.05;
		ROUGHNESS = 0.3;
		EMISSION = c * (bits == part - 14 || bits == 3 && part < 16 ? (on ? 1.3 : 5.0) : 0.0);       // brighter at night they turn white
	} else {
		ALBEDO = vec3(0.006);
		ROUGHNESS = 0.95;
		SPECULAR = 0.1;
	}
	if (on && burnt <= 0.0 && inst.x > 17.5 && (part == 1 || part >= 18 && part <= 20)) {
		// light inside the buses; from far away their panes are not see-through
		EMISSION = part == 1 ? vec3(0.042, 0.036, 0.028) * smoothstep(0.5, 0.9, abs(faces.x)) * behind_panes() : (part == 20 ? ALBEDO * 0.25 : vec3(0.085, 0.074, 0.058) * (0.6 + 0.4 * faces.y) * smoothstep(0.95, 1.25, spot.y));
	}
	if (burnt > 0.0) {
		// soot, bare metal that has gone brown, and a little glow in the folds
		vec2 w = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xz - NODE_POSITION_WORLD.xz + VERTEX.yy * 0.7;
		float n = texture(surface_noise, w * 0.23).a * 0.6 + texture(surface_noise, w * 0.9 + 0.4).a * 0.4;
		ALBEDO = mix(vec3(0.012, 0.011, 0.010), vec3(0.085, 0.045, 0.028), smoothstep(0.52, 0.72, n)) * (part == 2 || part == 7 ? 0.5 : 1.0);
		ROUGHNESS = 0.95;
		METALLIC = 0.0;
		SPECULAR = 0.2;
		CLEARCOAT = 0.0;
		EMISSION = vec3(0.0);
	}
	LIGHT_OF_THE_PLACE((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz)
}
