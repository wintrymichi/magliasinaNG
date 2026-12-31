#[compute]
#version 450
// Puts a finished picture back into the engine's own one. A copy command would do, but with anti-aliasing off or FXAA the engine's
// picture does not allow one.
layout(local_size_x = 8, local_size_y = 8, local_size_z = 1) in;
layout(rgba16f, set = 0, binding = 0) uniform restrict readonly image2D from_;
layout(rgba16f, set = 0, binding = 1) uniform restrict writeonly image2D to_;

void main() {
	ivec2 p = ivec2(gl_GlobalInvocationID.xy);
	if (all(lessThan(p, imageSize(to_)))) imageStore(to_, p, imageLoad(from_, p));
}
