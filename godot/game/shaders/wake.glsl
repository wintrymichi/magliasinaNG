#[compute]
#version 450
// The waves that a boat makes (boat/boat_wake.gd): a square of water round it, one step of 1/60 s. Two passes:
// 0: the height times g, plus the boat's weight on the water, as one number a cell;
// 1: that number folded with the kernel of deep water (Tessendorf's iWave) pushes the surface, so long waves run faster than
//    short ones, and a boat that moves gets its fan of waves by itself. And the foam: made at the stern and the chines, it stays and fades.
layout(local_size_x = 8, local_size_y = 8) in;

layout(set = 0, binding = 0, rgba16f) uniform readonly image2D old_state;      // height, height before, foam, white water under the surface
layout(set = 0, binding = 1, rgba16f) uniform writeonly image2D new_state;
layout(set = 0, binding = 2, r32f) uniform image2D push_map;
layout(set = 0, binding = 3, rgba16f) uniform writeonly image2D picture;        // slope x, slope z, height, foam: what the water's shader reads
layout(set = 0, binding = 4, std430) readonly buffer Kernel { float k[]; } kernel;
layout(push_constant, std430) uniform Params {
	vec4 boat;             // middle of its weight on the water (cells), its heading (unit vector)
	vec4 press;            // half length, half width (cells), depth in the middle (m), foam along the sides
	vec4 stern;            // the propeller's water: from, to (cells)
	vec4 more;             // foam at the stern, its half width (cells), slam foam, metres a cell
	ivec4 shift;           // by how many cells the square moved; z: pass, w: cells a side
	vec4 time;             // dt, damping, life of the foam (s), seconds to fill its white water
} p;

const int R = 6;

vec4 was(ivec2 c) {
	c += p.shift.xy;
	return any(lessThan(c, ivec2(0))) || any(greaterThanEqual(c, ivec2(p.shift.w))) ? vec4(0.0) : imageLoad(old_state, c);
}

// the numbers that a group of 8 x 8 cells folds, read once for all of them: 6 reads a cell instead of 169
const int WIDE = 8 + 2 * R;
shared float near_push[WIDE * WIDE];

// from a point to a line
vec2 along(vec2 q, vec2 a, vec2 b) {
	vec2 d = b - a;
	float t = clamp(dot(q - a, d) / max(dot(d, d), 1e-4), 0.0, 1.0);
	return vec2(distance(q, a + d * t), t);
}

void main() {
	ivec2 c = ivec2(gl_GlobalInvocationID.xy);
	ivec2 in_group = ivec2(gl_LocalInvocationID.xy);
	if (p.shift.z == 1) {
		ivec2 first = ivec2(gl_WorkGroupID.xy) * 8 - R;
		for (int k = int(gl_LocalInvocationIndex); k < WIDE * WIDE; k += 64)
			near_push[k] = imageLoad(push_map, clamp(first + ivec2(k % WIDE, k / WIDE), ivec2(0), ivec2(p.shift.w - 1))).r;
		memoryBarrierShared();
		barrier();
	}
	if (any(greaterThanEqual(c, ivec2(p.shift.w)))) return;
	vec2 q = vec2(c) + 0.5 - p.boat.xy;
	vec2 own = vec2(dot(q, vec2(-p.boat.w, p.boat.z)), dot(q, p.boat.zw));      // aside, forwards
	vec2 e = own / max(p.press.yx, vec2(0.5));
	if (p.shift.z == 0) {
		float d = clamp(1.0 - dot(e, e), 0.0, 1.0);
		imageStore(push_map, c, vec4(9.81 * (was(c).r + p.press.z * d * (2.0 - d)), 0, 0, 0));
		return;
	}
	float sum = 0.0;
	for (int j = -R; j <= R; j++)
		for (int i = -R; i <= R; i++)
			sum += kernel.k[(j + R) * (2 * R + 1) + i + R] * near_push[(in_group.y + j + R) * WIDE + in_group.x + i + R];
	vec4 s = was(c);
	float dt = p.time.x, a = p.time.y;
	float h = (s.r * (2.0 - a * dt) - s.g - sum / p.more.w * dt * dt) / (1.0 + a * dt);
	// nothing comes back from the edge of the square
	vec2 rim = min(vec2(c), vec2(p.shift.w - 1 - c));
	float keep = smoothstep(0.0, 22.0, min(rim.x, rim.y));
	h *= mix(0.90, 1.0, keep);
	h = clamp(h, -1.2, 1.2);

	float foam = s.b * exp(-dt / p.time.z) ;
	float milk = s.a * exp(-dt / (p.time.z * 0.55));
	vec2 near = along(vec2(c) + 0.5, p.stern.xy, p.stern.zw);
	float wash = smoothstep(1.0, 0.25, near.x / max(p.more.y, 0.6)) * p.more.x;
	foam = max(foam, wash);
	milk = max(milk, wash);
	// where the sides throw the water off: a rim round the weight, behind its front
	float ring = exp(-pow((length(e) - 1.05) / 0.22, 2.0)) * smoothstep(0.9, 0.2, e.y) * smoothstep(-1.5, -0.9, e.y);
	foam = max(foam, ring * p.press.w);
	foam = max(foam, p.more.z * exp(-dot(e, e) * 0.5));
	// a wave that is too steep breaks
	float gx = (was(c + ivec2(1, 0)).r - was(c - ivec2(1, 0)).r) / (2.0 * p.more.w);
	float gz = (was(c + ivec2(0, 1)).r - was(c - ivec2(0, 1)).r) / (2.0 * p.more.w);
	float steep = length(vec2(gx, gz));
	foam = max(foam, smoothstep(0.34, 0.62, steep) * 0.8);
	// it spreads a little
	foam = mix(foam, 0.25 * (was(c + ivec2(1, 0)).b + was(c - ivec2(1, 0)).b + was(c + ivec2(0, 1)).b + was(c - ivec2(0, 1)).b), 0.035);
	imageStore(new_state, c, vec4(h, s.r, foam * keep, milk * keep));
	imageStore(picture, c, vec4(gx, gz, h, foam * keep));
}
