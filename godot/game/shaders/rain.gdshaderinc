// Rain, for everything that gets wet (world/weather.gd). The roofs lie in a small picture round the camera: the height of the highest
// solid thing over each square of 2 m. It wraps, 64 squares a side, three times in a tile: a move of the origin does not change it.
global uniform vec4 rain_fall;         // how hard it rains 0 to 1, clock (s, wraps at 64), how wet the car is, seconds between two sweeps of the wipers
global uniform vec4 rain_at;           // the middle of the picture (x, z), half its width in m (0: there is none), the camera's height
global uniform sampler2D rain_roof : filter_nearest, repeat_disable;

// Height of what keeps the rain off at `p` (x, z), very low where nothing is known.
float roof_at(vec2 p) {
	return texelFetch(rain_roof, ivec2(floor(p * 0.5)) & ivec2(63), 0).r;
}

// 1 under the open sky, 0 in a tunnel, under a bridge or a roof. `p` in the scene.
float open_sky(vec3 p) {
	vec2 off = abs(p.xz - rain_at.xy);
	float far = max(off.x, off.y);
	if (far >= rain_at.z) return 1.0;
	vec2 q = p.xz * 0.5 - 0.5, i = floor(q), f = q - i;
	vec4 h = vec4(roof_at((i + 0.5) * 2.0), roof_at((i + vec2(1.5, 0.5)) * 2.0), roof_at((i + vec2(0.5, 1.5)) * 2.0), roof_at((i + 1.5) * 2.0)) - p.y;
	h = 1.0 - smoothstep(2.0, 3.0, h);
	return mix(mix(mix(h.x, h.y, f.x), mix(h.z, h.w, f.x), f.y), 1.0, smoothstep(rain_at.z - 8.0, rain_at.z, far));
}

float rain_hash(vec2 p) {
	vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
}

// Where drops hit a level surface: xy the slope of the rings, z the white of the splash. `k`: how many, 0 to 1; `px`: m in a pixel.
vec3 rain_rings(vec2 p, float k, float px) {
	vec3 sum = vec3(0.0);
	float seen = 1.0 - smoothstep(0.006, 0.030, px);
	if (seen <= 0.0 || k <= 0.0) return sum;
	for (float l = 0.0; l < 2.0; l++) {
		// whole squares in 384 m
		vec2 g = (l == 0.0 ? p : vec2(p.y, -p.x) + 0.37) * 4.0;
		vec2 cell = floor(g);
		vec2 wrap = mod(cell, 1536.0) + l * 2000.0;
		float beat = rain_fall.y * 1.5 + rain_hash(wrap) * 8.0;        // 96 beats in the 64 s of the clock
		float turn = mod(floor(beat), 96.0), t = fract(beat);
		if (rain_hash(wrap + turn * 7.31) > k) continue;
		vec2 at = 0.3 + 0.4 * vec2(rain_hash(wrap + turn * 3.7 + 11.0), rain_hash(wrap + turn * 5.1 + 23.0));
		vec2 d = g - cell - at;
		float r = length(d);
		float wave = (r - t * 0.30) * 42.0;
		float ring = sin(wave) * exp(-wave * wave * 0.10) * (1.0 - t) * smoothstep(0.30, 0.22, r);
		vec2 s = d / max(r, 1e-3) * ring;
		sum.xy += l == 0.0 ? s : vec2(-s.y, s.x);
		sum.z += smoothstep(0.055, 0.015, r) * smoothstep(0.16, 0.0, t);
	}
	return sum * seen;
}
