#[compute]
#version 450
// The light grid, step 1: a tile's ground (mean height of each 3 m, its colour), and nothing standing on it yet.
#include "light_field.glslinc"

layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0, r32f) uniform writeonly image2D ground;
layout(set = 0, binding = 1, rgba8) uniform writeonly image2D floor_tone;
layout(set = 0, binding = 2, r8ui) uniform writeonly uimage3D solid;
layout(set = 0, binding = 3, rgba8) uniform writeonly image3D light_c;
layout(set = 0, binding = 4, std430) restrict readonly buffer Heights { float h[]; };       // 257 x 257, rows from the south
layout(set = 0, binding = 5, std430) restrict readonly buffer Layers { uint l[]; };         // 258 x 258 bytes, a border of one
layout(set = 0, binding = 6, std430) restrict readonly buffer Tones { vec4 tone[]; };       // of each layer, linear
layout(push_constant) uniform P { ivec2 slot; ivec2 pad; } p;

void main() {
	ivec2 c = ivec2(gl_GlobalInvocationID.xy);
	float sum = 0.0;
	vec3 col = vec3(0.0);
	for (int y = 0; y < 2; y++) for (int x = 0; x < 2; x++) {
		ivec2 s = c * 2 + ivec2(x, y);
		int i = s.y * 257 + s.x;
		sum += h[i] + h[i + 1] + h[i + 257] + h[i + 258];
		int k = (s.y + 1) * 258 + s.x + 1;
		uint lay = (l[k >> 2] >> ((k & 3) * 8)) & 255u;
		col += lay < 32u ? tone[lay].rgb : vec3(0.05);
	}
	ivec2 at = p.slot * 128 + c;
	imageStore(ground, at, vec4(sum / 16.0));
	imageStore(floor_tone, at, vec4(sqrt(col / 4.0), 1.0));
	for (int z = 0; z < 32; z++) for (int y = 0; y < 2; y++) for (int x = 0; x < 2; x++)
		imageStore(solid, ivec3(at * 2 + ivec2(x, y), z), uvec4(0u));
	for (int z = 0; z < LAYERS; z++) imageStore(light_c, ivec3(at, z), vec4(0.0));
}
