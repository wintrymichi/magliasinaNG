#[compute]
#version 450
// Copies a texture, small, into a layer of the pictures that the ray traced reflections use. Square roots of the linear
// colours are kept: eight bits are enough for them.
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D from;
layout(set = 0, binding = 1, rgba8) uniform writeonly image2DArray to;
layout(push_constant, std430) uniform Push { int layer; int side; float lod; int pad; } p;

void main() {
	ivec2 px = ivec2(gl_GlobalInvocationID.xy);
	vec4 c = textureLod(from, (vec2(px) + 0.5) / float(p.side), p.lod);
	imageStore(to, ivec3(px, p.layer), vec4(sqrt(clamp(c.rgb, 0.0, 1.0)), c.a));
}
