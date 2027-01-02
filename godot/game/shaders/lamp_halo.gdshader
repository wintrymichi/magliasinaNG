shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled, cull_disabled, fog_disabled;
// A street lamp at night, one quad: the glowing head that never gets smaller than about two pixels, its glow in damp air and the cone of
// light under it. Everything is counted in metres round the head, so that the same lamp is right near and far.

global uniform float night_haze;       // 0 clear air, 1 damp: glow and cones (daylight.gd)
global uniform float fog_near;         // 1: the volumetric fog draws the cones of the lamps near the car itself

uniform float head = 0.26;             // m
uniform float cone_part = 1.0;         // 0: a lamp that lights no ground, as a traffic light (traffic/traffic_glow.gd)
uniform float power = 1.0;
uniform float wide = 9.0;              // m, half the picture

varying vec2 p;
varying flat float px;
varying flat float half_wide;
varying flat float air;

void vertex() {
	vec4 mid = MODELVIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0);
	float dist = max(-mid.z, 0.1);
	px = 2.0 * dist / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);   // metres in a pixel there
	half_wide = max(mix(min(1.4, wide), wide * mix(1.0, 0.6 + 0.4 * smoothstep(25.0, 110.0, dist), fog_near), night_haze), px * 4.0);
	air = mix(0.25, 1.0, night_haze) * mix(1.0, smoothstep(30.0, 170.0, dist) * 0.55 + 0.45, fog_near);
	p = VERTEX.xy * 2.0 * half_wide;
	COLOR.a = exp(-dist / mix(6000.0, 2200.0, night_haze));
	// upright: the cone hangs under the lamp, also when the camera looks down or leans
	vec3 up = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz + vec3(0.0, 1e-4, 0.0));
	vec3 side = normalize(cross(up, normalize(mid.xyz)));
	mid.xyz += (-side * p.x + normalize(cross(normalize(mid.xyz), side)) * -p.y * -1.0);
	mid.xyz *= 1.0 - min(0.4 / dist, 0.2);                           // in front of its own lamp head
	POSITION = PROJECTION_MATRIX * mid;
}

void fragment() {
	float r = length(p);
	float c = max(head, 2.0 * px);
	float core = smoothstep(c * 1.25, c * 0.45, r) * 12.0 * mix(1.0, head / c, 0.65);
	float edge = max(1.0 - r * r / (half_wide * half_wide), 0.0);
	edge *= edge;
	float glow = 0.17 / (r * r + 0.10);
	float down = max(-p.y, 0.0);
	float cone = smoothstep(1.25, 0.15, abs(p.x) / (down + 0.12)) * smoothstep(0.0, 0.5, down) * 0.42 / (down * 0.55 + 0.45);
	// white-hot only from near: a village on a far ridge, its lamps one behind the other, was one white patch
	float off = smoothstep(0.12, 0.60, px);
	core *= mix(1.0, 0.22, off * cone_part);
	vec3 white = mix(COLOR.rgb, vec3(1.0, 0.95, 0.88), 0.5 * cone_part * (1.0 - off));
	ALBEDO = (white * core + COLOR.rgb * (glow + cone * cone_part) * air * edge) * COLOR.a * power;
}
