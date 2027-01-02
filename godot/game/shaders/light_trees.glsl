#[compute]
#version 450
// The light grid, between steps 1 and 2: the crowns of a tile's trees, which let a part of the light through.
#include "light_field.glslinc"

layout(local_size_x = 64) in;
layout(set = 0, binding = 0, r8ui) uniform writeonly uimage3D solid;
layout(set = 0, binding = 1) uniform sampler2D ground;
layout(set = 0, binding = 2, std430) restrict readonly buffer Trees { vec4 tree[]; };      // east, north, height of the foot, 1000 * height in dm + reach in dm
layout(push_constant) uniform P { vec2 corner; float side; uint count; } p;

void main() {
	uint t = gl_GlobalInvocationID.x;
	if (t >= p.count) return;
	vec4 w = tree[t];
	float high = floor(w.w / 1000.0) * 0.1, wide = mod(w.w, 1000.0) * 0.1;
	vec3 mid = vec3(p.corner + w.xy, w.z + high * 0.62);
	vec3 half_ = vec3(wide, wide, high * 0.38);
	int most = int(p.side / SOLID);
	ivec2 lo = ivec2(floor((mid.xy - wide) / SOLID)), hi = ivec2(floor((mid.xy + wide) / SOLID));
	for (int y = lo.y; y <= hi.y; y++) for (int x = lo.x; x <= hi.x; x++) {
		vec2 at = (vec2(x, y) + 0.5) * SOLID;
		float foot = textureLod(ground, at / p.side, 0.0).r;
		vec2 d = (at - mid.xy) / wide;
		float r = 1.0 - dot(d, d);
		if (r <= 0.0) continue;
		float h = sqrt(r) * half_.z;
		int z0 = max(int(floor((mid.z - h - foot) / SOLID)), 1), z1 = min(int(floor((mid.z + h - foot) / SOLID)), 31);
		ivec2 k = ivec2(mod(vec2(x, y), vec2(most)));
		for (int z = z0; z <= z1; z++) imageStore(solid, ivec3(k, z), uvec4(uint(FOLIAGE)));
	}
}
