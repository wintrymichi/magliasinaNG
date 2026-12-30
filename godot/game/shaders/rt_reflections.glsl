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
layout(set = 0, binding = 3) uniform accelerationStructureEXT world;
layout(set = 0, binding = 4) uniform sampler2DArray pictures;
layout(set = 0, binding = 5) uniform sampler2D sky;
layout(set = 0, binding = 6, std430) readonly buffer Positions { float positions[]; };
layout(set = 0, binding = 7, std430) readonly buffer Attributes { uint attributes[]; };
layout(set = 0, binding = 8, std430) readonly buffer Indices16 { uint indices16[]; };
layout(set = 0, binding = 9, std430) readonly buffer Indices32 { uint indices32[]; };

struct Surface {
	uint first_vertex;   // in positions
	uint first_word;     // words: first of the surface in attributes
	uint stride;         // words a vertex
	uint uv;             // words: place of the UV in a vertex, 255 = none
	uint first_index;
	uint flags;          // 1: 32 bit indices, 2: colour in the vertices, 4: ground (layer in the colour), 8: lit at night, 16: has UV
	uint picture;        // layer of `pictures`, 65535 = none
	float cutoff;        // 0: not see-through
	vec4 tint;           // linear
	vec4 uv_scale;
};
layout(set = 0, binding = 10, std430) readonly buffer Surfaces { Surface surfaces[]; };

layout(set = 0, binding = 11, std140) uniform Frame {
	mat4 view_from_clip;
	mat4 world_from_view;
	vec4 sun_dir;        // w: longest ray
	vec4 sun;            // light on a surface that faces it; w: 1 = trace its shadow
	vec4 up_light;       // ambient from above
	vec4 down_light;     // and from below; w: street lamps on
	vec4 fog;            // colour, w: density
	ivec4 size;          // z: first layer of the ground's pictures
	vec4 repeats[8];     // of the ground's pictures in a tile, 32 numbers
} f;

vec3 position(Surface s, uint v) {
	uint i = (s.first_vertex + v) * 3u;
	return vec3(positions[i], positions[i + 1u], positions[i + 2u]);
}

uint index_at(Surface s, uint i) {
	i += s.first_index;
	if ((s.flags & 1u) != 0u) return indices32[i];
	return (indices16[i >> 1] >> ((i & 1u) * 16u)) & 0xFFFFu;
}

vec2 uv_of(Surface s, uint v) {
	uint i = s.first_word + v * s.stride + s.uv;
	return vec2(uintBitsToFloat(attributes[i]), uintBitsToFloat(attributes[i + 1u])) * s.uv_scale.xy;
}

vec4 colour_of(Surface s, uint v) {
	return unpackUnorm4x8(attributes[s.first_word + v * s.stride]);
}

vec3 linear(vec3 c) {
	return mix(pow((c + 0.055) / 1.055, vec3(2.4)), c / 12.92, lessThan(c, vec3(0.04045)));
}

vec4 look(Surface s, uint prim, vec2 bary, vec3 local) {
	uvec3 v = uvec3(index_at(s, prim * 3u), index_at(s, prim * 3u + 1u), index_at(s, prim * 3u + 2u));
	vec3 w = vec3(1.0 - bary.x - bary.y, bary);
	vec4 c = s.tint;
	if ((s.flags & 4u) != 0u) {
		int l = int(colour_of(s, v.x).r * 255.0 + 0.5);
		float r = f.repeats[l >> 2][l & 3];
		vec3 t = textureLod(pictures, vec3(local.xz / 384.0 * r, float(f.size.z + l)), 0.0).rgb;
		return vec4(t * t, 1.0);
	}
	if ((s.flags & 2u) != 0u) c.rgb *= linear(colour_of(s, v.x).rgb * w.x + colour_of(s, v.y).rgb * w.y + colour_of(s, v.z).rgb * w.z);
	if (s.picture != 65535u && (s.flags & 16u) != 0u) {
		vec2 uv = uv_of(s, v.x) * w.x + uv_of(s, v.y) * w.y + uv_of(s, v.z) * w.z;
		vec4 t = textureLod(pictures, vec3(uv, float(s.picture)), 0.0);
		c *= vec4(t.rgb * t.rgb, t.a);
	}
	return c;
}

vec2 panorama(vec3 d) {
	return vec2(atan(d.x, -d.z) / 6.2831853 + 0.5, acos(clamp(d.y, -1.0, 1.0)) / 3.1415927);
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
	vec4 p = f.view_from_clip * vec4(uv.x * 2.0 - 1.0, 1.0 - 2.0 * uv.y, 1.0 - 2.0 * d, 1.0);
	vec3 at = p.xyz / p.w;
	vec3 n = normalize(nr.xyz * 2.0 - 1.0);
	vec3 r = reflect(normalize(at), n);
	float far = length(at);
	vec3 from = (f.world_from_view * vec4(at + n * (0.02 + far * 0.002), 1.0)).xyz;
	vec3 dir = normalize(mat3(f.world_from_view) * r);

	rayQueryEXT q;
	rayQueryInitializeEXT(q, world, gl_RayFlagsNoneEXT, 0xFF, from, 0.03, dir, f.sun_dir.w);
	while (rayQueryProceedEXT(q)) {
		if (rayQueryGetIntersectionTypeEXT(q, false) == gl_RayQueryCandidateIntersectionTriangleEXT) {
			Surface s = surfaces[rayQueryGetIntersectionInstanceCustomIndexEXT(q, false) + rayQueryGetIntersectionGeometryIndexEXT(q, false)];
			if (look(s, rayQueryGetIntersectionPrimitiveIndexEXT(q, false), rayQueryGetIntersectionBarycentricsEXT(q, false), vec3(0.0)).a >= s.cutoff)
				rayQueryConfirmIntersectionEXT(q);
		}
	}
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
