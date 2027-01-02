shader_type sky;
render_mode use_half_res_pass, use_quarter_res_pass;
// Sky of our own, no pictures: scattering of the sunlight in the air (quarter size), clouds marched through a layer
// (half size), sun, moon and stars (full size). The clouds move by the global uniform sky_clouds and not by TIME or
// POSITION: those two make the engine draw the reflections of the sky again every frame. graphics.gd sets everything.

global uniform vec4 sky_clouds;              // xz: place in the clouds' pattern (wrapped), y: camera's altitude, w: frame

uniform vec3 sun_dir = vec3(0.0, 1.0, 0.0);  // towards the sun
uniform vec3 moon_dir = vec3(0.0, -1.0, 0.0);
uniform float sun_power = 10.0;              // irradiance above the air
uniform float haze = 1.0;                    // amount of aerosol, 1 = a clear day
uniform float clear = 0.0;                   // 1 by day under an open sky: the light scattered many times counts fully
uniform float night = 0.0;                   // 0 day, 1 night
uniform float veil = 0.0;                    // how much night fog hides clouds and stars: the engine's fog brightens only the air behind them
uniform float gloom = 0.0;                   // how dark rain clouds are, 0 none
global uniform vec4 lightning;               // where a flash is, how bright now
uniform vec3 cloud_light : source_color = vec3(1.0);     // sun or moon at the clouds
uniform float cloud_light_power = 1.0;
uniform vec3 cloud_light_dir = vec3(0.0, 1.0, 0.0);
uniform float coverage : hint_range(0.0, 1.0) = 0.35;
uniform int cloud_steps = 24;
uniform int air_steps = 12;
uniform sampler3D cloud_shape : filter_linear, repeat_enable;     // R: billows
uniform sampler3D cloud_detail : filter_linear, repeat_enable;    // R: small billows
uniform sampler2D cloud_map : filter_linear, repeat_enable;       // R: where the clouds are
uniform sampler2D cirrus_map : filter_linear_mipmap, repeat_enable;      // R: where, G: threads, long in x
uniform float cirrus = 0.0;                  // how much ice cloud high above the others

const float R = 6371000.0;
const float BASE = 2500.0;                   // of the clouds, m above the sea
const float TOP = 4300.0;
const float ICE = 9000.0;                    // the ice clouds: painted, one layer
const float PATTERN = 24000.0;               // the clouds repeat every so many metres: graphics.gd wraps by it
const vec3 RAY = vec3(5.8e-6, 13.5e-6, 33.1e-6);
const float MIE = 4.0e-6;

/// Distance along a ray that leaves altitude h0 with slope dy until altitude h0 + dh, on a round earth.
float reach(float dh, float dy) {
	float k = (1.0 - dy * dy) / R;
	return 2.0 * dh / (dy + sqrt(max(dy * dy + 2.0 * dh * k, 0.0)));
}

/// Air between a point and the sun over the air above the point (Schueler's fit of the Chapman function).
float chapman(float X, float h, float c) {
	float s = sqrt(X + h);
	if (c >= 0.0) return s / (s * c + 1.0) * exp(-h);
	float x0 = sqrt(1.0 - c * c) * (X + h);
	return 2.0 * sqrt(x0) * exp(min(X - x0, 40.0)) - s / (1.0 - s * c) * exp(-h);
}

vec3 to_sun(float h, float c) {
	float r = min(chapman(R / 8000.0, h / 8000.0, c), 1e4) * 8000.0;
	float m = min(chapman(R / 1500.0, h / 1500.0, c), 1e4) * 1500.0;
	return exp(-(RAY + vec3(0.65e-6, 1.9e-6, 0.09e-6)) * r - MIE * haze * 1.1 * m);
}

vec3 towns(float up) {
	up = max(up, 0.0);
	return vec3(0.0024, 0.0034, 0.0078) + vec3(0.006, 0.005, 0.006) * exp(-7.0 * up) + vec3(0.034, 0.0165, 0.0045) * exp(-17.0 * up);
}

