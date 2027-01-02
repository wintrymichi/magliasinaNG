// The lit windows at night. Every pane finds the middle of its own window: from there come the numbers that say whether somebody is at home, and
// what colour the lamp has. No real lights, and by day nothing is worked out.

global uniform sampler2D windows_at : filter_nearest, repeat_disable;     // world/home_lights.gd: middle of the window in its atlas, kind
global uniform sampler2DArray window_of : filter_nearest, repeat_disable;  // the same for the pictures of the hand-made houses: number of the window,
global uniform sampler2D window_rows : filter_nearest, repeat_disable;     // and its middle and kind in the row of the picture
global uniform float homes;              // share of the windows that are lit now, 0 by day

// 0 to 1 and back, without a jump: a window's numbers must not flicker with the last digit of its place. Even over 0 to 1.
float there_and_back(float x) {
	return abs(fract(x) * 2.0 - 1.0);
}

vec3 window_in_openings(vec2 uv, bool strip) {
	return texelFetch(windows_at, ivec2(int(uv.x * 512.0), strip ? 256 + int(uv.y * 55.5) : int(uv.y * 256.0)), 0).rgb;
}

vec3 window_in_atlas(vec2 uv, int atlas) {
	int n = int(round(texelFetch(window_of, ivec3(ivec2(uv * 256.0), atlas), 0).r * 255.0));
	return n == 0 ? vec3(0.0) : texelFetch(window_rows, ivec2(n, atlas), 0).rgb;
}

// `w`: middle (u, v) and kind of the window; `uv_x`, `uv_y`, `px`, `py`: how the uv and the place in the scene change to the next pixel; `eye`: from
// the camera to the place; `n`: normal, both in the scene; `pic`: the picture of the pane, curtains or the dark gap
vec3 home_light(vec3 w, vec2 uv, vec2 uv_x, vec2 uv_y, vec3 place, vec3 px, vec3 py, vec3 eye, vec3 n, vec3 pic) {
	float det = uv_x.x * uv_y.y - uv_x.y * uv_y.x;
	if (w.z < 0.5 || abs(det) < 1e-16) return vec3(0.0);
	vec3 along = (px * uv_y.y - py * uv_x.y) / det, down = (py * uv_x.x - px * uv_y.x) / det;
	vec2 off = uv - w.xy;
	vec3 mid = place - along * off.x - down * off.y;
	vec2 at = vec2(off.x * length(along), -off.y * length(down));             // m from the middle of the window
	float far_m = length(eye);
	vec3 look = vec3(dot(eye, normalize(along)), -dot(eye, normalize(down)), dot(eye, n)) / far_m;
	// whole numbers of waves over a tile of 384 m: the origin moves by tiles
	vec2 m = mid.xz / 384.0;
	float wave = sin(TAU * dot(m, vec2(61.0, -47.0)) + mid.y * 1.1);
	float r1 = there_and_back(dot(m, vec2(173.0, 139.0)) + mid.y * 0.283 + 0.31 * wave);
	float r2 = there_and_back(dot(m, vec2(-97.0, 211.0)) + mid.y * 0.191 + 0.23 * wave + 0.3);
	float r3 = there_and_back(dot(m, vec2(227.0, -83.0)) + mid.y * 0.347 - 0.27 * wave + 0.6);
	float house = there_and_back(dot(m, vec2(17.0, 11.0)) + 0.2);               // one house is full of people, the next one empty
	float share = homes * mix(0.45, 1.55, house);
	float lit = smoothstep(share + 0.025, share - 0.025, r1);
	// a stairwell: one above the other, white
	float stairs = smoothstep(0.90, 0.94, there_and_back(dot(m, vec2(149.0, 101.0)) + 0.2 * sin(TAU * dot(m, vec2(41.0, 59.0))))) * step(w.z, 1.5) * step(0.45, house);
	if (w.z > 1.5 && w.z < 2.5) {
		// a shop: its window burns until late, in some all night
		lit = smoothstep(homes + 0.30, homes + 0.22, r1);
		return vec3(1.0, 0.80, 0.56) * (pic * 2.6 + 0.05) * lit * mix(0.5, 1.0, r3);
	}
	if (lit + stairs < 0.01) return vec3(0.0);
	// the lamps: most warm, some white, in a few rooms only the blue of a screen
	vec3 lamp = mix(vec3(1.0, 0.47, 0.16), vec3(1.0, 0.66, 0.36), r3);
	lamp = mix(lamp, vec3(0.86, 0.95, 1.0) * 0.80, smoothstep(0.80, 0.84, r2));
	lamp = mix(lamp, vec3(0.16, 0.30, 0.62), smoothstep(0.96, 0.975, r2));
	lamp *= mix(0.45, 1.15, there_and_back(r3 * 3.0 + r1 * 2.0));
	lamp = mix(vec3(0.62, 0.70, 0.66) * 0.5, lamp, lit);
	// behind the pane a room with a lamp under its ceiling: the eye sees as much of its walls as it would
	float near = 1.0 - smoothstep(25.0, 60.0, far_m);
	vec3 room = vec3(0.42);
	if (near > 0.0) {
		vec3 d = vec3(look.xy, max(-look.z, 0.05));
		vec3 to = vec3(((d.x > 0.0 ? 1.9 : -1.9) - at.x) / (abs(d.x) < 1e-4 ? 1e-4 : d.x), ((d.y > 0.0 ? 1.35 : -1.45) - at.y) / (abs(d.y) < 1e-4 ? 1e-4 : d.y), 3.4 / d.z);
		float t = max(min(to.x, min(to.y, to.z)), 0.0);
		vec3 hit = vec3(at, 0.0) + d * t;
		vec3 from = hit - vec3(0.5 * (r2 - 0.5), 0.95, 1.8);
		room = vec3(0.95 / (0.7 + 0.55 * dot(from, from)));
		if (t == to.y && d.y < 0.0) room *= vec3(0.45, 0.34, 0.25);                 // the floor
		else if (t != to.y) {
			float piece = there_and_back(hit.x * 0.31 + hit.z * 0.23 + r3 * 7.0);
			room *= mix(1.0, 0.30, smoothstep(0.45, 0.50, piece) * smoothstep(-0.25, -0.30, hit.y + 0.9 * r1 * smoothstep(0.80, 0.82, piece)));     // cupboards, a sofa
			room *= mix(vec3(1.0), vec3(0.45, 0.40, 0.38), smoothstep(0.24, 0.20, abs(fract(hit.x * 0.55 + r2) - 0.5)) * smoothstep(0.24, 0.20, abs(hit.y - 0.35)) * step(to.z, t));      // a picture
		}
		room = mix(vec3(0.42), room, near);
	}
	// in front of it the curtains of the picture, which the lamp shines through; where they are drawn there is nothing else
	float cloth = smoothstep(0.030, 0.10, dot(pic, vec3(0.3, 0.5, 0.2)));
	vec3 curtain = (0.16 + 1.1 * pic) * mix(vec3(1.0), vec3(1.0, 0.93, 0.85), r2) * (1.0 - 0.30 * smoothstep(0.2, -0.9, at.y));
	float drawn = smoothstep(0.58, 0.62, there_and_back(r2 * 5.0 + r1)) * lit;
	float folds = 0.5 + 0.5 * sin(at.x * 62.0 + 1.7 * sin(at.x * 23.0));
	vec3 closed = vec3(0.36 + 0.10 * folds * near) * (1.0 - 0.35 * smoothstep(0.3, -1.0, at.y));
	return lamp * mix(mix(room, curtain, cloth), closed, drawn) * max(lit, stairs * 0.8);
}
