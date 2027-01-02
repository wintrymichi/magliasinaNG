#[compute]
#version 450
// The traced light, last step: for every pixel, with its distance, by which the surfaces know whether it is theirs (shaders/light_field.gdshaderinc).
#include "rt_frame.glslinc"                // frame 2: the import does not see that an included file has changed, this number has to

layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0, rgba16f) uniform writeonly image2D result;
layout(set = 0, binding = 1) uniform sampler2D from;
layout(set = 0, binding = 2) uniform sampler2D place;
layout(set = 0, binding = 3) uniform sampler2D depth_tex;
layout(set = 0, binding = 5) uniform sampler2D normal_tex;

void main() {
	ivec2 px = ivec2(gl_GlobalInvocationID.xy);
	if (any(greaterThanEqual(px, f.size.xy))) return;
	float d = texelFetch(depth_tex, px, 0).r;
	float away = -view_at(px, d).z;
	if (d <= 0.0 || away > f.fill2.x) {
		imageStore(result, px, vec4(0.0));
		return;
	}
	vec3 n = normalize(mat3(f.world_from_view) * (texelFetch(normal_tex, px, 0).xyz * 2.0 - 1.0));
	ivec2 many = textureSize(from, 0), k = px / f.size.z;
	vec2 w = vec2(px) / float(f.size.z) - vec2(k);
	vec3 sum = vec3(0.0);
	float all = 0.0;
	for (int i = 0; i < (f.size.z == 1 ? 1 : 4); i++) {
		ivec2 o = min(k + ivec2(i & 1, i >> 1), many - 1);
		vec4 q = texelFetch(place, o, 0);
		if (q.w <= 0.0) continue;
		float part = ((i & 1) == 1 ? w.x : 1.0 - w.x) * ((i >> 1) == 1 ? w.y : 1.0 - w.y) + 0.01;
		part *= exp(-abs(q.w - away) / (away * 0.02 + 0.02)) * (pow(max(dot(q.xyz, n), 0.0), 8.0) + 0.01) + 1e-6;
		sum += texelFetch(from, o, 0).rgb * part;
		all += part;
	}
	imageStore(result, px, all > 0.0 ? vec4(sum / all, away) : vec4(0.0));
}