vec3 air(vec3 d) {
	float h0 = max(sky_clouds.y, 0.0);
	float dy = d.y;
	// down to the ground (or the far haze) or up to where there is no more air
	float len = dy < -0.02 ? h0 / -dy + 300.0 : min(reach(50000.0, max(dy, 0.0)), 450000.0);
	if (dy < 0.0 && dy >= -0.02) len = mix(len, h0 / 0.02 + 300.0, -dy / 0.02);
	float mu = dot(d, sun_dir);
	float pr = 0.0596831 * (1.0 + mu * mu);
	const float G = 0.78;
	float pm = 0.1193662 * (1.0 - G * G) * (1.0 + mu * mu) / ((2.0 + G * G) * pow(1.0 + G * G - 2.0 * G * mu, 1.5));
	vec3 depth = vec3(0.0), sum = vec3(0.0);
	float along = dot(normalize(d.xz + vec2(1e-6)), sun_dir.xz) * length(d.xz);
	float t0 = 0.0;
	for (int i = 1; i <= air_steps; i++) {
		float f = float(i) / float(air_steps);
		float t1 = len * f * f;
		float dt = t1 - t0, t = 0.5 * (t0 + t1);
		t0 = t1;
		float h = max(h0 + t * dy + t * t * (1.0 - dy * dy) / (2.0 * R), 0.0);
		float dr = exp(-h / 8000.0) * dt, dm = exp(-h / 1500.0) * dt * haze;
		vec3 step_depth = RAY * dr + MIE * 1.1 * dm;
		vec3 T = exp(-(depth + step_depth * 0.5));
		depth += step_depth;
		float c = clamp(sun_dir.y + t * along / R, -1.0, 1.0);
		vec3 s = to_sun(h, c);
		sum += T * s * (RAY * dr * pr + MIE * dm * pm);
		// light scattered more than once, about the same from all sides
		sum += T * sqrt(s) * smoothstep(-0.16, 0.1, c) * (RAY * dr + MIE * dm) * mix(0.045, 0.11, clear);
	}
	vec3 col = sum * sun_power * mix(vec3(1.0), vec3(1.22, 1.16, 1.22), clear);
	if (dy < 0.0) {
		// the ground beyond the map, seen through the air: it also gives the light that comes from below
		float up = max(sun_dir.y, 0.0);
		vec3 lit = vec3(0.13, 0.135, 0.10) * (to_sun(500.0, sun_dir.y) * up * sun_power * 0.3183 + sun_power * 0.03 * smoothstep(-0.1, 0.3, sun_dir.y));
		col += lit * exp(-depth) * smoothstep(0.0, 0.05, -dy);
	}
	// the towns light the damp air over them: a narrow orange band behind the mountains, deep blue and nearly black above
	col += towns(dy) * night;
	// the blue hour: light of the high air, long after sunset
	float dusk = smoothstep(0.09, -0.05, sun_dir.y) * smoothstep(-0.26, -0.10, sun_dir.y);
	col += vec3(0.034, 0.060, 0.118) * dusk * (0.55 + 0.45 * smoothstep(-0.3, 0.3, dy));
	return col;
}

/// What the evening and the morning paint on the sky: orange by the sun, pink above it, and on the other side the pink belt over the blue
/// shadow of the earth. One layer of clean air gives only a pale yellow; the real colours come from ozone, dust and light scattered many times.
float red_hour() {
	return smoothstep(0.25, 0.09, sun_dir.y) * smoothstep(-0.17, -0.03, sun_dir.y);
}

vec3 sunset(vec3 d) {
	float w = red_hour();
	if (w <= 0.0 || d.y < -0.1) return vec3(0.0);
	float e = max(d.y, 0.0);
	float to = 0.5 + 0.5 * dot(d.xz, sun_dir.xz) / max(length(d.xz) * length(sun_dir.xz), 1e-4);
	float side = to * to * mix(to, to * to * to, smoothstep(0.06, -0.08, sun_dir.y));      // later only low over where it went down
	float later = smoothstep(0.10, -0.06, sun_dir.y);      // the lower the sun, the redder
	vec3 c = mix(vec3(1.0, 0.36, 0.05), vec3(1.0, 0.25, 0.05), later) * side * exp(-e * 5.0) * 2.3;
	c += vec3(1.0, 0.34, 0.36) * side * exp(-pow((e - 0.27) / 0.15, 2.0)) * mix(0.42, 0.26, later);
	c += vec3(0.62, 0.34, 0.46) * (1.0 - to) * exp(-pow((e - 0.17) / 0.13, 2.0)) * 0.30;
	// above it the blue of the evening comes back
	c += vec3(0.05, 0.10, 0.24) * smoothstep(0.22, 0.65, e) * later;
	return c * w * mix(1.0, 0.42, later) * (1.0 - night);
}

float hg(float mu, float g) {
	return 0.0795775 * (1.0 - g * g) / pow(1.0 + g * g - 2.0 * g * mu, 1.5);
}

