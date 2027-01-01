shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled, cull_disabled, fog_disabled;
// The lamps of a car at night seen from afar: four points of light, white in front and red behind, never smaller than a few pixels.
// COLOR: half the distance of the lamps, height of the front ones, half the car's length, height of the rear ones; INSTANCE_CUSTOM as in
// traffic.gdshader; UV2.x: which lamp (0, 1 front, 2, 3 rear).

global uniform float traffic_t;

varying flat vec4 light;

void vertex() {
	float back = 1.0 - clamp(traffic_t, 0.0, 1.0);
	int k = int(UV2.x + 0.5);
	bool front = k < 2;
	vec3 at = vec3(COLOR.x * (k % 2 == 0 ? -1.0 : 1.0), front ? COLOR.y : COLOR.w, COLOR.z * (front ? -1.0 : 1.0));
	vec3 way = vec3(0.0, 0.0, front ? -1.0 : 1.0);
	float t = -INSTANCE_CUSTOM.w * back;
	mat3 turn = mat3(vec3(cos(t), 0.0, -sin(t)), vec3(0.0, 1.0, 0.0), vec3(sin(t), 0.0, cos(t)));
	vec4 mid = VIEW_MATRIX * (MODEL_MATRIX * vec4(turn * at, 1.0) - vec4(INSTANCE_CUSTOM.xyz * back, 0.0));
	vec3 out_ = normalize(mat3(VIEW_MATRIX) * mat3(MODEL_MATRIX) * (turn * way));
	float dist = max(-mid.z, 0.1);
	float seen = max(dot(out_, normalize(-mid.xyz)), 0.0);
	float px = 2.0 * dist / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);
	float size = max(front ? 0.75 : 0.42, px * (front ? 4.5 : 3.0));
	light = vec4(front ? vec3(1.0, 0.93, 0.80) * 1.6 : vec3(1.0, 0.03, 0.02) * 0.8, pow(seen, front ? 3.0 : 1.0) * smoothstep(4.0, 14.0, dist) * exp(-dist / 2500.0));
	mid.xyz += vec3(VERTEX.xy * size, 0.0);
	mid.xyz *= 1.0 - min(0.35 / dist, 0.1);
	POSITION = PROJECTION_MATRIX * mid;
}

void fragment() {
	float r = length(UV - 0.5) * 2.0;
	float core = smoothstep(0.35, 0.05, r) * 4.0;
	float soft = pow(max(1.0 - r, 0.0), 3.0) * 0.6;
	ALBEDO = light.rgb * (core + soft) * light.a;
}
