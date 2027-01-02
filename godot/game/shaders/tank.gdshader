// The tank's painted steel: three colours in large soft-edged patches, dust from below, bare metal on the edges. tank_wear.png holds the
// shade of corners (r) and the worn edges (g), baked by godot/tank/export.py.
shader_type spatial;

uniform vec3 tone_a : source_color = vec3(0.30, 0.33, 0.20);
uniform vec3 tone_b : source_color = vec3(0.20, 0.155, 0.105);
uniform vec3 tone_c : source_color = vec3(0.065, 0.068, 0.062);
uniform vec3 dust : source_color = vec3(0.50, 0.44, 0.34);
uniform float camo = 1.0;
uniform float dirt = 1.0;
uniform float metal = 0.0;
uniform float rough = 0.62;
uniform sampler2D wear : hint_default_white, filter_linear_mipmap_anisotropic;
uniform float has_wear = 1.0;
instance uniform vec3 seat = vec3(0.0);        // where the node is on the tank: pattern and dust go on over its parts

varying vec3 at;
varying vec3 side;

void vertex() {
	at = VERTEX + seat;
	side = NORMAL;
}

float hash(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

float noise(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x), mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
			mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x), mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void fragment() {
	vec3 w = mix(vec3(1.0, 0.0, 0.0), texture(wear, UV).rgb, has_wear);
	float fine = noise(at * 23.0);
	float mid = noise(at * 5.5);
	vec3 c = tone_a;
	if (camo > 0.0) {
		// one pattern seen from above and the sides, drawn out along the tank
		vec3 q = at * vec3(0.95, 1.15, 0.62);
		float n1 = noise(q + 7.3) + 0.30 * noise(q * 2.7 + 1.1);
		float n2 = noise(q * 1.1 + 31.7) + 0.28 * noise(q * 2.9 + 9.4);
		c = mix(c, tone_b, smoothstep(0.71, 0.735, n1) * camo);
		c = mix(c, tone_c, smoothstep(0.80, 0.825, n2) * camo);
	}
	c *= 0.90 + 0.20 * mid;                        // sun and hands
	// streaks of rain down the steep sides
	float steep = 1.0 - abs(side.y);
	c *= 1.0 - 0.16 * steep * smoothstep(0.52, 0.80, noise(at * vec3(17.0, 0.9, 17.0)));
	// dust: thick at the tracks, thin on the decks and in the corners
	float low = 1.0 - smoothstep(0.35, 1.45, at.y + 0.45 * (mid - 0.5));
	float lies = clamp(low * 0.80 + 0.20 * smoothstep(0.6, 1.0, side.y) * smoothstep(0.30, 0.75, mid) + 0.45 * (1.0 - w.r) * smoothstep(0.35, 0.7, mid), 0.0, 0.85);
	lies *= dirt * (0.65 + 0.55 * fine);
	float bare = smoothstep(0.30, 0.62, w.g * (0.35 + 1.05 * noise(at * 9.0 + 4.0)) * (0.75 + 0.5 * fine)) * (1.0 - 0.6 * lies);
	c = mix(c, vec3(0.23, 0.225, 0.215), bare * 0.75);
	c = mix(c, dust * (0.55 + 0.30 * fine), clamp(lies, 0.0, 1.0));
	ALBEDO = c * mix(0.55, 1.0, w.r);
	ROUGHNESS = clamp(rough + 0.10 * (fine - 0.5) + 0.25 * lies - 0.18 * bare, 0.2, 1.0);
	METALLIC = mix(metal, 0.7, bare * 0.7) * (1.0 - lies);
	SPECULAR = 0.4;
	AO = w.r;
	AO_LIGHT_AFFECT = 0.25;
}
