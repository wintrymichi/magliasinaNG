#[compute]
#version 450
// Sorting (bitonic) of the pairs number on the curve, thing. mode 0: fills up to a power of two, 1: sorts each 1024, 2: flips blocks of h, 3: disperses blocks of h,
// 4: the last steps within each 1024.
#include "bvh_node.glslinc"
#include "bvh.glslinc"
layout(local_size_x = 512) in;
layout(set = 0, binding = 0, std430) buffer Keys { uvec2 keys[]; };
const uint L = 1024u;
shared uvec2 part[L];

bool after(uvec2 a, uvec2 b) { return a.x > b.x || a.x == b.x && a.y > b.y; }

void global_swap(uint a, uint b) {
	uvec2 x = keys[a], y = keys[b];
	if (after(x, y)) { keys[a] = y; keys[b] = x; }
}

void local_swap(uint a, uint b) {
	uvec2 x = part[a], y = part[b];
	if (after(x, y)) { part[a] = y; part[b] = x; }
}

void local_flip(uint t, uint h) {
	uint q = (t / (h / 2u)) * h, r = t % (h / 2u);
	local_swap(q + r, q + h - 1u - r);
}

void local_disperse(uint t, uint h) {
	uint q = (t / (h / 2u)) * h, r = t % (h / 2u);
	local_swap(q + r, q + h / 2u + r);
}

void main() {
	uint t = gl_GlobalInvocationID.x;
	if (p.mode == 0u) {
		if (p.count + t < p.slots) keys[p.count + t] = uvec2(NONE, NONE);
		return;
	}
	if (p.mode == 2u || p.mode == 3u) {
		if (t >= p.slots / 2u) return;
		uint half_ = p.h / 2u, q = (t / half_) * p.h, r = t % half_;
		global_swap(q + r, p.mode == 2u ? q + p.h - 1u - r : q + half_ + r);
		return;
	}
	uint l = gl_LocalInvocationID.x, first = gl_WorkGroupID.x * L;
	part[l * 2u] = keys[first + l * 2u];
	part[l * 2u + 1u] = keys[first + l * 2u + 1u];
	barrier();
	if (p.mode == 1u) {
		for (uint h = 2u; h <= L; h *= 2u) {
			local_flip(l, h);
			barrier();
			for (uint hh = h / 2u; hh > 1u; hh /= 2u) {
				local_disperse(l, hh);
				barrier();
			}
		}
	} else {
		for (uint hh = L; hh > 1u; hh /= 2u) {
			local_disperse(l, hh);
			barrier();
		}
	}
	keys[first + l * 2u] = part[l * 2u];
	keys[first + l * 2u + 1u] = part[l * 2u + 1u];
}
