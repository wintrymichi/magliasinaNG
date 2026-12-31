#[compute]
#version 450
// Ray traced ambient occlusion, second half: from the half size picture with 16 different sets of rays to a smooth one of
// full size, without mixing a wall with what is behind it.

layout(local_size_x = 8, local_size_y = 8) in;

layout(set = 0, binding = 0, r8) uniform writeonly image2D result;
layout(set = 0, binding = 1) uniform sampler2D depth_tex;
layout(set = 0, binding = 2) uniform sampler2D normal_tex;
layout(set = 0, binding = 3) uniform sampler2D rough;
layout(push_constant, std430) uniform Push {
	mat4 view_from_clip;
} p;

vec3 place(ivec2 px, ivec2 size, float d) {
	vec2 uv = (vec2(px) + 0.5) / vec2(size);
	vec4 v = p.view_from_clip * vec4(uv * 2.0 - 1.0, d, 1.0);
	return v.xyz / v.w;
}

void main() {
	ivec2 px = ivec2(gl_GlobalInvocationID.xy);
	ivec2 size = imageSize(result);
	if (any(greaterThanEqual(px, size))) return;
	float d = texelFetch(depth_tex, px, 0).r;
	if (d <= 0.0) {
		imageStore(result, px, vec4(1.0));
		return;
	}
	vec3 at = place(px, size, d);
	vec3 n = normalize(texelFetch(normal_tex, px, 0).xyz * 2.0 - 1.0);
	float dist = length(at);
	ivec2 last = textureSize(rough, 0) - 1;
	vec2 middle = vec2(px) * 0.5;
	ivec2 c = ivec2(middle);
	float sum = 0.0, weight = 0.0;
	for (int y = -2; y <= 3; y++) {
		for (int x = -2; x <= 3; x++) {
			ivec2 q = clamp(c + ivec2(x, y), ivec2(0), last);
			vec2 o = texelFetch(rough, q, 0).rg;
			vec2 away = max(vec2(0.0), 2.5 - abs(vec2(q) - middle));
			vec2 uv = (vec2(q * 2) + 0.5) / vec2(size);
			vec4 v = p.view_from_clip * vec4(uv * 2.0 - 1.0, 0.5, 1.0);
			vec3 there = normalize(v.xyz / v.w) * o.g;
			float off = abs(dot(there - at, n));                       // from this pixel's plane
			float w = min(away.x, 1.0) * min(away.y, 1.0) * exp(-off * 12.0 / (0.3 + dist * 0.04)) + 1e-5;
			sum += o.r * w;
			weight += w;
		}
	}
	imageStore(result, px, vec4(sum / weight));
}
