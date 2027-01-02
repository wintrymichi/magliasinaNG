// How tyre smoke, dust and spray move (world/tyre_smoke.gd). The emitter stays where it is and the wheel's place is a number,
// so a move of the origin moves the node and what flies goes with it.
shader_type particles;
render_mode disable_velocity;

uniform vec3 from;                     // the contact patch in the last picture, in the emitter's axes
uniform vec3 to;                       // and now
uniform vec3 push;                     // m/s
uniform vec4 colour : source_color = vec4(0.8, 0.8, 0.8, 0.4);
uniform vec4 kind = vec4(1.0, 0.0, 1.0, 1.0);   // size at the end (m), rise (m/s2), drag, life as a part of LIFETIME
uniform float spread = 0.6;
uniform float ring = 0.0;              // m/s outwards along the ground: the pressure wave of a shell
uniform vec3 wind = vec3(0.6, 0.0, 0.25);

float rnd(uint n) {
	n = (n << 13U) ^ n;
	n = n * (n * n * 15731U + 789221U) + 1376312589U;
	return float(n & 0x7fffffffU) / 2147483647.0;
}

void start() {
	uint s = NUMBER * 7U + RANDOM_SEED;
	vec3 q = vec3(rnd(s), rnd(s + 1U), rnd(s + 2U)) * 2.0 - 1.0;
	CUSTOM = vec4(rnd(s + 3U), rnd(s + 4U) * 6.28, 0.0, rnd(s + 5U) - 0.5);
	TRANSFORM = mat4(1.0);
	TRANSFORM[3].xyz = mix(from, to, rnd(s + 6U)) + q * vec3(0.10, 0.03, 0.10) + vec3(0.0, 0.08, 0.0);
	USERDATA1 = vec4(push * (0.6 + 0.6 * rnd(s + 7U)) + q * spread + vec3(0.0, spread * 0.4, 0.0), 0.0);
	if (ring > 0.0) {
		float a = 6.2832 * rnd(s + 8U);
		USERDATA1.xyz = vec3(cos(a), 0.06 * rnd(s + 1U), sin(a)) * ring * (0.8 + 0.5 * rnd(s + 2U));
	}
	USERDATA2 = kind;
	USERDATA3 = colour;
	COLOR = vec4(colour.rgb, 0.0);
}

void process() {
	CUSTOM.z += DELTA / (LIFETIME * USERDATA2.w);
	float t = CUSTOM.z;
	if (t >= 1.0) ACTIVE = false;
	vec3 v = USERDATA1.xyz;
	v = mix(wind, v, exp(-USERDATA2.z * DELTA));
	v.y += USERDATA2.y * DELTA;
	USERDATA1.xyz = v;
	TRANSFORM[3].xyz += v * DELTA;
	CUSTOM.y += CUSTOM.w * DELTA * 0.9;
	float s = USERDATA2.x * (0.7 + 0.6 * CUSTOM.x) * mix(0.18, 1.0, sqrt(clamp(t, 0.0, 1.0)));
	TRANSFORM[0].xyz = vec3(s, 0.0, 0.0);
	TRANSFORM[1].xyz = vec3(0.0, s, 0.0);
	TRANSFORM[2].xyz = vec3(0.0, 0.0, s);
	COLOR.a = USERDATA3.a * smoothstep(0.0, 0.05, t) * pow(max(1.0 - t, 0.0), 1.4);
}