float density(vec3 p, bool fine) {
	float hgt = (p.y - BASE) / (TOP - BASE);
	if (hgt <= 0.0 || hgt >= 1.0) return 0.0;
	float place = textureLod(cloud_map, p.xz / PATTERN, 0.0).r;
	float c = smoothstep(1.0 - coverage - 0.10, 1.0 - coverage + 0.25, place);
	if (c <= 0.01) return 0.0;
	// flat below, tall where the map says there is much
	float tall = 0.16 + 0.74 * pow(c, 0.55);           // round shoulders: with c squared every cloud was a cone
	float up = clamp(hgt / tall, 0.0, 1.0);
	float prof = smoothstep(0.0, 0.07, hgt) * sqrt(max(1.0 - up * up, 0.0));
	float s = textureLod(cloud_shape, p / 4800.0, 0.0).r;
	float d = s - (1.0 - sqrt(c) * prof) * 0.80;
	if (fine && d > 0.0) {
		float small = textureLod(cloud_detail, p / 1200.0, 0.0).r * 0.65 + textureLod(cloud_detail, p.zxy / 375.0, 0.0).r * 0.35;
		d -= (1.0 - small) * mix(0.42, 0.62, clear) * (1.0 - d);
	}
	return smoothstep(0.0, 0.42, d);
}

/// rgb: light, a: how much of the sky behind is left
vec4 clouds(vec3 d, float dither, int steps, vec3 behind, vec3 around) {
	if (d.y < 0.004 || coverage <= 0.0) return vec4(0.0, 0.0, 0.0, 1.0);
	float h0 = min(sky_clouds.y, BASE - 50.0);
	float t0 = reach(BASE - h0, d.y), t1 = reach(TOP - h0, d.y);
	float far = 1.0 - smoothstep(22000.0, 60000.0, t0);
	if (far <= 0.0) return vec4(0.0, 0.0, 0.0, 1.0);
	t1 = min(t1, t0 + 12000.0);
	// long steps in clear air, short ones inside a cloud
	float big = (t1 - t0) / float(steps), small = big * 0.25;
	vec3 start = vec3(sky_clouds.x, h0, sky_clouds.z);
	float mu = dot(d, cloud_light_dir);
	float phase = mix(hg(mu, 0.75), hg(mu, -0.2), 0.55) + 0.05;
	float T = 1.0, sun = 0.0, amb = 0.0, t = t0 + dither * small;
	int empty = 99;
	for (int i = 0; i < steps * 3 && t < t1; i++) {
		vec3 p = start + d * t;
		p.y = h0 + t * d.y + t * t * (1.0 - d.y * d.y) / (2.0 * R);
		bool in_cloud = empty < 6;
		float k = density(p, in_cloud);
		if (!in_cloud) {
			if (k > 0.0) { empty = 0; t -= big - small; } else t += big;
			continue;
		}
		t += small;
		if (k <= 0.0) { empty++; continue; }
		empty = 0;
		float shade = 0.0, l = 60.0, before = 0.0;
		for (int j = 0; j < 4; j++) {
			shade += density(p + cloud_light_dir * (l + before) * 0.5, j < 2) * (l - before);
			before = l;
			l *= 2.3;
		}
		float a = 1.0 - exp(-k * 0.02 * small);
		// deep inside the light has gone round many corners: the second and third terms
		float lit = exp(-shade * 0.02) + 0.30 * exp(-shade * 0.005) + 0.12 * exp(-shade * 0.0012);
		sun += T * a * lit * phase * 2.9 * (1.0 - 0.5 * exp(-k * 7.0));
		amb += T * a * mix(0.55, 1.0, clamp((p.y - BASE) / 700.0, 0.0, 1.0));
		T *= 1.0 - a;
		if (T < 0.02) { T = 0.0; break; }
	}
	// lit clouds are the whitest things of a clear day, two to three times brighter than the blue around them; not the haze before them
	float red = red_hour();
	vec3 c = (cloud_light * mix(vec3(1.0), vec3(1.5, 0.80, 0.55), red) * cloud_light_power * sun + around * mix(vec3(1.0), vec3(0.95, 0.72, 0.80), red) * amb) * mix(1.0, 2.9, clear);
	// the haze between here and the cloud
	return vec4(mix(behind * (1.0 - T), c, exp(-t0 / 26000.0)) * far, mix(1.0, T, far));
}

