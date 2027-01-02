#[compute]
#version 450
// The light grid, step 2: the triangles of a tile's collision cells (beamng/ticino/collision.py), read from the file's own bytes.
// Every triangle is walked over in steps finer than a cell, by STRIPS threads together: one alone took 1.5 ms for the largest.
#include "light_field.glslinc"

layout(local_size_x = 64) in;
layout(set = 0, binding = 0, r8ui) uniform writeonly uimage3D solid;
layout(set = 0, binding = 1) uniform sampler2D ground;
layout(set = 0, binding = 2, rgba8) uniform writeonly image2D floor_tone;
layout(set = 0, binding = 3, std430) restrict readonly buffer Bytes { uint b[]; };
layout(push_constant) uniform P {
	vec2 corner;             // of the cell in the atlas, m
	float z0;
	float side;              // of the atlas, m
	uint verts;              // where the corners begin, bytes
	uint tris;
	uint count;
	uint kind;
} p;

uint u16(uint at) {
	uint w = b[at >> 2], s = (at & 3u) * 8u;
	return s == 24u ? ((w >> 24) | (b[(at >> 2) + 1u] << 8)) & 0xffffu : (w >> s) & 0xffffu;
}

vec3 corner_of(uint i) {
	uint at = p.verts + i * 6u;
	return vec3(p.corner + (vec2(u16(at), u16(at + 2u)) - 16384.0) * 0.01, p.z0 + float(u16(at + 4u)) * 0.01);
}

const uint STRIPS = 16u;                // as in light_field.gd

void main() {
	uint t = gl_GlobalInvocationID.x / STRIPS;
	if (t >= p.count) return;
	vec3 a = corner_of(u16(p.tris + t * 6u)), q = corner_of(u16(p.tris + t * 6u + 2u)), c = corner_of(u16(p.tris + t * 6u + 4u));
	vec3 e = q - a, f = c - a;
	vec3 n = cross(e, f);
	float area = length(n);
	if (area < 1e-4) return;
	bool flat_ = abs(n.z) > 0.7 * area;
	int nu = clamp(int(ceil(max(length(e), length(c - q)) / 0.9)), 1, 160);
	int nv = clamp(int(ceil(length(f) / 0.9)), 1, 160);
	int most = int(p.side / SOLID);
	for (int i = int(gl_GlobalInvocationID.x % STRIPS); i <= nu; i += int(STRIPS)) for (int j = 0; j <= nv; j++) {
		float u = float(i) / float(nu), v = float(j) / float(nv);
		if (u + v > 1.0) { if (u + v > 1.0 + 1.0 / float(max(nu, nv))) continue; float s = u + v; u /= s; v /= s; }
		vec3 at = a + e * u + f * v;
		float up = at.z - textureLod(ground, at.xy / p.side, 0.0).r;
		ivec2 k = ivec2(floor(at.xy / SOLID));
		k = ivec2(mod(vec2(k), vec2(most)));
		if (up < 0.9) {
			// lies on the ground: a road, a pavement
			if (flat_ && up > -1.5) imageStore(floor_tone, k / 2, vec4(sqrt(p.kind == 1u ? TONES[3] : TONES[p.kind]), 1.0));
			if (flat_ || up < 0.0) continue;
		}
		if (up < TALL) imageStore(solid, ivec3(k, int(up / SOLID)), uvec4(p.kind));
	}
}
