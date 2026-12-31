// The cars of the traffic, many in one draw. The simulation runs ten times a second; a car stands at its newest place and carries
// the way it came from the one before, so the card alone moves it between two steps (`traffic_t`, 0 to 1).
//
// INSTANCE_CUSTOM: the move of the last step in the scene (xyz) and how far it turned (w).  COLOR: number of the paint, lamps (1 brake,
// 2 left, 4 right) and 8 times the number of its plate, how far the wheels had turned at the end of the step (rad), and in the step.
// UV.x: the part (godot/cars/traffic/make_traffic.py), UV2: height and z of a wheel's hub, or the place on a plate.

global uniform float traffic_t;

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
