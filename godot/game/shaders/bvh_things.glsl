#[compute]
#version 450
// Things that stand in the map (a mesh at a place, or a tree at many): where a ray has to be turned for each, and its box in the scene.
#include "bvh_curve.glslinc"
#include "bvh_node.glslinc"
layout(local_size_x = 64) in;
layout(set = 0, binding = 0, std430) writeonly buffer Keys { uvec2 keys[]; };
layout(set = 0, binding = 1, std430) writeonly buffer Raw { vec4 raw[]; };
layout(set = 0, binding = 2, std430) readonly buffer Places { float places[]; };      // 12 numbers each, the rows of its transform
layout(set = 0, binding = 3, std430) readonly buffer Nodes { Node nodes[]; };
layout(set = 0, binding = 4, std430) writeonly buffer Things { vec4 things[]; };      // 4 each: rows of the way back, then its tree
layout(set = 0, binding = 5, std430) readonly buffer Roots { uint roots[]; };
layout(push_constant, std430) uniform Push {
	vec4 at;                 // of the group in the scene; w: how far from the eye one of them counts
	vec4 eye;                // w: half the side of the cube for the curve
	uint first;              // in `places`
	uint count;
	uint cut;                // a large mesh comes as 2^cut pieces of its tree: whole ones overlap so much that a ray had to look into 25 of them
	uint out_;               // the first piece's number
} p;

void main() {
	uint i = gl_GlobalInvocationID.x;
	if (i >= p.count << p.cut) return;
	uint from = p.first + (i >> p.cut), o = p.out_ + i, k = from * 12u;
	mat3 m = transpose(mat3(places[k], places[k + 1u], places[k + 2u], places[k + 4u], places[k + 5u], places[k + 6u], places[k + 8u], places[k + 9u], places[k + 10u]));
	vec3 to = vec3(places[k + 3u], places[k + 7u], places[k + 11u]) + p.at.xyz;
	float det = determinant(m);
	// down the mesh's tree, left or right by the bits of the piece's number
	uint ref = roots[from], way = i & ((1u << p.cut) - 1u);
	Node n = nodes[ref];
	vec3 lo = n.amin, hi = n.amax;
	if (n.b != 0xFFFFFFFFu) { lo = min(lo, n.bmin); hi = max(hi, n.bmax); }
	bool none = false;
	for (uint b = 0u; b < p.cut; b++) {
		if ((ref & 0x80000000u) != 0u) { none = way != 0u; break; }       // a single triangle already: one piece has it
		n = nodes[ref];
		if ((way & 1u) != 0u) { lo = n.bmin; hi = n.bmax; ref = n.b; none = ref == 0xFFFFFFFFu; if (none) break; }
		else { lo = n.amin; hi = n.amax; ref = n.a; }
		way >>= 1;
	}
	if (none || abs(det) < 1e-9 || distance(to, p.eye.xyz) > p.at.w) {
		raw[o * 4u] = vec4(vec3(1e9), 0.0);
		raw[o * 4u + 1u] = vec4(vec3(1e9), 0.0);
		keys[o] = uvec2(0xFFFFFFFEu, o);
		return;
	}
	mat3 back = inverse(m);
	vec3 t = -(back * to);
	things[o * 4u] = vec4(back[0][0], back[1][0], back[2][0], t.x);
	things[o * 4u + 1u] = vec4(back[0][1], back[1][1], back[2][1], t.y);
	things[o * 4u + 2u] = vec4(back[0][2], back[1][2], back[2][2], t.z);
	things[o * 4u + 3u] = vec4(uintBitsToFloat(ref), 0.0, 0.0, 0.0);
	vec3 c = m * ((lo + hi) * 0.5) + to, e = (hi - lo) * 0.5;
	e = abs(m[0]) * e.x + abs(m[1]) * e.y + abs(m[2]) * e.z + 0.001;
	raw[o * 4u] = vec4(c - e, 0.0);
	raw[o * 4u + 1u] = vec4(c + e, 0.0);
	keys[o] = uvec2(curve((c - p.eye.xyz) / (p.eye.w * 2.0) + 0.5), o);
}
