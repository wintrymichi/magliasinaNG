shader_type spatial;
// The far view: one colour a vertex, no texture. A cell of level 2 (4 x 4 tiles) is not drawn on the tiles that
// something finer covers: bit x + 4 y of `covered`, from the south-west (world/far_view.gd).

instance uniform int covered = 0;
varying vec2 tile;

void vertex() {
	// sRGB, as the exporter writes them
	COLOR.rgb = mix(pow((COLOR.rgb + 0.055) / 1.055, vec3(2.4)), COLOR.rgb / 12.92, lessThan(COLOR.rgb, vec3(0.04045)));
	tile = vec2(VERTEX.x, -VERTEX.z) / 384.0;
}

void fragment() {
	if (covered != 0) {
		ivec2 t = clamp(ivec2(floor(tile)), ivec2(0), ivec2(3));
		if ((covered >> (t.x + 4 * t.y) & 1) == 1) discard;
	}
	ALBEDO = COLOR.rgb;
	ROUGHNESS = 0.95;
	SPECULAR = 0.2;
}
