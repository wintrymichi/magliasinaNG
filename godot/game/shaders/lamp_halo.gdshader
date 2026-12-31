shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled, cull_disabled, fog_disabled;
// A lamp seen from afar: a small bright point that never gets smaller than about two pixels, and a soft halo near.

void vertex() {
	vec4 mid = MODELVIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0);
	float dist = max(-mid.z, 0.1);
	float px = 2.0 * dist / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);   // metres in a pixel there
	float size = max(0.9, px * 5.0);
	COLOR.a = min(1.0, 0.9 / size + 0.25) * exp(-dist / 6000.0);
	mid.xyz += vec3(VERTEX.xy * size, 0.0);
	mid.xyz *= 1.0 - min(0.4 / dist, 0.2);                                 // in front of its own lamp head
	POSITION = PROJECTION_MATRIX * mid;
}

void fragment() {
	float r = length(UV - 0.5) * 2.0;
	float core = smoothstep(0.35, 0.05, r) * 6.0;
	float soft = pow(max(1.0 - r, 0.0), 3.0) * 0.8;
	ALBEDO = mix(COLOR.rgb, vec3(1.0, 0.9, 0.75), 0.35) * (core + soft) * COLOR.a;
}
