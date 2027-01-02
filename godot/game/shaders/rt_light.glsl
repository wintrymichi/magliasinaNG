#[compute]
#version 450
// The light that is thrown about, by rays (world/ray_light.gd), step 1: from every pixel (or every second one) a path into the map. What it meets is lit by the sun, a
// lamp and the sky; with `bounces` > 1 it goes on from there. The sun on the pixel itself stays the engine's work.
// trace 3: see rt_light_mix.glsl
#include "rt_trace.glslinc"
// frame 3: the import does not see that an included file has changed, this number has to
#include "rt_frame.glslinc"

layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0, rgba16f) uniform writeonly image2D result;            // light, metres to what was met first
layout(set = 0, binding = 1) uniform sampler2D depth_tex;
layout(set = 0, binding = 2) uniform sampler2D normal_tex;
layout(set = 0, binding = 3) uniform sampler2D sky_tex;
layout(set = 0, binding = 5, std430) restrict readonly buffer Lamps { vec4 lamps[]; };     // place, reach; colour, -

uint seed;

float random() {
	seed = seed * 747796405u + 2891336453u;
	uint w = ((seed >> ((seed >> 28) + 4u)) ^ seed) * 277803737u;
	return float((w >> 22) ^ w) * (1.0 / 4294967296.0);
}

vec3 sky(vec3 d) {
	vec2 uv = vec2(atan(-d.x, -d.z) / 6.2831853, acos(clamp(d.y, -1.0, 1.0)) / 3.1415927);
	vec3 c = min(textureLod(sky_tex, uv, 0.0).rgb, f.sun.w);       // without the sun's disc, whose light the engine gives
	c = f.fill.rgb * 0.5 + c * f.fill.w * f.tint.rgb;
	return d.y > 0.0 ? c : mix(c, f.down.rgb, smoothstep(0.0, -0.12, d.y));
}

mat3 about(vec3 n) {
	float s = n.z >= 0.0 ? 1.0 : -1.0, a = -1.0 / (s + n.z), b = n.x * n.y * a;
	return mat3(vec3(1.0 + s * n.x * n.x * a, s * b, -s * n.x), vec3(b, s + n.y * n.y * a, -n.y), n);
}

vec3 around(vec3 n, vec2 u) {
	float r = sqrt(u.x), phi = 6.2831853 * u.y;
	return about(n) * vec3(r * cos(phi), r * sin(phi), sqrt(max(1.0 - u.x, 0.0)));
}

// What the sun and one lamp, chosen by chance, give a place.
vec3 lit(vec3 at, vec3 n) {
	vec3 sum = vec3(0.0);
	vec3 to = about(f.sun_dir.xyz) * vec3((vec2(random(), random()) - 0.5) * 0.02, 1.0);
	float facing = dot(n, to);
	if (facing > 0.0 && max(f.sun.r, max(f.sun.g, f.sun.b)) > 0.001 && trace(at, to, 400.0, true).tri == NONE) sum += f.sun.rgb * facing;
	int many = f.opts.z;
	if (many > 0) {
		// each has a chance by what it could give here
		float all = 0.0;
		int which = -1;
		for (int i = 0; i < many; i++) {
			vec3 v = lamps[i * 2].xyz - at;
			float d2 = dot(v, v), reach = lamps[i * 2].w;
			if (d2 > reach * reach || dot(v, n) <= 0.0) continue;
			float w = 1.0 / (d2 + 1.0);
			all += w;
			if (random() * all < w) which = i;
		}
		if (which >= 0) {
			vec3 v = lamps[which * 2].xyz - at;
			float d = length(v), reach = lamps[which * 2].w, chance = 1.0 / (d * d + 1.0) / all;
			v /= d;
			float fall = max(1.0 - pow(d / reach, 4.0), 0.0);
			if (trace(at, v, d - 0.4, true).tri == NONE) sum += lamps[which * 2 + 1].rgb * max(dot(n, v), 0.0) * fall * fall / (d + 1.0) / chance;
		}
	}
	return sum;
}

void main() {
	ivec2 cell = ivec2(gl_GlobalInvocationID.xy);
	if (f.opts.y == 1) cell.x = cell.x * 2 + ((cell.y + f.size.w) & 1);          // every other one, the rest in the next picture
	if (any(greaterThanEqual(cell, imageSize(result)))) return;
	ivec2 px = min(cell * f.size.z, f.size.xy - 1);
	float d = texelFetch(depth_tex, px, 0).r;
	vec3 view = view_at(px, d);
	if (d <= 0.0 || -view.z > f.fill2.x) {
		imageStore(result, cell, vec4(0.0, 0.0, 0.0, -1.0));
		return;
	}
	vec3 n = normalize(mat3(f.world_from_view) * (texelFetch(normal_tex, px, 0).xyz * 2.0 - 1.0));
	vec3 at = (f.world_from_view * vec4(view, 1.0)).xyz;
	vec3 to_eye = normalize(f.world_from_view[3].xyz - at);
	float off = 0.02 - view.z * 0.002;
	at += n * off + to_eye * off;
	seed = uint(cell.x) * 1973u + uint(cell.y) * 9277u + uint(f.size.w) * 26699u | 1u;
	random();
	// the first direction: even over the picture and over the frames, which the later steps mix
	vec2 u = fract(vec2(fract(52.9829189 * fract(dot(vec2(cell), vec2(0.06711056, 0.00583715)))), fract(52.9829189 * fract(dot(vec2(cell) + 47.0, vec2(0.00583715, 0.06711056)))))
			+ float(f.size.w % 4096) * vec2(0.7548776662, 0.5698402910));
	// half of the one colour is everywhere: at night it is what the eye makes of the dark (by day it is 0), and under a roof was nothing but black
	vec3 sum = f.fill.rgb * 0.5, keep = vec3(1.0), dir = around(n, u);
	float first = f.sun_dir.w;
	for (int b = 0; b < f.opts.x; b++) {
		Hit h = trace(at, dir, f.sun_dir.w, false);
		if (h.tri == NONE) {
			sum += keep * sky(dir);
			break;
		}
		if (b == 0) first = h.t;
		vec3 colour, hn;
		float glow;
		look(h, dir, hn, colour, glow);
		colour = min(colour, 0.9);
		at += dir * h.t + hn * 0.02;
		vec3 here = lit(at, hn);
		if (glow > 0.0 && f.opts.w > 0) here += vec3(1.0, 0.5, 0.15) * glow * 0.5 / max(colour, 0.02);
		// the last place also gets what comes from everywhere, as far as one can tell without more rays
		if (b == f.opts.x - 1) here += mix(f.down.rgb, f.up.rgb, hn.y * 0.5 + 0.5) * 0.6;
		keep *= colour;
		sum += keep * here * f.up.w;
		dir = around(hn, vec2(random(), random()));
		if (b > 1) {
			float go = clamp(max(keep.r, max(keep.g, keep.b)) * 1.5, 0.05, 1.0);
			if (random() > go) break;
			keep /= go;
		}
	}
	float l = max(sum.r, max(sum.g, sum.b));
	sum *= min(1.0, f.fill2.y / max(l, 1e-4));           // a single very bright path would leave a spot for a second
	imageStore(result, cell, vec4(sum, first));
}
