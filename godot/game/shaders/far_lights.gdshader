shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled, cull_disabled, fog_disabled;
// Windows and lamps of villages far away (world/far_lights.gd): a point each, with a little glow. Few from some hundred metres on, where the houses
// have lit windows of their own, all of them beyond the lamps that the tiles bring themselves.

global uniform float night_haze;

varying flat vec3 light;
varying flat float core;

void vertex() {
	vec4 at = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	float dist = length(at.xyz);
	float seed = fract(sin(dot(floor(VERTEX.xz / 4.0), vec2(12.9898, 78.233))) * 43758.5453);
	float bright = fract(seed * 91.7);
	float size = VIEWPORT_SIZE.y / 720.0 * mix(1.3, 2.3, bright * bright) * mix(1.5, 1.0, smoothstep(600.0, 2500.0, dist));
	float here = smoothstep(450.0, 800.0, dist) * step(seed, mix(0.45, 1.0, smoothstep(1200.0, 2300.0, dist)));
	light = COLOR.rgb * mix(0.35, 1.3, bright) * here * exp(-dist / mix(14000.0, 7000.0, night_haze)) * min(1.0, 3500.0 / dist + 0.25);
	// the height is that of the nearest road: a little towards the eye, or the hillside hides half of them
	at.xyz *= 1.0 - min(25.0 / dist, 0.02);
	core = 0.30;
	POINT_SIZE = size / core;
	POSITION = PROJECTION_MATRIX * at;
	if (light.r < 0.004) POSITION = vec4(2.0, 2.0, 2.0, 1.0);
}

void fragment() {
	float r = length(POINT_COORD * 2.0 - 1.0);
	float off = max(1.0 - r, 0.0);
	ALBEDO = light * (smoothstep(core * 1.25, core * 0.75, r) + 0.10 * off * off);
}
