shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled, cull_disabled, fog_disabled;
// Windows and lamps of villages far away (world/far_lights.gd): a point each, beyond the lamps that the tiles bring themselves.

global uniform float night_haze;

varying flat vec3 light;

void vertex() {
	vec4 at = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	float dist = length(at.xyz);
	float seed = fract(sin(dot(floor(VERTEX.xz / 4.0), vec2(12.9898, 78.233))) * 43758.5453);
	float size = VIEWPORT_SIZE.y / 720.0 * mix(1.5, 2.4, seed * seed);
	light = COLOR.rgb * mix(0.35, 1.5, seed) * smoothstep(1500.0, 2300.0, dist) * exp(-dist / mix(14000.0, 7000.0, night_haze)) * min(1.0, 3500.0 / dist + 0.25);
	// the height is that of the nearest road: a little towards the eye, or the hillside hides half of them
	at.xyz *= 1.0 - min(25.0 / dist, 0.02);
	POINT_SIZE = size;
	POSITION = PROJECTION_MATRIX * at;
	if (light.r < 0.004) POSITION = vec4(2.0, 2.0, 2.0, 1.0);
}

void fragment() {
	ALBEDO = light;
}
