#[compute]
#version 450
// The traced light, step 3, several times with wider steps: neighbours on the same surface are mixed. The more pictures are in it already, the less.
#include "rt_frame.glslinc"                // frame 2: the import does not see that an included file has changed, this number has to

layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0, rgba16f) uniform writeonly image2D result;
layout(set = 0, binding = 1) uniform sampler2D from;
layout(set = 0, binding = 2) uniform sampler2D place;
layout(push_constant) uniform P { int wide; float a, b, c; } p;

void main() {
	ivec2 cell = ivec2(gl_GlobalInvocationID.xy), many = imageSize(result);
	if (any(greaterThanEqual(cell, many))) return;
	vec4 mid = texelFetch(from, cell, 0), at = texelFetch(place, cell, 0);
	if (at.w <= 0.0) {
		imageStore(result, cell, vec4(0.0));
		return;
	}
	float noise = 1.0 / sqrt(max(mid.a, 1.0));           // what is left of it after so many pictures
	float fine = smoothstep(0.05, 0.02, noise);          // a photo that has gathered hundreds needs none of this
	float l = dot(mid.rgb, vec3(0.3, 0.6, 0.1));
	vec3 sum = mid.rgb;
	float all = 1.0;
	// the size of a pixel at that distance, along a surface that is seen at a slant: what depth may differ
	float slope = at.w * 0.02 * float(p.wide);
	for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
		ivec2 o = cell + ivec2(x, y) * p.wide;
		if (x == 0 && y == 0 || any(lessThan(o, ivec2(0))) || any(greaterThanEqual(o, many))) continue;
		vec4 q = texelFetch(place, o, 0);
		if (q.w <= 0.0) continue;
		vec3 c = texelFetch(from, o, 0).rgb;
		float w = x == 0 || y == 0 ? 0.5 : 0.25;
		w *= exp(-abs(q.w - at.w) / (slope + 0.02)) * pow(max(dot(q.xyz, at.xyz), 0.0), 32.0);
		w *= exp(-abs(dot(c, vec3(0.3, 0.6, 0.1)) - l) / (l * noise * 6.0 + 0.002));
		sum += c * w;
		all += w;
	}
	imageStore(result, cell, vec4(mix(sum / all, mid.rgb, fine), mid.a));
}
