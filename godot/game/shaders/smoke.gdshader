// A puff of tyre smoke, dust or spray (world/tyre_smoke.gd): a quad that looks at the camera, with the light of a round thing.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, specular_disabled, diffuse_lambert_wrap;

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
global uniform sampler2D surface_noise : filter_linear_mipmap, repeat_enable;     // see daylight.gd

// Seen from the camera, smoke behind the car's middle is drawn before its windows and smoke nearer than that after them (two passes with
// two priorities): see-through things do not hide each other by depth.
// steps > 0: a puff is no flat picture but a ball of smoke that the eye's ray goes through: thick and thin places, its own shade, edges
// that turn as it turns, and what lights it (sun, lamps, headlights, brake lights) lights the side that looks there.
uniform int steps = 0;
uniform sampler3D billows : filter_linear, repeat_enable, hint_default_white;     // R: daylight.gd's soft noise
uniform vec3 car_at;
uniform mat4 car_in = mat4(1.0);       // from the scene to the car's own axes: no smoke inside it
uniform float lingering = 1.0;         // less when the car stands and no tyre slides any more: the cloud of a stop hung before the camera
uniform float nearer = 1.0;            // 1: this pass has the puffs nearer than the car, -1: the others

varying float seed;
varying float age;
varying vec2 turn;
varying float clear_view;              // less smoke between the eye and the car, so that the car stays a shape in its own cloud
varying flat int looks;

void vertex() {
	seed = INSTANCE_CUSTOM.x;
	age = INSTANCE_CUSTOM.z;
	float a = INSTANCE_CUSTOM.y;
	turn = vec2(cos(a), sin(a));
	float s = length(MODEL_MATRIX[0].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(vec4(1, 0, 0, 0), vec4(0, 1, 0, 0), vec4(0, 0, 1, 0), MODEL_MATRIX[3]);
	VERTEX = (inverse(mat3(VIEW_MATRIX)) * vec3(VERTEX.xy, 0.0)) * s;
	NORMAL = vec3(0, 1, 0);
	float puff = (VIEW_MATRIX * MODEL_MATRIX[3]).z;
	float car = (VIEW_MATRIX * vec4(car_at, 1.0)).z;
	if ((puff >= car ? 1.0 : -1.0) != nearer) VERTEX = vec3(0.0);
	vec3 mid = (VIEW_MATRIX * MODEL_MATRIX[3]).xyz;
	vec3 body = (VIEW_MATRIX * vec4(car_at, 1.0)).xyz;
	float on_way = clamp(dot(mid, body) / max(dot(body, body), 0.01), 0.0, 1.0);
	clear_view = nearer > 0.0 ? mix(0.30, 1.0, smoothstep(1.2, 4.5, length(mid - body * on_way))) : 1.0;
	// a puff that fills much of the picture costs the most and shows the least detail; one right before the eye is not drawn at all
	float big = s / max(-mid.z, 0.1);
	looks = max(2, int(float(steps) * clamp(1.15 - big * 0.55, 0.4, 1.0) + 0.5));
	if (steps > 0 && -mid.z < 1.6) VERTEX = vec3(0.0);
	COLOR.a *= lingering * smoothstep(1.0, 6.5, -mid.z);
}

void fragment() {
	vec2 c = UV * 2.0 - 1.0;
	c.y = -c.y;
	float r = length(c);
	if (r >= 1.0) discard;
	vec2 w = mat2(turn, vec2(-turn.y, turn.x)) * c * 0.5;
	vec2 o = vec2(seed * 7.3, seed * 3.1);
	vec3 up = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	float n, a;
	vec3 outward = vec3(0.0);
	if (steps > 0) {
		float half_way = sqrt(1.0 - r * r);
		float go = 2.0 * half_way / float(looks);
		// every pixel begins elsewhere, or the steps show as rings
		float z0 = half_way - go * fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))));
		float left = 1.0, lit = 0.0, sum = 0.0;
		vec3 from = vec3(seed * 7.3, seed * 3.1 - age * 0.10, seed * 5.7);
		float thick = 4.5 * clamp(COLOR.a * 2.2, 0.0, 1.0);
		// one look at the fine noise for the whole ray: with many puffs over each other, looks are what smoke costs
		float fine = textureLod(billows, vec3(mat2(turn, vec2(-turn.y, turn.x)) * c, 0.0) * 0.73 + from.zxy, 0.0).r;
		for (int i = 0; i < looks && left > 0.04; i++) {
			vec3 q = vec3(c, z0 - go * float(i));
			vec3 s = vec3(mat2(turn, vec2(-turn.y, turn.x)) * q.xy, q.z) * 0.27 + from;
			float f = textureLod(billows, s, 0.0).r * 0.66 + fine * 0.34;
			// the older, the more holes
			float d = clamp(((1.0 - length(q)) * 1.5 + (f - 0.5) * 3.4 - 0.30 * age - 0.18) * 1.3, 0.0, 1.0) * smoothstep(1.0, 0.55, length(q));
			if (d > 0.01) {
				float part = left * (1.0 - exp(-d * thick * go));
				// how much smoke lies over this place: thick smoke is dark inside
				float above = clamp((1.0 - length(q + up * 0.45)) * 1.25 + (f - 0.5) * 2.4, 0.0, 1.0);
				lit += part * mix(1.0, exp(-2.2 * above), 0.75);
				outward += part * (q + (f - 0.5) * vec3(0.9, 0.7, 0.5));
				sum += part;
				left -= part;
			}
		}
		if (sum < 0.004) discard;
		a = sum;
		n = lit / sum * 1.25 - 0.10;
		outward /= sum;
	} else {
		n = texture(surface_noise, w * 0.45 + o).a * 0.6 + texture(surface_noise, w * 1.3 + o.yx + age * 0.05).a * 0.4;
		// the older, the more holes
		float body = smoothstep(0.0, 0.45, (1.0 - r) + (n - 0.5) * 1.5 - 0.30 * age);
		a = COLOR.a * body * (1.0 - r * r);
	}
	float z = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	vec4 p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, z, 1.0);
	if (z > 0.0) a *= clamp((VERTEX.z - p.z / p.w) / 0.5, 0.0, 1.0);
	// a puff before the eye hides the road and costs the whole picture
	a *= steps > 0 ? smoothstep(1.5, 6.5, -VERTEX.z) : smoothstep(0.6, 2.2, -VERTEX.z);
	a *= clear_view;
	// a puff by a wheel reaches through the body: seen through the rear window it stood on the seats
	vec3 own = (car_in * INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 off = max(abs(own - vec3(0.0, 0.75, 0.0)) - vec3(0.80, 0.72, 2.05), 0.0);
	a *= smoothstep(0.0, 0.30, length(off));
	ALBEDO = COLOR.rgb * (steps > 0 ? 0.35 + 0.75 * n : 0.82 + 0.36 * n);
	ROUGHNESS = 1.0;
	// round, and half of its light comes from above
	if (steps > 0) NORMAL = normalize(outward * 1.2 + up * 0.35 + vec3(0.0, 0.0, 0.15));
	else NORMAL = normalize(vec3(c + (n - 0.5) * 0.8, sqrt(max(0.05, 1.0 - r * r))) * 0.7 + up * 0.6);
	BACKLIGHT = COLOR.rgb * 0.35;
	ALPHA = a;
}
