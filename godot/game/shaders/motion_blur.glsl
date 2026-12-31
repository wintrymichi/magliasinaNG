#[compute]
#version 450
// Motion blur (world/film.gd): every pixel is mixed with those along the way it made on the screen while the shutter was
// open. The way comes from the depth and the camera's last place, so what stands in the world is blurred by the drive; the
// player's own car moves with the camera and stays sharp.

layout(local_size_x = 8, local_size_y = 8) in;

layout(set = 0, binding = 0) uniform sampler2D colour;
layout(set = 0, binding = 1) uniform sampler2D depth_tex;
layout(set = 0, binding = 2, rgba16f) uniform writeonly image2D result;
layout(set = 0, binding = 3, std140) uniform Frame {
	mat4 view_from_clip;
	mat4 car_from_view;
	mat4 clip_then;          // clip space of the last frame from the view space of now
	vec4 car_half;           // half the size of the car; w: shutter time / frame time
	vec4 more;               // longest way, in parts of the picture's height
	vec4 wheels[4];          // middle in the car's box, radius
} f;

float away(vec2 uv, float d) {
	vec4 v = f.view_from_clip * vec4(uv * 2.0 - 1.0, max(d, 1e-7), 1.0);
	return -v.z / v.w;
}

bool own_car(vec3 at) {
	vec3 p = (f.car_from_view * vec4(at, 1.0)).xyz;
	if (all(lessThan(abs(p), f.car_half.xyz))) return true;
	// the box ends at the sills: below are only the wheels, and the road or the grass between them is blurred
	for (int i = 0; i < 4; i++) {
		vec3 d = p - f.wheels[i].xyz;
		if (abs(d.x) < 0.17 && length(d.yz) < f.wheels[i].w) return true;
	}
	return false;
}

void main() {
	ivec2 px = ivec2(gl_GlobalInvocationID.xy);
	ivec2 size = imageSize(result);
	if (any(greaterThanEqual(px, size))) return;
	vec2 uv = (vec2(px) + 0.5) / vec2(size);
	float d = texelFetch(depth_tex, px, 0).r;
	vec4 v = f.view_from_clip * vec4(uv * 2.0 - 1.0, max(d, 1e-7), 1.0);
	vec3 at = v.xyz / v.w;
	vec4 here = texelFetch(colour, px, 0);
	if (own_car(at)) {
		imageStore(result, px, here);
		return;
	}
	vec4 was = f.clip_then * vec4(at, 1.0);
	vec2 way = was.w > 0.0 ? (was.xy / was.w * 0.5 + 0.5 - uv) * f.car_half.w : vec2(0.0);
	vec2 shape = vec2(float(size.x) / float(size.y), 1.0);
	float len = length(way * shape);
	if (len * float(size.y) < 0.75) {
		imageStore(result, px, here);
		return;
	}
	way *= min(1.0, f.more.x / len);
	float grain = fract(52.9829189 * fract(dot(vec2(px), vec2(0.06711056, 0.00583715)))) - 0.5;
	vec4 sum = here;
	float n = 1.0;
	float dist = -at.z;
	const int TAPS = 10;
	for (int i = 0; i < TAPS; i++) {
		vec2 q = uv + way * ((float(i) + 0.5 + grain) / float(TAPS) - 0.5);
		if (any(lessThan(q, vec2(0.0))) || any(greaterThan(q, vec2(1.0)))) continue;
		float qd = textureLod(depth_tex, q, 0.0).r;
		vec4 qv = f.view_from_clip * vec4(q * 2.0 - 1.0, max(qd, 1e-7), 1.0);
		if (own_car(qv.xyz / qv.w)) continue;             // the sharp car does not smear into the road
		sum += textureLod(colour, q, 0.0);
		n += 1.0;
	}
	imageStore(result, px, sum / n);
}
