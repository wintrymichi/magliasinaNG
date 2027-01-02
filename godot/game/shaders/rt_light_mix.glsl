#[compute]
#version 450
// The traced light, step 2: mixed with that of the pictures before, where they showed the same place.
// frame 3: the import does not see that an included file has changed, this number has to
#include "rt_frame.glslinc"

layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0, rgba32f) uniform writeonly image2D result;            // light, how many pictures are in it
layout(set = 0, binding = 1, rgba16f) uniform writeonly image2D place;             // normal, metres from the eye: what the next picture compares
layout(set = 0, binding = 2) uniform sampler2D depth_tex;
layout(set = 0, binding = 3) uniform sampler2D normal_tex;
layout(set = 0, binding = 5) uniform sampler2D now_tex;
layout(set = 0, binding = 6) uniform sampler2D old_tex;
layout(set = 0, binding = 7) uniform sampler2D old_place;

void main() {
	ivec2 cell = ivec2(gl_GlobalInvocationID.xy), many = imageSize(result);
	if (any(greaterThanEqual(cell, many))) return;
	ivec2 px = min(cell * f.size.z, f.size.xy - 1);
	vec4 now = texelFetch(now_tex, cell, 0);
	float d = texelFetch(depth_tex, px, 0).r;
	bool own = f.opts.y == 0 || ((cell.x + cell.y + f.size.w) & 1) == 0;
	if (d <= 0.0 || -view_at(px, d).z > f.fill2.x) {
		imageStore(result, cell, vec4(0.0));
		imageStore(place, cell, vec4(0.0));
		return;
	}
	vec3 view = view_at(px, d);
	vec3 n = normalize(mat3(f.world_from_view) * (texelFetch(normal_tex, px, 0).xyz * 2.0 - 1.0));
	vec3 at = (f.world_from_view * vec4(view, 1.0)).xyz;
	vec4 old = vec4(0.0);
	float weight = 0.0;
	if (f.fill2.w > 0.5) {
		old = texelFetch(old_tex, cell, 0);
		weight = old.a > 0.0 ? 1.0 : 0.0;
	} else {
		vec4 c = f.old_clip_from_world * vec4(at, 1.0);
		vec2 uv = c.xy / c.w * 0.5 + 0.5;
		if (c.w > 0.0 && all(greaterThan(uv, vec2(0.0))) && all(lessThan(uv, vec2(1.0)))) {
			vec2 q = (uv * vec2(f.size.xy) - 0.5) / float(f.size.z);
			ivec2 k = ivec2(floor(q));
			vec2 w = q - vec2(k);
			for (int i = 0; i < 4; i++) {
				ivec2 o = k + ivec2(i & 1, i >> 1);
				if (any(lessThan(o, ivec2(0))) || any(greaterThanEqual(o, many))) continue;
				vec4 p = texelFetch(old_place, o, 0);
				if (p.w <= 0.0 || abs(p.w - c.w) > 0.04 * c.w + 0.05 || dot(p.xyz, n) < 0.8) continue;
				float part = ((i & 1) == 1 ? w.x : 1.0 - w.x) * ((i >> 1) == 1 ? w.y : 1.0 - w.y);
				old += texelFetch(old_tex, o, 0) * part;
				weight += part;
			}
			if (weight > 0.05) old /= weight; else old = vec4(0.0);
		}
	}
	if (!own && old.a > 0.0) {                          // not its turn
		imageStore(result, cell, old);
		imageStore(place, cell, vec4(n, -view.z));
		return;
	}
	if (!own) {                                         // just come into view: what its neighbours found
		now = vec4(0.0);
		for (int i = 0; i < 4; i++) {
			ivec2 o = clamp(cell + ivec2[](ivec2(1, 0), ivec2(-1, 0), ivec2(0, 1), ivec2(0, -1))[i], ivec2(0), many - 1);
			vec4 q = texelFetch(now_tex, o, 0);
			if (q.a >= 0.0) now += vec4(q.rgb, 1.0);
		}
		now.rgb /= max(now.a, 1.0);
	}
	float count = min(old.a + 1.0, f.fill2.z);
	imageStore(result, cell, vec4(mix(old.rgb, now.rgb, 1.0 / max(count, 1.0)), count));
	imageStore(place, cell, vec4(n, -view.z));
}
