#[compute]
#version 460
#extension GL_EXT_ray_query : require
// Ray traced ambient occlusion (world/occlusion_effect.gd), first half: how much of the sky's light round every second
// pixel is kept away by what stands within `reach` metres, also by what the picture does not show.

layout(local_size_x = 8, local_size_y = 8) in;

layout(set = 0, binding = 0, rg16f) uniform writeonly image2D result;      // open part, distance
layout(set = 0, binding = 1) uniform sampler2D depth_tex;
layout(set = 0, binding = 2) uniform sampler2D normal_tex;

#include "rt_world.glslinc"

layout(push_constant, std430) uniform Push {
	int rays;
	float reach;
	float far;           // no rays beyond
	float strength;
} p;

void main() {
	ivec2 cell = ivec2(gl_GlobalInvocationID.xy);
	ivec2 px = min(cell * 2, f.size.xy - 1);
	if (any(greaterThanEqual(cell, imageSize(result)))) return;
	float d = texelFetch(depth_tex, px, 0).r;
	if (d <= 0.0) {
		imageStore(result, cell, vec4(1.0, 1e5, 0.0, 0.0));
		return;
	}
	vec2 uv = (vec2(px) + 0.5) / vec2(f.size.xy);
	vec4 v = f.view_from_clip * vec4(uv * 2.0 - 1.0, d, 1.0);
	vec3 at = v.xyz / v.w;
	float dist = length(at);
	if (dist > p.far) {
		imageStore(result, cell, vec4(1.0, dist, 0.0, 0.0));
		return;
	}
	vec3 nv = normalize(texelFetch(normal_tex, px, 0).xyz * 2.0 - 1.0);
	vec3 n = normalize(mat3(f.world_from_view) * nv);
	vec3 from = (f.world_from_view * vec4(at + nv * (0.03 + dist * 0.003), 1.0)).xyz;
	vec3 t1 = normalize(cross(abs(n.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0), n));
	vec3 t2 = cross(n, t1);
	// 16 neighbours share out the directions; the second half averages them again
	int turn = (cell.x & 3) * 4 + (cell.y & 3);
	turn = (turn * 7) & 15;
	int all = p.rays * 16;
	float shut = 0.0;
	for (int i = 0; i < p.rays; i++) {
		float k = float(i * 16 + turn) + 0.5;
		float r2 = k / float(all);
		float phi = k * 2.3999632;
		vec3 dir = normalize(t1 * (cos(phi) * sqrt(r2)) + t2 * (sin(phi) * sqrt(r2)) + n * sqrt(1.0 - r2));
		rayQueryEXT q;
		rayQueryInitializeEXT(q, world, gl_RayFlagsNoneEXT, 0xFF, from, 0.02, dir, p.reach);
		RUN_RAY(q)
		if (rayQueryGetIntersectionTypeEXT(q, true) == gl_RayQueryCommittedIntersectionTriangleEXT) {
			// the ground's grid is coarse and may lie above the true one: from below it is not there. (Not with the
			// ray's cull flag: Mesa's software driver then culled the houses too, whose instances forbid it.)
			Surface s = surfaces[rayQueryGetIntersectionInstanceCustomIndexEXT(q, true) + rayQueryGetIntersectionGeometryIndexEXT(q, true)];
			float there = 1.0;
			if ((s.flags & 4u) != 0u) {
				uint prim = rayQueryGetIntersectionPrimitiveIndexEXT(q, true) * 3u;
				vec3 a = position(s, index_at(s, prim));
				if (dot(cross(position(s, index_at(s, prim + 1u)) - a, position(s, index_at(s, prim + 2u)) - a), dir) > 0.0) there = 0.0;
			}
			float near = 1.0 - rayQueryGetIntersectionTEXT(q, true) / p.reach;
			shut += there * near * (2.0 - near);
		}
	}
	// never black: leaves and walls also throw light at each other
	float open = mix(0.2, 1.0, pow(1.0 - shut / float(p.rays), p.strength));
	imageStore(result, cell, vec4(mix(open, 1.0, smoothstep(p.far * 0.8, p.far, dist)), dist, 0.0, 0.0));
}
