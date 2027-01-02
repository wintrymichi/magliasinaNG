shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, depth_test_disabled, shadows_disabled, cull_front, fog_disabled;
// The light of a lit shop window on the pavement in front of it (world/shop_lights.gd): a box whose pixels look up what lies behind them
// and add what a lit rectangle of the window's size throws on a level piece of ground there. No lamp, no shadow.

#include "res://shaders/shop_scenes.gdshaderinc"

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
uniform float power = 0.85;             // the lightness of the ground is not known here: one for paving and asphalt, times the window's own 1.25

const float REACH = 4.2, SIDE = 2.4;    // m: how far to the street and to the sides

varying flat mat3 to_window;
varying flat vec3 foot;
varying flat vec2 size;
varying flat vec3 light;

void vertex() {
	size = INSTANCE_CUSTOM.xy;
	VERTEX = vec3(VERTEX.x * (size.x + 2.0 * SIDE), mix(-1.3, 0.35, VERTEX.y + 0.5), (VERTEX.z + 0.5) * REACH);
	foot = MODELVIEW_MATRIX[3].xyz;
	to_window = transpose(mat3(MODELVIEW_MATRIX));
	float far = length(foot);
	light = SHOP_GLOW[int(INSTANCE_CUSTOM.z + 0.5)] * vec3(1.0, 0.93, 0.82) * power * smoothstep(90.0, 55.0, far);
	if (far > 90.0) VERTEX = vec3(0.0);
}

// of a lit rectangle that stands on the ground from 0 to a beside the point, h high, d away: the part of the sky that it takes
float seen(float a, float h, float d) {
	float e = sqrt(d * d + h * h);
	return atan(a / d) - d / e * atan(a / e);
}

void fragment() {
	vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, texture(depth_tex, SCREEN_UV).r, 1.0);
	vec3 p = to_window * (v.xyz / v.w - foot);
	float d = p.z, a = size.x * 0.5;
	if (d < 0.02 || d > REACH || abs(p.x) > a + SIDE || p.y > 0.35 || p.y < -1.3) discard;
	float h = size.y - p.y;
	float part = (seen(a - p.x, h, d) + seen(a + p.x, h, d)) / TAU;
	// not on what stands up, as the wall under the window
	vec3 n = normalize(cross(dFdx(p), dFdy(p)));
	float edge = smoothstep(REACH, REACH * 0.55, d) * smoothstep(a + SIDE, a + 0.4 * SIDE, abs(p.x)) * smoothstep(0.02, 0.12, d);
	ALBEDO = light * part * edge * smoothstep(0.35, 0.0, p.y - 0.02) * smoothstep(0.4, 0.8, abs(n.y));
}
