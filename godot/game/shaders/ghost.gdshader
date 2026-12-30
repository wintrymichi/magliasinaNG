shader_type spatial;
render_mode unshaded, blend_mix, depth_prepass_alpha, shadows_disabled, cull_back, fog_disabled;
// The best run's car: a pale blue shell, brighter at its edges, that goes away when the camera is in it.

uniform vec3 tint : source_color = vec3(0.45, 0.78, 1.0);

void fragment() {
	float edge = pow(1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0), 2.0);
	ALBEDO = tint * (0.55 + 0.9 * edge);
	ALPHA = (0.22 + 0.6 * edge) * smoothstep(2.5, 7.0, -VERTEX.z);
}
