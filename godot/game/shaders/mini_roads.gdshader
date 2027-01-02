shader_type canvas_item;
// The roads of the minimap: every straight piece is four points, the width comes from here, in pixels whatever the scale.
// UV: m along the piece at this end, its length. CUSTOM0: its direction, the side, the class (+ 4 in a tunnel).

uniform float m = 2.0;                     // metres a pixel
uniform float wide[4];                     // px
uniform float more = 0.0;                  // px wider: the dark edge under the road
uniform vec4 colour[4] : source_color;
uniform bool edge = false;

varying vec2 at;
varying flat float long;
varying flat float half_px;
varying flat float kind;

void vertex() {
	float k = CUSTOM0.w;
	int c = int(mod(k, 4.0) + 0.5);
	half_px = (wide[c] + (c > 0 && k < 4.0 ? more : 0.0)) * 0.5;
	float r = (half_px + 1.0) * m;
	float end = UV.x > 0.0 ? 1.0 : -1.0;
	VERTEX += CUSTOM0.xy * end * r + vec2(-CUSTOM0.y, CUSTOM0.x) * CUSTOM0.z * r;
	at = vec2(UV.x + end * r, CUSTOM0.z * r);
	long = UV.y;
	kind = k;
	COLOR = vec4(colour[c].rgb, COLOR.a);
}

void fragment() {
	float d = length(vec2(at.x - clamp(at.x, 0.0, long), at.y)) / m;
	float a = clamp(half_px + 0.5 - d, 0.0, 1.0) * min(half_px * 2.0, 1.0);
	bool tunnel = kind > 3.5;
	if (tunnel || kind < 0.5) {            // dashes: a tunnel under everything, a track without an edge
		a *= step(fract(at.x / m / (tunnel ? 10.0 : 7.4)), 0.54) * (tunnel ? 0.45 : 1.0);
		if (tunnel != edge) {
			a = 0.0;
		}
	}
	COLOR.a *= a;
}
