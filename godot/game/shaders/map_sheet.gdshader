shader_type canvas_item;
// A printed map from the ground itself: woods and lakes as flat tints, height lines, and a soft shade from the north-west.
// heights: metres, north up; none: below -1000. kinds: 1 wood, 2 lake (by level), 0 open.

uniform sampler2D heights : filter_linear, repeat_disable;
uniform sampler2D kinds : filter_linear, repeat_disable;
uniform vec2 size_m;                       // of the whole picture
uniform vec4 paper : source_color;
uniform vec4 wood : source_color;
uniform vec4 water : source_color;
uniform vec4 contour : source_color;
uniform float lake = -1000.0;              // m, under it there is water
uniform float shown = 1.0;

float h(vec2 uv) {                         // smooth between the samples, or the lines get corners
	vec2 n = vec2(textureSize(heights, 0));
	vec2 p = uv * n - 0.5;
	vec2 f = fract(p);
	p = floor(p);
	vec2 w1 = f * f * (3.0 - 2.0 * f);
	return texture(heights, (p + 0.5 + w1) / n).r;
}

float soft(vec2 uv, vec2 d) {
	return (h(uv) * 2.0 + h(uv + vec2(d.x, 0.0)) + h(uv - vec2(d.x, 0.0)) + h(uv + vec2(0.0, d.y)) + h(uv - vec2(0.0, d.y))) / 6.0;
}

float line(float v, float step_m, float px, float slope) {
	float m = abs(fract(v / step_m + 0.5) - 0.5) * step_m;      // m of height to the next line
	return 1.0 - smoothstep(px * 0.5 - 0.5, px * 0.5 + 0.5, m / max(slope, 1e-4));
}

void fragment() {
	vec2 d = vec2(6.0) / size_m;
	float here = soft(UV, d);
	vec2 g = vec2(soft(UV + vec2(d.x, 0.0), d) - soft(UV - vec2(d.x, 0.0), d), soft(UV + vec2(0.0, d.y), d) - soft(UV - vec2(0.0, d.y), d)) / 12.0;
	vec2 m_px = vec2(dFdx(UV.x), dFdy(UV.y)) * size_m;
	float slope = length(g * m_px);            // m of height for a pixel
	vec2 e = d * 2.0;                          // an edge of the known ground is no cliff
	float there = step(-900.0, min(min(h(UV + e), h(UV - e)), min(h(UV + vec2(e.x, -e.y)), h(UV + vec2(-e.x, e.y)))));
	float lake_here = there * (1.0 - smoothstep(lake - 0.2, lake + 0.2, here));
	vec3 c = mix(paper.rgb, wood.rgb, smoothstep(0.35, 0.65, texture(kinds, UV).r) * (1.0 - lake_here));
	vec3 n = normalize(vec3(-g.x, 1.0, -g.y));
	float light = dot(n, normalize(vec3(-0.6, 0.9, -0.6)));
	float shade = clamp((light - 0.69) * 0.9, -0.34, 0.10);
	c = c * (1.0 + shade) ;
	float l10 = line(here, 10.0, 1.0, slope) * 0.55 * (1.0 - smoothstep(1.6, 3.2, slope));      // too steep: only the strong ones
	float l50 = line(here, 50.0, 1.9, slope) * 0.95;
	c = mix(c, contour.rgb, max(l10, l50) * (1.0 - lake_here));
	c = mix(c, water.rgb, lake_here);
	float shore = lake_here * (1.0 - smoothstep(0.0, 1.5, (lake - here) / max(slope, 1e-3)));
	c = mix(c, water.rgb * vec3(0.35, 0.55, 0.75), shore * 0.8);
	COLOR = vec4(mix(paper.rgb, c, there * shown), 1.0);
}
