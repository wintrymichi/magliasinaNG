#[compute]
#version 460
#extension GL_EXT_ray_query : require
// Ray traced reflections (world/ray_tracing.gd). Runs after the sky, before the engine adds its separate picture of the
// reflections (`specular`). There every smooth surface mirrors only the sky; where a ray meets a house, a road or a tree,
// that light is exchanged for the light of what was met. How strongly a surface mirrors stays the engine's own work.

layout(local_size_x = 8, local_size_y = 8) in;

layout(set = 0, binding = 0, rgba16f) uniform image2D specular;
layout(set = 0, binding = 1) uniform sampler2D depth_tex;
layout(set = 0, binding = 2) uniform sampler2D normal_tex;
layout(set = 0, binding = 5) uniform sampler2D sky;

#include "rt_world.glslinc"

// as RenderingServer.environment_bake_panorama lays it out: north at the left edge, then west
vec2 panorama(vec3 d) {
	return vec2(atan(-d.x, -d.z) / 6.2831853, acos(clamp(d.y, -1.0, 1.0)) / 3.1415927);
}


void main() {
	ivec2 px = ivec2(gl_GlobalInvocationID.xy);
	if (any(greaterThanEqual(px, f.size.xy))) return;
	float d = texelFetch(depth_tex, px, 0).r;
	if (d <= 0.0) return;
	vec4 nr = texelFetch(normal_tex, px, 0);
	float rough = nr.a > 0.5 ? 1.0 - nr.a : nr.a;
	rough /= 127.0 / 255.0;
	if (rough > 0.42) return;
	vec4 spec = imageLoad(specular, px);
	if (max(spec.r, max(spec.g, spec.b)) < 1e-4) return;
	vec2 uv = (vec2(px) + 0.5) / vec2(f.size.xy);
	vec4 p = f.view_from_clip * vec4(uv * 2.0 - 1.0, d, 1.0);
	vec3 at = p.xyz / p.w;
	vec3 n = normalize(nr.xyz * 2.0 - 1.0);
	vec3 r = reflect(normalize(at), n);
	float far = length(at);
	vec3 from = (f.world_from_view * vec4(at + n * (0.02 + far * 0.002), 1.0)).xyz;
	vec3 dir = normalize(mat3(f.world_from_view) * r);

	rayQueryEXT q;
	rayQueryInitializeEXT(q, world, gl_RayFlagsNoneEXT, 0xFF, from, 0.03, dir, f.sun_dir.w);
	RUN_RAY(q)
	if (rayQueryGetIntersectionTypeEXT(q, true) != gl_RayQueryCommittedIntersectionTriangleEXT) return;
	float t = rayQueryGetIntersectionTEXT(q, true);
	Surface s = surfaces[rayQueryGetIntersectionInstanceCustomIndexEXT(q, true) + rayQueryGetIntersectionGeometryIndexEXT(q, true)];
	uint prim = rayQueryGetIntersectionPrimitiveIndexEXT(q, true);
	mat4x3 m = rayQueryGetIntersectionObjectToWorldEXT(q, true);
	vec3 a = position(s, index_at(s, prim * 3u)), b = position(s, index_at(s, prim * 3u + 1u)), c = position(s, index_at(s, prim * 3u + 2u));
	vec3 normal = normalize(mat3(m) * cross(b - a, c - a));
	if (dot(normal, dir) > 0.0) normal = -normal;
	vec2 bary = rayQueryGetIntersectionBarycentricsEXT(q, true);
	vec3 local = a + (b - a) * bary.x + (c - a) * bary.y;
	vec3 albedo = look(s, prim, bary, local).rgb;

	float facing = max(dot(normal, f.sun_dir.xyz), 0.0);
	if (facing > 0.0 && f.sun.w > 0.5) {
		rayQueryEXT sh;
		rayQueryInitializeEXT(sh, world, gl_RayFlagsTerminateOnFirstHitEXT | gl_RayFlagsOpaqueEXT, 0xFF,
				from + dir * t + normal * 0.05, 0.02, f.sun_dir.xyz, 200.0);
		while (rayQueryProceedEXT(sh)) {}
		if (rayQueryGetIntersectionTypeEXT(sh, true) != gl_RayQueryCommittedIntersectionNoneEXT) facing = 0.0;
	}
	vec3 light = albedo * (f.sun.rgb * facing + mix(f.down_light.rgb, f.up_light.rgb, normal.y * 0.5 + 0.5));
	if ((s.flags & 8u) != 0u && f.down_light.w > 0.5) light += vec3(1.0, 0.5, 0.15) * smoothstep(0.12, 0.03, max(albedo.r, albedo.b)) * 0.5;
	light = mix(f.fog.rgb, light, exp(-(t + far) * f.fog.w));

	vec3 was = max(textureLod(sky, panorama(dir), 0.0).rgb, vec3(1e-3));
	vec3 now = spec.rgb * min(light / was, vec3(30.0));
	// rough surfaces would need many rays: they go over to the engine's soft reflection
	float sure = smoothstep(0.42, 0.18, rough) * smoothstep(f.sun_dir.w, f.sun_dir.w * 0.75, t);
	imageStore(specular, px, vec4(mix(spec.rgb, now, sure), spec.a));
}
