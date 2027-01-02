#[compute]
#version 450
// From the sorted numbers to the tree, all nodes at once (Karras 2012). The triangles go to their place in the same step: in the order of the curve.
#include "bvh_node.glslinc"
#include "bvh.glslinc"
layout(local_size_x = 64) in;
layout(set = 0, binding = 0, std430) readonly buffer Keys { uvec2 keys[]; };
layout(set = 0, binding = 1, std430) readonly buffer Raw { vec4 raw[]; };
layout(set = 0, binding = 2, std430) writeonly buffer Nodes { Node nodes[]; };
layout(set = 0, binding = 3, std430) writeonly buffer Tris { vec4 tris[]; };
layout(set = 0, binding = 4, std430) writeonly buffer Parents { uint parents[]; };    // of the nodes, then of the leaves: node * 2 + which child
layout(set = 0, binding = 5, std430) writeonly buffer Been { uint been[]; };

int same(int i, int j) {
	if (j < 0 || j >= int(p.count)) return -1;
	uint a = keys[i].x, b = keys[j].x;
	return a != b ? 31 - findMSB(a ^ b) : 63 - findMSB(uint(i ^ j));
}

void main() {
	int i = int(gl_GlobalInvocationID.x), n = int(p.count);
	if (i >= n) return;
	if (p.top == 0u) {
		uint from = keys[i].y * 4u, to = (p.first_tri + uint(i)) * 4u;
		for (uint k = 0u; k < 4u; k++) tris[to + k] = raw[from + k];
	}
	if (n == 1) {
		nodes[p.first_node].a = LEAF | (p.top == 1u ? keys[0].y : p.first_tri);
		nodes[p.first_node].b = NONE;
		parents[p.slots] = 0u;
		been[0] = 0u;
		return;
	}
	if (i >= n - 1) return;
	been[i] = 0u;
	int d = same(i, i + 1) > same(i, i - 1) ? 1 : -1;
	int least = same(i, i - d), most = 2;
	while (same(i, i + most * d) > least) most *= 2;
	int l = 0;
	for (int t = most / 2; t >= 1; t /= 2) if (same(i, i + (l + t) * d) > least) l += t;
	int j = i + l * d, node = same(i, j), s = 0;
	for (int t = l; t > 1; ) {
		t = (t + 1) / 2;
		if (same(i, i + (s + t) * d) > node) s += t;
	}
	int split = i + s * d + min(d, 0);
	bool left = min(i, j) == split, right = max(i, j) == split + 1;
	nodes[p.first_node + uint(i)].a = left ? LEAF | (p.top == 1u ? keys[split].y : p.first_tri + uint(split)) : p.first_node + uint(split);
	nodes[p.first_node + uint(i)].b = right ? LEAF | (p.top == 1u ? keys[split + 1].y : p.first_tri + uint(split + 1)) : p.first_node + uint(split + 1);
	parents[left ? p.slots + uint(split) : uint(split)] = uint(i) * 2u;
	parents[right ? p.slots + uint(split + 1) : uint(split + 1)] = uint(i) * 2u + 1u;
}
