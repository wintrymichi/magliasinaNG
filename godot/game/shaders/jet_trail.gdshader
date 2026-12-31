// Smoke and vapour behind the jet (air/jet_trail.gd): a band that always shows its broad side. In COLOR: the colour and how thick.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, specular_disabled, diffuse_lambert_wrap;

global uniform sampler2D surface_noise : filter_linear_mipmap, repeat_enable;     // see daylight.gd

void vertex() {
	NORMAL = vec3(0.0, 1.0, 0.0);
}

void fragment() {
	float x = UV.x * 2.0 - 1.0;
	float n = texture(surface_noise, vec2(UV.y * 0.02, UV.x * 0.35)).a * 0.6 + texture(surface_noise, vec2(UV.y * 0.07, UV.x * 0.9 + 0.3)).a * 0.4;
	float edge = clamp((1.0 - abs(x)) * 1.7 + (n - 0.5) * 1.5 - 0.12, 0.0, 1.0);
	ALBEDO = COLOR.rgb * (0.85 + 0.3 * n);
	BACKLIGHT = COLOR.rgb * 0.4;
	NORMAL = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	ROUGHNESS = 1.0;
	ALPHA = clamp(COLOR.a * edge * edge * smoothstep(2.0, 12.0, -VERTEX.z), 0.0, 1.0);
}
