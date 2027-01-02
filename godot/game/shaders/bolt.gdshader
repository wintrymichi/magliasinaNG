// A stroke of lightning (world/weather.gd): a band that faces the camera, a white thread in a blue glow. UV.x across, COLOR.a how strong.
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;

uniform float power = 0.0;

void fragment() {
	float d = abs(UV.x * 2.0 - 1.0);
	float core = smoothstep(0.13, 0.05, d);
	float glow = exp(-d * d * 9.0) * (1.0 - d);
	ALBEDO = (vec3(0.95, 0.97, 1.0) * core * 9.0 + vec3(0.35, 0.48, 1.0) * glow * 0.55) * power * COLOR.a;
}
