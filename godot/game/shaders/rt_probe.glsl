#[compute]
#version 450
// Tests (tests/rays_test.gd): rays from a list, what they hit and how many nodes they visited.
// trace 2: see rt_light_mix.glsl
#include "rt_trace.glslinc"
layout(local_size_x = 64) in;
layout(set = 0, binding = 0, std430) readonly buffer Rays { vec4 rays[]; };        // from, most; direction
layout(set = 0, binding = 1, std430) writeonly buffer Out { vec4 out_[]; };        // t (-1: none), nodes, colour's sum, surface
layout(push_constant) uniform P { uint count; uint a, b, c; } p;

void main() {
	uint i = gl_GlobalInvocationID.x;
	if (i >= p.count) return;
	Hit h = trace(rays[i * 2u].xyz, rays[i * 2u + 1u].xyz, rays[i * 2u].w, false);
	vec3 n = vec3(0.0), c = vec3(0.0);
	float g;
	if (h.tri != NONE) look(h, rays[i * 2u + 1u].xyz, n, c, g);
	out_[i * 2u] = vec4(h.tri == NONE ? -1.0 : h.t, float(steps_), float(h.thing), 0.0);
	out_[i * 2u + 1u] = vec4(c, n.y);
}
