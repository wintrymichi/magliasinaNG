shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, shadows_disabled;
// Under a car the sky does not light the road: a dark sheet with soft edges between its wheels (world/car_shade.gd). It is a surface
// of the traffic's models too and moves with them. UV: 0 inside, 1 at the outer edge, for the two directions.
#define SHADE
#include "res://shaders/traffic_move.gdshaderinc"

uniform float dark = 0.92;

void fragment() {
	ALBEDO = vec3(0.0);
	ALPHA = dark * (1.0 - smoothstep(0.0, 1.0, length(edge))) * upright;
}
