shader_type canvas_item;
// A picture drawn in a transparent SubViewport: its colours hold their alpha already. Taken out again, so that it fades like any other.

void fragment() {
	vec4 t = texture(TEXTURE, UV);
	COLOR = vec4(t.rgb / max(t.a, 0.004), t.a);
}
