#[compute]
#version 450
// The boxes, from the leaves up: whoever comes second to a node takes both boxes further.
#include "bvh_node.glslinc"
#include "bvh.glslinc"
layout(local_size_x = 64) in;
layout(set = 0, binding = 0, std430) readonly buffer Keys { uvec2 keys[]; };
layout(set = 0, binding = 1, std430) readonly buffer Raw { vec4 raw[]; };
layout(set = 0, binding = 2, std430) coherent buffer Nodes { Node nodes[]; };
layout(set = 0, binding = 4, std430) readonly buffer Parents { uint parents[]; };
layout(set = 0, binding = 5, std430) coherent buffer Been { uint been[]; };

void main() {
	uint i = gl_GlobalInvocationID.x;
	if (i >= p.count) return;
	uint k = keys[i].y * 4u;
	vec3 lo, hi;
	if (p.top == 1u) {
		lo = raw[k].xyz;
		hi = raw[k + 1u].xyz;
	} else {
		vec3 a = raw[k].xyz, b = a + raw[k + 1u].xyz, c = a + raw[k + 2u].xyz;
		lo = min(a, min(b, c)) - 1e-4;
		hi = max(a, max(b, c)) + 1e-4;
	}
	uint up = parents[p.slots + i];
	for (int turn = 0; turn < 80; turn++) {
		uint n = p.first_node + (up >> 1);
		if ((up & 1u) == 0u) { nodes[n].amin = lo; nodes[n].amax = hi; }
		else { nodes[n].bmin = lo; nodes[n].bmax = hi; }
		memoryBarrierBuffer();
		if (p.count == 1u) return;
		if (atomicAdd(been[up >> 1], 1u) == 0u) return;
		memoryBarrierBuffer();
		if ((up >> 1) == 0u) return;
		lo = min(nodes[n].amin, nodes[n].bmin);
		hi = max(nodes[n].amax, nodes[n].bmax);
		up = parents[up >> 1];
	}
}
