shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;
// The cars of the traffic, many in one draw. The simulation runs ten times a second; a car stands at its newest place and carries
// the way it came from the one before, so the card alone moves it between two steps (`traffic_t`, 0 to 1).
//
// INSTANCE_CUSTOM: the move of the last step in the scene (xyz) and how far it turned (w).  COLOR: number of the paint, lamps (1 brake,
// 2 left, 4 right), how far the wheels had turned at the end of the step (rad), and in the step.
// UV.x: the part (godot/cars/traffic/make_traffic.py), UV2: height and z of a wheel's hub.

global uniform float traffic_t;
global uniform float lamps;
uniform vec4 paints[16] : source_color;

varying flat vec4 inst;
varying flat int part;
varying vec2 rub;

void vertex() {
	float back = 1.0 - clamp(traffic_t, 0.0, 1.0);
	inst = COLOR;
	part = int(UV.x + 0.5);
	rub = UV2;
	if (UV2.x > 0.0) {
		float a = COLOR.z - COLOR.w * back;
		vec2 q = VERTEX.yz - UV2;
		float c = cos(a);
		float s = sin(a);
		// rolls towards -z
		VERTEX.yz = UV2 + vec2(q.x * c + q.y * s, -q.x * s + q.y * c);
		NORMAL.yz = vec2(NORMAL.y * c + NORMAL.z * s, -NORMAL.y * s + NORMAL.z * c);
	}
	float t = -INSTANCE_CUSTOM.w * back;
	float c = cos(t);
	float s = sin(t);
	VERTEX.xz = vec2(VERTEX.x * c + VERTEX.z * s, -VERTEX.x * s + VERTEX.z * c);
	NORMAL.xz = vec2(NORMAL.x * c + NORMAL.z * s, -NORMAL.x * s + NORMAL.z * c);
	VERTEX -= (INSTANCE_CUSTOM.xyz * back) * mat3(MODEL_MATRIX);
}

void fragment() {
	int bits = int(inst.y + 0.5);
	bool on = lamps > 0.0;
	METALLIC = 0.0;
	SPECULAR = 0.5;
	float blink = step(0.5, fract(TIME * 1.5));
	if (part == 0) {
		ALBEDO = paints[int(inst.x + 0.5)].rgb;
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
		EMISSION = vec3(1.0, 0.95, 0.86) * (on ? 7.0 : 0.35);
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
		ALBEDO = vec3(0.58);
		ROUGHNESS = 0.4;
	} else if (part == 12) {
		ALBEDO = vec3(0.70, 0.71, 0.71);
		ROUGHNESS = 0.45;
	} else if (part >= 14) {
		// a traffic light: red, yellow, green
		vec3 c = part == 14 ? vec3(1.0, 0.03, 0.02) : (part == 15 ? vec3(1.0, 0.45, 0.02) : vec3(0.03, 1.0, 0.35));
		ALBEDO = c * 0.05;
		ROUGHNESS = 0.3;
		EMISSION = c * (bits == part - 14 ? 5.0 : 0.0);
	} else {
		ALBEDO = vec3(0.006);
		ROUGHNESS = 0.95;
		SPECULAR = 0.1;
	}
}
