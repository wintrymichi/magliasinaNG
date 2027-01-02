shader_type canvas_item;
// The houses of the minimap. Each outline is there twice, half a pixel inside and, clear, half a pixel outside: smooth edges on a screen
// without multisampling of flat drawings. CUSTOM0: the way out, how much of the point is seen.

uniform float m = 2.0;                     // metres a pixel

void vertex() {
	VERTEX += CUSTOM0.xy * m;
	COLOR.a *= CUSTOM0.z;
}
