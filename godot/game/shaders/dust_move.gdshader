// How the dust of world/rubble.gd moves.
shader_type particles;

uniform vec3 push;                     // m/s
uniform float spread = 2.0;
uniform vec3 room = vec3(1.0, 0.8, 0.3);
uniform float size = 1.0;
uniform float grow = 2.0;
uniform float fall = 0.4;              // m/s2
uniform float drag = 1.6;
uniform vec4 colour : source_color = vec4(0.7, 0.66, 0.6, 0.5);

float rnd(uint n) {
	n = (n << 13U) ^ n;
	n = n * (n * n * 15731U + 789221U) + 1376312589U;
	return float(n & 0x7fffffffU) / 2147483647.0;
}

void start() {
	uint s = NUMBER * 7U + RANDOM_SEED;
	vec3 r = vec3(rnd(s), rnd(s + 1U), rnd(s + 2U)) * 2.0 - 1.0;
	vec3 q = vec3(rnd(s + 3U), rnd(s + 4U), rnd(s + 5U)) * 2.0 - 1.0;
	CUSTOM = vec4(rnd(s + 6U), rnd(s) * 6.28, 0.0, (rnd(s + 1U) - 0.5));
	TRANSFORM = EMISSION_TRANSFORM * mat4(vec4(1, 0, 0, 0), vec4(0, 1, 0, 0), vec4(0, 0, 1, 0), vec4(r * room, 1.0));
	VELOCITY = push * (0.3 + 0.9 * rnd(s + 2U)) + q * spread;
	COLOR = vec4(colour.rgb * (0.8 + 0.35 * rnd(s + 5U)), 0.0);
}

void process() {
	CUSTOM.z += DELTA / LIFETIME;
	float t = CUSTOM.z;
	VELOCITY *= exp(-drag * DELTA);
	VELOCITY.y -= fall * DELTA;
	CUSTOM.y += CUSTOM.w * DELTA * (grow > 0.0 ? 0.8 : 12.0);
	float s = size * (0.6 + 0.8 * CUSTOM.x) * (1.0 + grow * sqrt(t));
	TRANSFORM[0].xyz = vec3(s, 0, 0);
	TRANSFORM[1].xyz = vec3(0, s, 0);
	TRANSFORM[2].xyz = vec3(0, 0, s);
	COLOR.a = colour.a * smoothstep(0.0, 0.04, t) * (1.0 - smoothstep(0.35, 1.0, t));
}
