// The afterburner's flame (air/jet_body.gd): a cone of light, with the bright knots that stand in a fast jet.
shader_type spatial;
render_mode blend_add, unshaded, depth_draw_never, cull_disabled, shadows_disabled;

uniform float heat = 1.0;
uniform bool inner = false;

varying float along;

void vertex() {
	along = 0.5 - VERTEX.y;                       // 0 at the nozzle, 1 at the tip
}

float grain(vec2 p) {
	vec2 i = floor(p);
	vec2 f = smoothstep(0.0, 1.0, fract(p));
	vec4 h = fract(sin(vec4(dot(i, vec2(127.1, 311.7)), dot(i + vec2(1, 0), vec2(127.1, 311.7)), dot(i + vec2(0, 1), vec2(127.1, 311.7)),
			dot(i + vec2(1, 1), vec2(127.1, 311.7)))) * 43758.5453);
	return mix(mix(h.x, h.y, f.x), mix(h.z, h.w, f.x), f.y);
}

void fragment() {
	float face = abs(dot(normalize(NORMAL), normalize(VIEW)));
	float n = grain(vec2(UV.x * 18.0, along * 5.0 - TIME * 26.0)) * 0.6 + grain(vec2(UV.x * 40.0, along * 13.0 - TIME * 50.0)) * 0.4;
	float knots = pow(0.5 + 0.5 * cos(along * 6.2832 * 4.0), 3.0) * (1.0 - along);
	vec3 c = inner ? mix(vec3(1.0, 0.86, 0.66), vec3(0.55, 0.45, 1.0), along) : mix(vec3(1.0, 0.50, 0.18), vec3(0.45, 0.22, 0.75), smoothstep(0.1, 0.8, along));
	float a = pow(1.0 - along, inner ? 1.1 : 1.7) * smoothstep(0.0, 0.06, along) * pow(face, inner ? 0.7 : 1.4);
	a *= 0.65 + 0.7 * n;
	ALBEDO = c * (inner ? 2.4 + 5.0 * knots : 1.1 + 1.2 * knots) * a * heat;
}