/// Threads of ice high up: a pattern pulled long by the wind, one layer, three looks into a picture.
/// All factors of p are whole numbers, so that the pattern closes where the clouds' place is wrapped.
vec4 ice(vec3 d, vec3 behind, vec3 around) {
	if (d.y < 0.03 || cirrus <= 0.0) return vec4(0.0, 0.0, 0.0, 1.0);
	float t = reach(ICE - min(sky_clouds.y, ICE - 100.0), d.y);
	vec2 p = (sky_clouds.xz + d.xz * t) / PATTERN;
	float lod = max(log2(t / 14000.0), 0.0);
	float wide = textureLod(cirrus_map, p.yx, 3.0).r;
	float bend = 0.035 * sin(TAU * (p.x + p.y)) + 0.015 * sin(TAU * (2.0 * p.x - p.y) + 1.0);
	// along the wind and across it; whole numbers, so that the pattern closes
	vec2 q = vec2(p.x + p.y, (p.y - p.x) * 2.0 + bend * 2.0);
	float soft = textureLod(cirrus_map, q * 2.0 + 0.53, max(lod, 2.5)).r;      // tufts, torn out of the large banks
	float thread = textureLod(cirrus_map, q, lod + 1.2).g * 0.50 + textureLod(cirrus_map, q * vec2(1.0, 2.0) + 0.37, lod + 2.2).g * 0.30
			+ textureLod(cirrus_map, q * vec2(3.0, 5.0) + 0.71, lod + 3.0).g * 0.20;
	float there = smoothstep(0.60 - 0.45 * cirrus, 1.20 - 0.45 * cirrus, wide + 0.55 * (soft - 0.5) + 0.35 * (thread - 0.5));
	float a = there * (0.10 + 1.10 * smoothstep(0.25, 0.85, thread)) * (0.35 + 0.65 * there);
	a = 1.0 - exp(-1.6 * a);
	a *= smoothstep(0.03, 0.16, d.y);
	float mu = dot(d, cloud_light_dir);
	vec3 c = cloud_light * cloud_light_power * (0.17 + 0.35 * hg(mu, 0.7)) + around * 0.75;
	c = mix(c, vec3(dot(c, vec3(0.25, 0.60, 0.15))) * vec3(0.97, 1.0, 1.06), 0.7 * clear);      // white by day, whatever shines on them
	c *= mix(1.0, 2.1, clear);
	c = mix(c, cloud_light * vec3(1.0, 0.72, 0.85) * cloud_light_power * 0.42, red_hour() * 0.8);      // lit from below
	return vec4(mix(behind, c, exp(-t / 60000.0)) * a, 1.0 - a);
}

float hash(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.x + p.y) * p.z);
}

