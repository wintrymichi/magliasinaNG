shader_type canvas_item;
// The ground of the minimap, as a relief model: flat colours, shaded by a sun in the north-west, lakes with a light shore.
// The picture has four planes one under the other (ui/map/map_ground.gd): meadow, wood, water (the shore at a half), shade (a half is flat).

uniform vec2 inner;                        // pixels of a plane's side, and how many of them at each edge belong to the neighbours
uniform vec4 land : source_color;
uniform vec4 meadow : source_color;
uniform vec4 wood : source_color;
uniform vec4 water : source_color;
uniform vec4 shore : source_color;
uniform float relief = 1.0;

#define plane(p, k) texture(TEXTURE, vec2(p.x, (p.y + k) * 0.25)).r

vec2 rim(vec2 p) {                         // never into the plane above or below
	return clamp(p, vec2(0.5 / inner.x), vec2(1.0 - 0.5 / inner.x));
}

void fragment() {
	vec2 p = rim((UV * (inner.x - 2.0 * inner.y) + inner.y) / inner.x);
	vec3 c = mix(land.rgb, meadow.rgb, plane(p, 0.0));
	c = mix(c, wood.rgb, plane(p, 1.0));
	// soft light: the colour stays, no grey veil over it
	float s = mix(0.5, plane(p, 3.0), relief);
	c = s < 0.5 ? c - (1.0 - 2.0 * s) * c * (1.0 - c) : c + (2.0 * s - 1.0) * (sqrt(c) - c);
	vec2 d = vec2(0.8 / inner.x, 0.0);     // a quay's corners are finer than the squares of the picture
	float w = (plane(p, 2.0) * 2.0 + plane(rim(p + d.xy), 2.0) + plane(rim(p - d.xy), 2.0) + plane(rim(p + d.yx), 2.0)
			+ plane(rim(p - d.yx), 2.0)) / 6.0 - 0.5;
	float px = w / max(fwidth(w), 0.004);  // pixels from the shore
	c = mix(c, water.rgb, clamp(px + 0.5, 0.0, 1.0));
	c = mix(c, shore.rgb, clamp(1.3 - abs(px), 0.0, 1.0) * 0.85);
	COLOR = vec4(c, COLOR.a);
}
