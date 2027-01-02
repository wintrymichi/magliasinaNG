shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;
// A person (godot/people makes them, people/person.gd moves them): one surface, the cloth's kind and how far the wind moves it stand at each point.
// COLOR: sRGB numbers, alpha how open it is to the sky. UV: place in the figure at rest (x, height), UV2: (forward, kind + 0.9 x wind).

instance uniform vec4 sway = vec4(0.0);          // metres the loosest cloth hangs off its place (model's axes), and how much it flutters
instance uniform vec4 gaze = vec4(0.0);          // where the eyes look: right, up; how red the head is from running; number for its own rhythm

varying vec3 at;
varying flat int kind;

vec3 linear(vec3 c) {
	return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c));
}

float hash(vec3 p) {
	p = fract(p * vec3(0.1031, 0.11369, 0.13787));
	p += dot(p, p.yzx + 19.19);
	return fract((p.x + p.y) * p.z);
}

float noise(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
			mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void vertex() {
	kind = int(UV2.y + 0.002);
	float wind = clamp((UV2.y - float(kind)) / 0.9, 0.0, 1.0);
	at = vec3(UV.x, UV.y, UV2.x);
	if (wind > 0.004 && kind != 8) {
		// it swings as a whole, the more the farther from where it is sewn on, and waves run down it
		float t = TIME * 7.0 + gaze.w * 6.0;
		float wave = sin(at.y * 21.0 + at.x * 9.0 + t) + 0.55 * sin(at.y * 37.0 - at.x * 17.0 + t * 1.63 + 1.0);
		vec3 out_ = normalize(vec3(at.x, 0.0, -at.z) + vec3(0.0, 0.0, 0.0001));
		float far = length(sway.xyz);
		vec3 push = sway.xyz * wind;
		// what lies on the side from which the wind comes is pressed on the body and cannot go through it
		push -= out_ * min(dot(push, out_), 0.0);
		VERTEX += push + out_ * (wave + 1.55) * wind * (0.35 + 0.65 * wind) * 0.012 * sway.w;
		VERTEX.y += far * far * wind * 0.55;
		NORMAL = normalize(NORMAL + vec3(0.0, 1.0, 0.0) * cos(at.y * 21.0 + at.x * 9.0 + t) * wind * 0.30 * sway.w);
	}
}

void fragment() {
	// within limits: with MSAA a pixel at the edge of a small triangle reads beyond its corners, far heads glowed like lamps
	vec3 c = linear(clamp(COLOR.rgb, 0.0, 1.0));
	float open = clamp(COLOR.a, 0.0, 1.0);
	float rough = 0.85;
	float spec = 0.35;
	float near = 1.0 - smoothstep(0.0009, 0.0030, max(fwidth(at.y), fwidth(at.x)));     // 1: the threads can be told apart
	float soft = noise(at * 34.0);
	float bump = 0.0;
	if (kind == 0) {                                 // skin. No SSS_STRENGTH: one face in sight and Godot draws the whole picture with other programs and one pass more
		rough = 0.52;
		spec = 0.42;
		c *= 0.94 + 0.10 * soft;
		c = mix(c, c * vec3(1.06, 0.70, 0.66), clamp(gaze.z, 0.0, 1.0) * smoothstep(1.50, 1.60, at.y));
		bump = noise(at * 900.0) * 0.10 * near;
	} else if (kind == 8) {                          // an eye; its UV say where on the ball, (0, 0) is ahead
		vec2 d = vec2(UV.x, UV.y) - vec2(gaze.x, gaze.y);
		float r = length(d);
		float fibre = 0.75 + 0.5 * noise(vec3(atan(d.y, d.x) * 5.0, r * 6.0, 1.0));
		vec3 white = vec3(0.80, 0.77, 0.74) * (1.0 - 0.35 * smoothstep(0.5, 1.0, length(UV)));
		vec3 iris = c * fibre * (1.0 + 1.2 * smoothstep(0.20, 0.46, r));
		iris *= 1.0 - 0.75 * smoothstep(0.44, 0.53, r);
		c = mix(vec3(0.006), iris, smoothstep(0.20, 0.235, r));
		c = mix(c, white, smoothstep(0.50, 0.55, r));
		if (UV2.x < 0.0) {
			c = white;
		}
		rough = 0.06;
		spec = 0.6;
		open = 1.0;
	} else if (kind == 2) {                          // denim: a slant weave, paler where it rubs
		float w = sin((at.x + at.y * 0.6 + at.z) * 2600.0) * 0.5 + 0.5;
		c *= mix(0.95, 0.80 + 0.45 * w, near);
		c *= 0.82 + 0.40 * noise(vec3(at.x * 30.0, at.y * 9.0, at.z * 30.0));
		rough = 0.92;
		bump = w * 0.3 * near;
	} else if (kind == 3) {                          // knitted: plaits side by side
		float a = atan(at.x, at.z) * 0.16 + at.x * 0.3;
		vec2 k = vec2(a * 150.0, at.y * 170.0);
		float v = abs(fract(k.x) - 0.5) * 2.0;
		float w = abs(fract(k.y + v * 0.8) - 0.5) * 2.0;
		c *= mix(0.94, 0.66 + 0.46 * w * (1.0 - v * v * 0.6), near);
		rough = 0.96;
		bump = w * 0.9 * near;
	} else if (kind == 4) {                          // checked shirt
		float u = at.x + at.z * 0.6;
		float a = smoothstep(0.30, 0.34, abs(fract(u * 17.0) - 0.5));
		float b = smoothstep(0.30, 0.34, abs(fract(at.y * 17.0) - 0.5));
		float fine = smoothstep(0.455, 0.47, abs(fract(u * 17.0 + 0.5) - 0.5)) + smoothstep(0.455, 0.47, abs(fract(at.y * 17.0 + 0.5) - 0.5));
		c = mix(c, c * vec3(0.16, 0.18, 0.24), (a + b) * 0.44);
		c = mix(c, vec3(0.80, 0.76, 0.66), min(fine, 1.0) * 0.55);
		c *= 0.93 + 0.14 * soft;
	} else if (kind == 5) {                          // leather
		rough = 0.38 + 0.2 * soft;
		spec = 0.5;
		bump = noise(at * 420.0) * 0.35 * near;
	} else if (kind == 6) {                          // hair
		float s = noise(vec3(at.x * 520.0, at.y * 26.0, at.z * 520.0));
		c *= 0.72 + 0.56 * s;
		rough = 0.46;
		spec = 0.45;
		bump = s * 0.5 * near;
	} else if (kind == 7) {
		rough = 0.36;
		spec = 0.5;
	} else if (kind == 9) {                          // wool, felt
		c *= 0.84 + 0.32 * mix(0.5, noise(at * 1100.0), near) * (0.7 + 0.6 * soft);
		rough = 1.0;
		spec = 0.12;
		bump = noise(at * 1300.0) * 0.5 * near;
	} else if (kind == 10) {                         // warning colours shine by themselves a little, in daylight
		c *= 1.18;
		rough = 0.7;
	} else if (kind == 11) {
		METALLIC = 0.85;
		rough = 0.32;
	} else if (kind == 12) {                         // silk, with a print of dots
		float d = length(fract(vec2(at.x + at.z * 0.4, at.y) * 26.0) - 0.5);
		c = mix(c, mix(c, vec3(0.85), 0.6), smoothstep(0.20, 0.15, d));
		rough = 0.34;
		spec = 0.6;
	} else if (kind == 13) {
		rough = 0.55;
	} else if (kind == 14) {                         // down jacket
		rough = 0.42;
		spec = 0.5;
		bump = noise(at * vec3(90.0, 200.0, 90.0)) * 0.9 * near;
	} else if (kind == 16) {
		rough = 0.04;
		spec = 0.7;
	} else {                                         // cotton
		float w = sin(at.x * 3000.0 + at.z * 1700.0) * sin(at.y * 3000.0);
		c *= 0.95 + 0.07 * soft + 0.06 * w * near;
		rough = 0.9;
		bump = w * 0.2 * near;
	}
	// how open the place is darkens it a little in the sun too: folds and the underside of a chin read from afar
	ALBEDO = clamp(c * mix(0.62, 1.0, open), 0.0, 0.92);
	AO = open;
	AO_LIGHT_AFFECT = 0.25;
	ROUGHNESS = rough;
	SPECULAR = spec;
	if (bump > 0.0) {
		vec3 dx = dFdx(VERTEX);
		vec3 dy = dFdy(VERTEX);
		vec3 rx = cross(dy, NORMAL);
		vec3 ry = cross(NORMAL, dx);
		float det = dot(dx, rx);
		vec3 g = sign(det) * (dFdx(bump) * rx + dFdy(bump) * ry) * 0.0006;
		vec3 n = abs(det) * NORMAL - g;
		if (dot(n, n) > 1e-24) {
			NORMAL = normalize(n);
		}
	}
	if (kind != 8 && kind != 11 && kind != 16) {
		RIM = kind == 9 || kind == 3 ? 0.45 : 0.20;      // the nap of cloth catches the light at the edge
		RIM_TINT = 0.7;
	}
}
