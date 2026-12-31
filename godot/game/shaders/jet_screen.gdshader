// The three screens of the jet's cockpit: engine, horizon, heading (air/jet_body.gd).
shader_type spatial;
render_mode unshaded;

uniform int kind = 0;
uniform float nose = 0.0;
uniform float bank = 0.0;
uniform float heading = 0.0;
uniform vec4 numbers = vec4(0.0);        // km/h, m, engine, afterburner

float line(float d, float w) {
	float f = fwidth(d);
	return 1.0 - smoothstep(w, w + f * 1.5, abs(d));
}

float digit(vec2 p, int d) {
	// seven strokes in a field of 1 x 2
	if (p.x < 0.0 || p.y < 0.0 || p.x > 1.0 || p.y > 2.0) return 0.0;
	const int SEG[10] = int[](119, 36, 93, 109, 46, 107, 123, 37, 127, 111);
	int s = SEG[d];
	float w = 0.13;
	float v = 0.0;
	if ((s & 1) != 0) v = max(v, step(abs(p.y - 1.85), w) * step(abs(p.x - 0.5), 0.36));
	if ((s & 2) != 0) v = max(v, step(abs(p.x - 0.16), w) * step(abs(p.y - 1.42), 0.42));
	if ((s & 4) != 0) v = max(v, step(abs(p.x - 0.84), w) * step(abs(p.y - 1.42), 0.42));
	if ((s & 8) != 0) v = max(v, step(abs(p.y - 1.0), w) * step(abs(p.x - 0.5), 0.36));
	if ((s & 16) != 0) v = max(v, step(abs(p.x - 0.16), w) * step(abs(p.y - 0.58), 0.42));
	if ((s & 32) != 0) v = max(v, step(abs(p.x - 0.84), w) * step(abs(p.y - 0.58), 0.42));
	if ((s & 64) != 0) v = max(v, step(abs(p.y - 0.15), w) * step(abs(p.x - 0.5), 0.36));
	return v;
}

float number(vec2 p, vec2 at, float h, float value) {
	p = (p - at) / (h * 0.5);
	float v = 0.0;
	int n = int(max(value, 0.0) + 0.5);
	for (int i = 0; i < 4; i++) {
		v = max(v, digit(p - vec2(float(3 - i) * 1.3, 0.0), n % 10));
		n /= 10;
		if (n == 0) break;
	}
	return v;
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	p.y = -p.y;
	vec3 green = vec3(0.10, 0.85, 0.35), cyan = vec3(0.10, 0.65, 0.95), amber = vec3(1.0, 0.55, 0.08);
	vec3 c = vec3(0.004, 0.007, 0.010);
	if (kind == 1) {
		vec2 q = mat2(vec2(cos(bank), sin(bank)), vec2(-sin(bank), cos(bank))) * p;
		float y = q.y + nose * 1.5;
		c = y > 0.0 ? vec3(0.02, 0.13, 0.34) : vec3(0.16, 0.08, 0.025);
		c = mix(c, vec3(0.8), line(y, 0.008));
		float r = y / (10.0 * PI / 180.0 * 1.5);
		float near = abs(r - round(r)) * (10.0 * PI / 180.0 * 1.5);
		if (abs(round(r)) > 0.5 && abs(q.x) < 0.26) c = mix(c, vec3(0.7), line(near, 0.005));
		c = mix(c, amber, max(step(abs(p.y), 0.018) * step(0.16, abs(p.x)) * step(abs(p.x), 0.42), step(length(p), 0.03)));
	} else if (kind == 0) {
		c = mix(c, green, number(p, vec2(-0.55, 0.45), 0.34, numbers.x));
		c = mix(c, cyan, number(p, vec2(-0.55, -0.05), 0.34, numbers.y));
		float bar = step(-0.8, p.x) * step(p.x, -0.8 + 1.6 * numbers.z) * step(abs(p.y + 0.55), 0.09);
		c = mix(c, mix(green, amber, numbers.w), bar);
		c = mix(c, vec3(0.3), line(max(abs(p.x) - 0.82, abs(p.y + 0.55) - 0.12), 0.008));
	} else {
		float a = atan(p.x, p.y) + heading;
		float r = length(p);
		c += green * line(r - 0.78, 0.008) + green * 0.35 * line(r - 0.42, 0.005);
		float t = a / (PI / 18.0);
		float m = abs(t - round(t)) * (PI / 18.0) * r;
		c += green * line(m, 0.006) * step(0.70, r) * step(r, 0.78);
		// north
		float north = abs(atan(sin(a), cos(a))) * r;
		c += amber * step(north, (0.70 - r) * 0.5) * step(0.52, r) * step(r, 0.70);
		c += vec3(0.8) * step(abs(p.x), 0.012) * step(abs(p.y), 0.16) + vec3(0.8) * step(abs(p.y + 0.02), 0.012) * step(abs(p.x), 0.11);
		float sweep = fract((a - heading) / TAU - TIME * 0.35);
		c += green * 0.22 * pow(sweep, 6.0) * step(r, 0.78);
	}
	ALBEDO = c * 1.3;
}
