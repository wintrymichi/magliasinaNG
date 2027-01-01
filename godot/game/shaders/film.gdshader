shader_type canvas_item;
render_mode blend_mul, unshaded;
// Darker corners and grain over the finished picture. It multiplies, so the picture need not be read back.
uniform float corners = 0.25;
uniform float grain = 0.04;
uniform float seed = 0.0;

float hash(vec2 p) {
	vec3 q = fract(vec3(p.xyx) * 0.1031);
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
}

void fragment() {
	vec2 c = (UV - 0.5) * vec2(1.0, 0.8);
	float v = 1.0 - corners * smoothstep(0.22, 0.75, length(c) * 1.25);
	float g = hash(floor(FRAGCOORD.xy / 1.5) + seed) + hash(floor(FRAGCOORD.xy / 1.5) - seed + 71.0) - 1.0;
	COLOR = vec4(vec3(v * (1.0 - grain * abs(g))), 1.0);
}
