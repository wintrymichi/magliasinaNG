#[compute]
#version 450
// The light grid, step 4: every cell looks round with RAYS rays. What goes up and out sees the sky; what hits something brings the
// light that thing throws back, of the sun and, from the rounds before, of everything else. Later rounds turn the rays and are averaged in.
layout(local_size_x = 8, local_size_y = 8) in;
layout(push_constant) uniform P {
	vec4 sun;                // rgb: its light; w: round
	vec4 sun_to;             // towards it: east, north, up
	ivec2 slot;
	int row, rows;
	int layer, layers;
	float side;
	float gain;
} u;
#include "light_field.glslinc"
#include "light_march.glslinc"
layout(set = 0, binding = 2) uniform sampler3D sunny;
layout(set = 0, binding = 3) uniform sampler2D floor_tone;
layout(set = 0, binding = 4, rgba8) uniform image3D light_a;       // how much sky: mean, and its direction
layout(set = 0, binding = 5, rgba16f) uniform image3D light_b;     // thrown back: of the sun (rgb), of the sky as a part of it
layout(set = 0, binding = 6, rgba8) uniform image3D light_c;       // from where that comes; w: 1 when the cell is known

const int RAYS = 32;

void main() {
	ivec3 c = ivec3(gl_GlobalInvocationID);
	c.y += u.row;
	c.z += u.layer;
	ivec3 at = ivec3(u.slot * 128 + c.xy, c.z);
	vec3 o = vec3((vec2(at.xy) + 0.5) * CELL, 0.0);
	o.z = ground_at(o.xy) + (float(c.z) + 0.5) * CELL;
	float sky = 0.0, back_sky = 0.0;
	vec3 sky_to = vec3(0.0), back = vec3(0.0), back_to = vec3(0.0);
	float turn = u.sun.w * 2.39996 * 0.37;
	for (int r = 0; r < RAYS; r++) {
		float y = 1.0 - (float(r) + 0.5 + 0.31 * (fract(u.sun.w * 0.618) - 0.5)) * 2.0 / float(RAYS);
		float a = float(r) * 2.399963 + turn, w = sqrt(1.0 - y * y);
		vec3 d = vec3(w * cos(a), w * sin(a), y);
		float t = 1.0, left = 1.0;
		vec3 was = o;
		vec3 got = vec3(0.0);
		float got_sky = 0.0;
		for (int i = 0; i < 64; i++) {
			vec3 q = o + d * t;
			float g = ground_at(q.xy);
			float up = q.z - g;
			if (up >= TALL && d.z >= 0.0 && t > 60.0) break;
			vec3 tone = vec3(0.0), n = vec3(0.0, 0.0, 1.0);
			uint k = 0u;
			if (up <= 0.0) {
				tone = textureLod(floor_tone, q.xy / u.side, 0.0).rgb;
				tone *= tone;
				k = 255u;
			} else if (up < TALL && t < 110.0) {
				k = solid_at(q.xy, up);
			}
			if (k > 0u) {
				vec2 seen = was.xy / u.side;
				float layer = clamp((was.z - ground_at(was.xy)) / CELL, 0.5, float(LAYERS) - 0.5) / float(LAYERS);
				float lit = textureLod(sunny, vec3(seen, layer), 0.0).r;
				ivec3 cell = ivec3(ivec2(mod(floor(was.xy / CELL), vec2(u.side / CELL))), int(layer * float(LAYERS)));
				float sure = imageLoad(light_c, cell).w;
				bool known = sure > 0.05;
				vec4 old = imageLoad(light_a, cell) / max(sure, 0.05), old_b = imageLoad(light_b, cell) / max(sure, 0.05);
				if (k != 255u && k >= uint(FOLIAGE)) {
					// a part of a crown: the sun lights it from all sides, less inside
					float part = 0.25 * left;
					got += part * LEAVES * (u.sun.rgb * lit * 0.45 + (known ? old_b.rgb : vec3(0.0)));
					got_sky += part * LEAVES.g * (known ? old.x * 1.6 : 0.5);
					left *= 0.75;
					if (left < 0.06) { left = 0.0; break; }
				} else {
					if (k != 255u) {
						tone = TONES[k];
						// the side by which the ray came in
						vec3 a0 = floor(vec3(was.xy, was.z - ground_at(was.xy)) / SOLID), a1 = floor(vec3(q.xy, up) / SOLID);
						vec3 m = abs(a1 - a0);
						vec3 want = m * abs(d);
						n = want.z > max(want.x, want.y) ? vec3(0.0, 0.0, -sign(d.z)) : want.x > want.y ? vec3(-sign(d.x), 0.0, 0.0) : vec3(0.0, -sign(d.y), 0.0);
						if (k == 1u && n.z > 0.5) tone = vec3(0.20, 0.13, 0.095);      // a roof
					}
					vec3 then = u.sun.rgb * lit * max(dot(n, u.sun_to.xyz), 0.0);
					float some = 0.5 + 0.5 * n.z;
					if (known) {
						some = clamp(old.x + 2.0 * dot(old.yzw - 0.5, n), 0.0, 1.0) + old_b.a;
						then += old_b.rgb;
					}
					got += left * tone * then;
					got_sky += left * dot(tone, vec3(0.3, 0.6, 0.1)) * some;
					left = 0.0;
					break;
				}
			}
			was = q;
			t += t < 30.0 ? 1.3 : t * 0.09;
			if (t > 420.0) break;
		}
		// far down, past what is known: ground in the light
		if (left > 0.0 && d.z < 0.0) {
			got += left * vec3(0.10, 0.11, 0.07) * u.sun.rgb * max(u.sun_to.z, 0.0);
			got_sky += left * 0.1;
			left = 0.0;
		}
		sky += left;
		sky_to += left * d;
		back += got;
		back_sky += got_sky;
		back_to += d * dot(got, vec3(0.3, 0.6, 0.1));
	}
	float one = 1.0 / float(RAYS);
	vec4 av = vec4(sky * one, sky_to * one + 0.5);
	vec4 bv = vec4(back * one * u.gain, back_sky * one * u.gain);
	float lum = dot(back, vec3(0.3, 0.6, 0.1));
	vec4 cv = vec4(lum > 1e-6 ? back_to / lum * 0.5 + 0.5 : vec3(0.5), 1.0);
	// Every value is kept times its weight w, so the mixing of the card between cells leaves out those that do not count: inside a wall
	// not at all, in the closed inside of a house hardly. Under a roof with open sides they count, or the shade there ends in a hard line.
	float sure = solid_at(o.xy, (float(c.z) + 0.5) * CELL) % uint(FOLIAGE) > 0u ? 0.0 : mix(0.06, 1.0, smoothstep(0.0, 0.045, sky * one));
	av *= sure;
	bv *= sure;
	cv *= sure;
	if (u.sun.w > 0.5) {
		float k = 1.0 / (u.sun.w + 1.0);
		av = mix(imageLoad(light_a, at), av, k);
		bv = mix(imageLoad(light_b, at), bv, k);
		cv = mix(imageLoad(light_c, at), cv, k);
	}
	imageStore(light_a, at, av);
	imageStore(light_b, at, bv);
	imageStore(light_c, at, cv);
}
