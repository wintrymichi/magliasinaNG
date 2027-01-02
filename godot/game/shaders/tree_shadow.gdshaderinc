// The shadow of a tree beyond the sun's shadow map: the tree's own flat picture as the sun sees it, laid on the slope. Nothing is worked
// out while driving, and it turns and stretches with the hour. It multiplies what is there; the stencil lets a pixel be darkened once only.

uniform sampler2DArray albedo_tex : source_color, filter_linear_mipmap, repeat_disable;
uniform float shadow_end = 3300.0;     // m, FarWood.shadow_end: a shadow is a pixel there
uniform float last = 1536.0;
global uniform vec4 sun_to;
global uniform float shadow_to;        // m: so far the sun's own shadows reach

varying flat float layer;
varying flat float part;               // how much of it is seen in the pattern of fade_far
varying flat float clump;
varying flat vec2 pick;
varying flat float dark;

// The corner in the scene; `how`: how dark it is, `seen`: which picture
vec3 shadow_corner(FarTree t, vec2 corner, vec3 eye, float depth, out float how, out vec2 seen) {
	vec3 sun = sun_to.xyz;
	float on = dot(t.slope, sun);
	// nearly along the slope it would be a streak many times as long as the tree, straight through hills and valleys.
	// None on ground seen from the side: beyond a crest it would hang in the sky.
	// Under the haze the ground's darkness is hidden with the ground
	how = min(sun_to.w, 1.0) * smoothstep(0.03, 0.15, dot(t.slope, normalize(eye - t.root))) * smoothstep(0.16, 0.42, on) * smoothstep(0.80, 1.0, depth / shadow_to) * exp(-depth * 0.00006) * smoothstep(shadow_end, shadow_end * 0.75, depth);
	float high;
	seen = mod(tree_picture(sun, t.turn, high), vec2(8.0, 3.0));
	vec3 c = vec3(0.0, t.kind.z * t.size, 0.0) + tree_corner(sun, high, corner) * t.kind.y * t.size;
	c -= sun * (dot(t.slope, c) / max(on, 0.16));
	return t.root + c;
}

// The same point of the picture, a little nearer: the ground out there is coarser than the one the tree was planted on
vec4 lift(vec3 v, mat4 projection) {
	float far = length(v);
	return projection * vec4(v * (1.0 - (1.5 + far * 0.0022) / far), 1.0);
}
