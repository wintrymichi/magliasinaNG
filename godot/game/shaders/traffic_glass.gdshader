shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx, blend_mix;
// The glass of the traffic near by: the cabin and the lamps lie behind it.
#include "res://shaders/traffic_move.gdshaderinc"

void fragment() {
	float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
	ALBEDO = vec3(0.012, 0.016, 0.017);
	ROUGHNESS = 0.04;
	SPECULAR = 0.7;
	ALPHA = mix(0.45, 0.95, rim);
}