void sky() {
	if (AT_QUARTER_RES_PASS) {
		COLOR = air(EYEDIR);
		ALPHA = 1.0;
	} else if (AT_HALF_RES_PASS) {
		vec3 up = air(normalize(vec3(EYEDIR.x * 0.4, max(EYEDIR.y, 0.0) + 0.6, EYEDIR.z * 0.4)));
		vec3 near = air(EYEDIR) + sunset(EYEDIR);
		float closed = smoothstep(0.56, 0.86, coverage);
		// inside a cloud the light of the sky is mixed until it is nearly white
		vec3 around = mix(mix(near, up, 0.6), vec3(dot(near + up, vec3(0.11, 0.30, 0.09))), mix(0.55, 0.85, closed)) * mix(1.15, 2.1, closed);
		float dither = fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))));
		vec4 c = clouds(EYEDIR, AT_CUBEMAP_PASS ? 0.5 : dither, AT_CUBEMAP_PASS ? 8 : cloud_steps, near, around);
		if (c.a > 0.01) {
			vec4 high = ice(EYEDIR, near, around);
			c = vec4(c.rgb + high.rgb * c.a, c.a * high.a);
		}
		// by night they are seen against the light of the towns, not in that of the moon
		c.rgb = mix(c.rgb, (1.0 - c.a) * (towns(EYEDIR.y) * 0.55 + vec3(0.0050, 0.0044, 0.0042)) + c.rgb * 0.25, night);
		if (gloom > 0.0) {
			// under rain clouds: dark and grey, darker patches, and a pale band low down where the rain hides the end of the clouds
			float patch_ = textureLod(cloud_map, sky_clouds.xz / PATTERN + EYEDIR.xz / max(EYEDIR.y + 0.12, 0.05) * 0.12, 0.0).r;
			float grey = dot(up + near, vec3(0.11, 0.30, 0.09)) * mix(1.3, 0.34, gloom) * mix(1.0, 0.016 / max(dot(up + near, vec3(0.11, 0.30, 0.09)), 0.016), night);
			float low = exp(-5.0 * max(EYEDIR.y, 0.0));
			vec3 rain_sky = grey * vec3(0.93, 0.98, 1.06) * mix(mix(0.62, 1.25, patch_), 1.25, low);
			float over = clamp(mix(0.55, 0.92, gloom) + low + night, 0.0, 1.0);
			c = mix(c, vec4(rain_sky, 0.0), over);
			if (!AT_CUBEMAP_PASS && lightning.w > 0.0) {
				float by = dot(EYEDIR, lightning.xyz);
				c.rgb += vec3(0.72, 0.80, 1.0) * lightning.w * mix(0.35, 1.3, patch_) * (0.10 + 0.9 * exp((by - 1.0) * 9.0));
			}
		}
		COLOR = c.rgb * (1.0 - veil);
		ALPHA = mix(c.a, 1.0, veil);
	} else {
		vec3 col = QUARTER_RES_COLOR.rgb;
		if (!AT_CUBEMAP_PASS) {
			// the long way through the air leaves little blue there
			float by = 0.5 + 0.5 * dot(EYEDIR.xz, sun_dir.xz) / max(length(EYEDIR.xz) * length(sun_dir.xz), 1e-4);
			col *= mix(vec3(1.0), vec3(1.0, 0.70, 0.35), red_hour() * by * by * exp(-max(EYEDIR.y, 0.0) * 3.5));
		}
		col += sunset(EYEDIR) * (AT_CUBEMAP_PASS ? 0.22 : 1.0);      // less of it in the light it gives
		if (!AT_CUBEMAP_PASS && EYEDIR.y > -0.03) {
			float mu = dot(EYEDIR, sun_dir);
			// The film curve takes the colour out of bright blue. Only what one sees: the light of the sky stays as it is.
			col *= mix(vec3(1.0), vec3(0.72, 0.98, 2.05), clear * (1.0 - smoothstep(0.55, 0.97, mu)) * smoothstep(-0.02, 0.25, EYEDIR.y + 0.10));
			// a deeper blue overhead while the sun is low
			col *= mix(vec3(1.0), vec3(0.20, 0.44, 0.64), clear * (1.0 - smoothstep(0.30, 0.60, sun_dir.y)) * smoothstep(-0.06, 0.45, EYEDIR.y));
			// the glow of a low sun in the damp air of the valleys, wider and warmer than one layer of clean air gives
			float low = (1.0 - smoothstep(0.25, 0.60, sun_dir.y)) * smoothstep(-0.06, 0.06, sun_dir.y);
			col += to_sun(sky_clouds.y, sun_dir.y) * vec3(1.0, 0.80, 0.52) * sun_power * low * (0.10 * exp((mu - 1.0) * 60.0) + 0.45 * exp((mu - 1.0) * 700.0));
			// 0.53 degrees wide, darker at the edge
			float disc = smoothstep(0.9999890, 0.9999915, mu);
			col += disc * to_sun(sky_clouds.y, sun_dir.y) * sun_power * 60.0;
			float mm = dot(EYEDIR, moon_dir);
			float moon = smoothstep(0.999965, 0.999970, mm);
			col += moon * vec3(0.9, 0.93, 1.0) * mix(0.12, 1.6, night) * smoothstep(-0.02, 0.05, EYEDIR.y);
			if (night > 0.01) {
				vec3 g = EYEDIR * 190.0;
				vec3 cell = floor(g);
				float r = hash(cell);
				if (r > 0.985) {
					vec3 at = cell + 0.3 + 0.4 * vec3(hash(cell + 7.0), hash(cell + 13.0), hash(cell + 29.0));
					float s = smoothstep(0.17, 0.02, length(cross(at, EYEDIR)) );
					vec3 tone = mix(vec3(1.0, 0.8, 0.62), vec3(0.72, 0.84, 1.0), hash(cell + 3.0));
					col += tone * s * pow((r - 0.985) / 0.015, 4.0) * 0.9 * night * (1.0 - veil) * (1.0 - moon) * smoothstep(0.02, 0.3, EYEDIR.y);
				}
			}
		}
		COLOR = col * HALF_RES_COLOR.a + HALF_RES_COLOR.rgb;
	}
}
