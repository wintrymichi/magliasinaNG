#[compute]
#version 450
// The triangles of one surface of a mesh, each with all that a ray needs to know of it, and their numbers on the curve.
#include "bvh_curve.glslinc"
layout(local_size_x = 64) in;
layout(set = 0, binding = 0, std430) writeonly buffer Keys { uvec2 keys[]; };
layout(set = 0, binding = 1, std430) writeonly buffer Raw { vec4 raw[]; };
layout(set = 0, binding = 2, std430) readonly buffer Positions { float positions[]; };
layout(set = 0, binding = 3, std430) readonly buffer Words { uint words[]; };
layout(set = 0, binding = 4, std430) readonly buffer Indices { uint indices[]; };
layout(push_constant, std430) uniform Push {
	vec4 low;                // of the mesh's box; w: first vertex's place in `positions`, in floats
	vec4 scale;              // 1 / its size; w: free
	uint first_position;     // floats
	uint first_word;
	uint stride;             // words a vertex
	uint uv;                 // words, place of the UV in a vertex; 255: none
	uint first_index;        // in units of their own size
	uint count;              // triangles
	uint out_;               // the first's place in `raw`
	uint surface;
	uint flags;              // 1: 32 bit indices, 2: colour in the vertices, 4: ground, its layer in the colour
	uint pad0, pad1, pad2;
} p;

uint index_at(uint i) {
	i += p.first_index;
	if ((p.flags & 1u) != 0u) return indices[i];
	return (indices[i >> 1] >> ((i & 1u) * 16u)) & 0xFFFFu;
}

vec3 position(uint v) {
	uint i = p.first_position + v * 3u;
	return vec3(positions[i], positions[i + 1u], positions[i + 2u]);
}

vec2 uv_at(uint v) {
	uint i = p.first_word + v * p.stride + p.uv;
	return vec2(uintBitsToFloat(words[i]), uintBitsToFloat(words[i + 1u]));
}

void main() {
	uint t = gl_GlobalInvocationID.x;
	if (t >= p.count) return;
	uvec3 v = uvec3(index_at(t * 3u), index_at(t * 3u + 1u), index_at(t * 3u + 2u));
	vec3 a = position(v.x), b = position(v.y), c = position(v.z);
	uint colour = 0xFFFFFFFFu;
	if ((p.flags & 4u) != 0u) colour = words[p.first_word + v.x * p.stride];
	else if ((p.flags & 2u) != 0u) {
		vec4 sum = unpackUnorm4x8(words[p.first_word + v.x * p.stride]) + unpackUnorm4x8(words[p.first_word + v.y * p.stride])
				+ unpackUnorm4x8(words[p.first_word + v.z * p.stride]);
		colour = packUnorm4x8(sum / 3.0);
	}
	uvec3 uv = uvec3(0u);
	if (p.uv != 255u) {
		vec2 u0 = uv_at(v.x), u1 = uv_at(v.y), u2 = uv_at(v.z), low = floor(min(u0, min(u1, u2)));
		uv = uvec3(packHalf2x16(u0 - low), packHalf2x16(u1 - low), packHalf2x16(u2 - low));
	}
	uint o = p.out_ + t;
	raw[o * 4u] = vec4(a, uintBitsToFloat(p.surface));
	raw[o * 4u + 1u] = vec4(b - a, uintBitsToFloat(colour));
	raw[o * 4u + 2u] = vec4(c - a, uintBitsToFloat(uv.x));
	raw[o * 4u + 3u] = vec4(uintBitsToFloat(uv.y), uintBitsToFloat(uv.z), 0.0, 0.0);
	vec3 mid = (min(a, min(b, c)) + max(a, max(b, c))) * 0.5;
	keys[o] = uvec2(curve((mid - p.low.xyz) * p.scale.xyz), o);
}
