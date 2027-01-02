// The rubber of a sliding tyre on the road (world/skid_marks.gd). UV.x goes across the mark (0 to 1), UV.y along it in metres; COLOR.a: how dark.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled;

global uniform sampler2D surface_noise : filter_linear_mipmap, repeat_enable;     // see daylight.gd

void vertex() {
	vec3 v = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v *= 1.0 - min(0.006, 0.12 / max(length(v), 0.1));                       // a little nearer: a road is never quite flat
	POSITION = PROJECTION_MATRIX * vec4(v, 1.0);
}

void fragment() {
	float x = abs(UV.x * 2.0 - 1.0);
	float px = fwidth(UV.x);
	float near = clamp(1.3 - px * 9.0, 0.0, 1.0);                            // finer than a pixel: the mean
	// the shoulders of the tread press hardest, its grooves leave thin light lines
	float groove = smoothstep(0.10, 0.03, abs(fract(UV.x * 4.0 + 0.5) - 0.5)) * step(x, 0.8);
	float ribs = mix(0.86, (0.80 + 0.20 * smoothstep(0.35, 0.85, x)) * (1.0 - 0.45 * groove), near);
	float edge = 1.0 - smoothstep(0.80, 1.0, x);
	// torn along its way, and worn off the tops of the stones
	float drawn = texture(surface_noise, vec2(UV.x * 0.45, UV.y * 0.035)).a;
	float stones = texture(surface_noise, UV * vec2(0.3, 1.5) + 0.37).a;
	float worn = 0.78 + 0.75 * (drawn - 0.5) + 0.55 * (stones - 0.5) * near;
	ALBEDO = vec3(0.0135, 0.0130, 0.0130);
	ROUGHNESS = 0.72;
	SPECULAR = 0.3;
	ALPHA = clamp(COLOR.a * edge * ribs * worn * 1.05, 0.0, 0.92);
}
