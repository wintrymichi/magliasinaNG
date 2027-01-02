#[compute]
#version 450
// Ray traced reflections (world/ray_tracing.gd). Runs after the sky, before the engine adds its separate picture of the
// reflections (`specular`). There every smooth surface mirrors only the sky; where a ray meets a house, a road or a tree,
// that light is exchanged for the light of what was met. How strongly a surface mirrors stays the engine's own work.
// trace 2: see rt_light_mix.glsl
#include "rt_trace.glslinc"

layout(local_size_x = 8, local_size_y = 8) in;

layout(set = 0, binding = 0, rgba16f) uniform image2D specular;
layout(set = 0, binding = 1) uniform sampler2D depth_tex;
layout(set = 0, binding = 2) uniform sampler2D normal_tex;
layout(set = 0, binding = 5) uniform sampler2D sky;
layout(set = 0, binding = 11, std140) uniform Frame {
	mat4 view_from_clip;
	mat4 world_from_view;
	vec4 sun_dir;        // w: longest ray
	vec4 sun;            // light on a surface that faces it; w: 1 = trace its shadow
	vec4 up_light;       // ambient from above
	vec4 down_light;     // and from below; w: street lamps on
	vec4 fog;            // colour, w: density
	ivec4 size;
} f;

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
	vec3 from = (f.world_from_view * vec4(at + n * (0.05 + far * 0.002), 1.0)).xyz;
	vec3 dir = normalize(mat3(f.world_from_view) * r);

	Hit h = trace(from, dir, f.sun_dir.w, false);
	if (h.tri == NONE) return;
	vec3 normal, albedo;
	float glow;
	look(h, dir, normal, albedo, glow);
	float facing = max(dot(normal, f.sun_dir.xyz), 0.0);
	if (facing > 0.0 && f.sun.w > 0.5 && trace(from + dir * h.t + normal * 0.05, f.sun_dir.xyz, 200.0, true).tri != NONE) facing = 0.0;
	vec3 light = albedo * (f.sun.rgb * facing + mix(f.down_light.rgb, f.up_light.rgb, normal.y * 0.5 + 0.5));
	if (f.down_light.w > 0.5) light += vec3(1.0, 0.5, 0.15) * glow * 0.5;
	light = mix(f.fog.rgb, light, exp(-(h.t + far) * f.fog.w));

	vec3 was = max(textureLod(sky, panorama(dir), 0.0).rgb, vec3(1e-3));
	vec3 now = spec.rgb * min(light / was, vec3(30.0));
	// rough surfaces would need many rays: they go over to the engine's soft reflection
	float sure = smoothstep(0.42, 0.18, rough) * smoothstep(f.sun_dir.w, f.sun_dir.w * 0.75, h.t);
	imageStore(specular, px, vec4(mix(spec.rgb, now, sure), spec.a));
}
