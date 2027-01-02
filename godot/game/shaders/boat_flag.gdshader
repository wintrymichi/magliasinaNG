// The Swiss flag at the stern (boat/boat_body.gd): red, white cross after the law's measures, blown by the boat's speed.
shader_type spatial;
render_mode cull_disabled, diffuse_lambert_wrap;

global uniform float wave_clock;
uniform float blow = 0.3;              // 0 hangs, 1 stands out

varying float bend;

void vertex() {
	float u = UV.x;
	float a = u * 7.0 - wave_clock * TAU * (1.0 + floor(blow * 2.0)) * 1.5;
	VERTEX.x += sin(a) * 0.055 * u * (0.5 + blow);
	VERTEX.y -= (1.0 - blow) * u * u * 0.22 + sin(a * 0.7 + UV.y) * 0.012 * u;
	VERTEX.z -= (1.0 - blow) * u * 0.12;
	bend = cos(a) * u * (0.5 + blow) * 0.9;
	NORMAL = normalize(vec3(1.0, 0.0, -bend * 0.6));
}

void fragment() {
	vec2 p = abs(UV - 0.5) * 32.0;
	float cross = (p.x < 3.0 && p.y < 10.0) || (p.y < 3.0 && p.x < 10.0) ? 1.0 : 0.0;
	ALBEDO = mix(vec3(0.62, 0.008, 0.012), vec3(0.78), cross);
	ROUGHNESS = 0.85;
	SPECULAR = 0.2;
	BACKLIGHT = ALBEDO * 0.35;
}
