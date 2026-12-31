shader_type spatial;
// The rubber of a wheel: cross grooves in the tread, lugs on the shoulder, fine rings and raised marks on the wall.
// Drawn into the smooth mesh: the axis of the wheel is x.
uniform float radius = 0.32;
uniform float rim = 0.228;
uniform bool blocks = false;                  // the mesh has its tread blocks itself
varying vec3 at;

float line(float u, float wide) {             // 1 in the middle of a line at every whole number
	return smoothstep(wide, wide * 0.4, abs(fract(u + 0.5) - 0.5));
}

// Height in mm, and how dark it is down there.
vec2 rubber(vec3 p) {
	float r = length(p.yz);
	float turn = atan(p.z, p.y) / TAU;
	float x = abs(p.x);
	float tread = blocks ? 0.0 : smoothstep(radius - 0.012, radius - 0.007, r);
	float cross_ = max(line(turn * 68.0 + x * 13.0 * sign(p.x), 0.09) * smoothstep(0.030, 0.034, x),
			line(turn * 34.0 - p.x * 16.0, 0.05) * smoothstep(0.036, 0.032, x));
	float wall = (1.0 - tread) * smoothstep(rim, rim + 0.012, r);
	float t = clamp((r - rim) / (radius - rim), 0.0, 1.0);
	float lugs = line(turn * 68.0, 0.12) * smoothstep(0.76, 0.84, t) * (blocks ? 0.0 : 1.0);
	float rings = (0.5 + 0.5 * sin(r * TAU / 0.0022)) * smoothstep(0.50, 0.54, t) * smoothstep(0.76, 0.72, t);
	// two fields of fine ribs on opposite sides
	float field = smoothstep(0.10, 0.09, abs(fract(turn * 2.0) - 0.5)) * smoothstep(0.18, 0.21, t) * smoothstep(0.44, 0.41, t);
	float ribs = (0.5 + 0.5 * sin(turn * TAU * 240.0)) * field;
	float edge = smoothstep(0.016, 0.0, abs(t - 0.47)) + smoothstep(0.016, 0.0, abs(t - 0.12));
	return vec2(-5.0 * cross_ * tread + wall * (-2.0 * lugs + 0.35 * rings + 0.4 * ribs + 0.7 * edge), max(cross_ * tread, lugs * wall));
}

void vertex() {
	at = VERTEX;
}

void fragment() {
	float px = -VERTEX.z * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	float near = clamp(1.5 - px / 0.0030, 0.0, 1.0);          // finer than a pixel: only noise
	vec2 h = rubber(at);
	ALBEDO = vec3(0.028) * (1.0 - 0.72 * h.y * max(near, 0.35));
	ROUGHNESS = mix(0.86, 0.74, smoothstep(radius - 0.02, radius - 0.03, length(at.yz)));
	SPECULAR = 0.4;
	AO = 1.0 - 0.6 * h.y;
	if (near > 0.0) {
		vec3 dx = dFdx(VERTEX), dy = dFdy(VERTEX);
		vec3 n = normalize(NORMAL);
		vec3 r1 = cross(dy, n), r2 = cross(n, dx);
		float det = dot(dx, r1);
		float hx = dFdx(h.x) * 0.001, hy = dFdy(h.x) * 0.001;
		vec3 g = sign(det) * (hx * r1 + hy * r2);
		NORMAL = normalize(abs(det) * n - g * near);
	}
}
