// The mountains: where the meadow ends and bare rock looks out, what the rock looks like, and the green of the alps. For the ground
// (terrain.gdshader), its blades (grass.gdshader) and the far view (far.gdshader), so that all three agree. After detail.gdshaderinc.
// `at` is metres in the tile, x east, y south from its north edge. Every size goes into 384 a whole number of times.

global uniform sampler2D crag_tex : filter_linear_mipmap_anisotropic, repeat_enable;     // slope x, y, light in the clefts, number of the block (tools/make_crag.py)

const float CRAG_M = 12.0;                                       // and four and sixteen times as much, for farther away
const float CRAG_SLOPE = 1.15;
const vec3 ROCK_COLD = vec3(0.128, 0.131, 0.134);
const vec3 ROCK_WARM = vec3(0.146, 0.126, 0.097);
const vec3 ALP_GREEN = vec3(0.052, 0.078, 0.018);
const vec3 ALP_DRY = vec3(0.112, 0.096, 0.036);
const float TREES_END = 2250.0;                                  // m above the sea, as TreeLibrary.TREES_END

// The map's layer as rock: 1 its rock, 0.85 its scree, which is rock only up here and a gravel yard below
float crag_low(float layer) {
	return step(0.9, layer);
}

// 0 in the valleys, 1 where nobody waters and mows
float alpine(float up) {
	return smoothstep(1300.0, 1700.0, up);
}

// The map's rock has hard borders and no grass on it. Here rock is what is steep, high, or looks out of the grass in low outcrops.
// rocky: share of the rock layer round the place, steep: up part of the ground's normal. 0 meadow, 1 rock.
float bare_rock(float rocky, float ny, vec2 at, float up, float lod) {
	float s = rocky - 0.90 + 1.05 * smoothstep(0.93, 0.70, ny) + 0.45 * smoothstep(2250.0, 2650.0, up);
	if (abs(s) > 0.95) return step(0.0, s);                      // the noise can't turn it round: no reading
	s += 1.15 * (textureLod(weather_tex, at / 24.0, lod).r - 0.5) + 1.0 * (textureLod(weather_tex, at.yx / 96.0, max(lod - 2.0, 0.0)).r - 0.5)
			+ 0.55 * (textureLod(weather_tex, at / 6.0, lod + 2.0).r - 0.5);
	return smoothstep(-0.05, 0.07, s);
}

// one meadow: green with dry patches, whatever layer the map has there
vec3 alp_meadow(vec2 at, float south, float lod) {
	float wide = textureLod(weather_tex, at.yx / 48.0, lod).r - 0.5, small = textureLod(weather_tex, at / 12.0, lod).r - 0.5;
	// low shrubs, moss and hollows: without them a slope a kilometre off is one plain colour
	float deep = 1.3 * (textureLod(weather_tex, at.yx / 24.0, lod).r - 0.5) + 0.8 * small - 0.5 * wide;
	return mix(ALP_GREEN, ALP_DRY, clamp(0.30 + 1.5 * wide + 1.3 * small + 0.55 * south, 0.0, 1.0)) * clamp(1.0 + deep, 0.45, 1.5);
}

// four sizes: 12, 48, 192 and 384 m, the smoothing a little less than a pixel asks for
// `small`: of the same picture at 6 m, the stones of a cut
vec4 crag_read(vec2 q, vec2 dx, vec2 dy, vec4 share, float small) {
	vec4 sum = vec4(0.0, 0.0, 1.0, 0.0);
	if (small > 0.01) {
		// sharper than the pixel asks for: smoothed as it should be, the stones of a wall 50 m off were smears
		vec4 t = textureGrad(crag_tex, q.yx / 6.0, dx.yx / 24.0, dy.yx / 24.0);
		sum = vec4((1.0 - 2.0 * t.gr) * small, mix(1.0, t.b * 2.0, min(small, 1.0)), (t.a - 0.5) * small);
	}
	float k = 1.0 / CRAG_M;
	for (int i = 0; i < 4; i++) {
		if (i == 3) {
			k *= 2.0; dx *= 1.1; dy *= 1.1;
		}
		if (share[i] > 0.01) {
			vec4 t = textureGrad(crag_tex, q * k, dx * k * 0.7, dy * k * 0.7);
			sum.xy += (t.rg * 2.0 - 1.0) * share[i];
			sum.z *= mix(1.0, t.b * 2.0, min(share[i], 1.0));
			sum.w += (t.a - 0.5) * share[i];
		}
		k *= 0.25;
	}
	return sum;
}

// Rock at `p` (east, up, north in metres), laid from three sides, so that nothing is drawn long on a cliff. `n` in the same axes as the
// scene (north is -z); changes it too.
vec3 crag(vec3 p, vec3 dx, vec3 dy, vec3 flat_n, float up, inout vec3 n) {
	vec3 w = abs(flat_n);
	w = pow(w, vec3(14.0));                                  // narrow borders: two rocks over each other look like a net
	w *= step(0.06 * max(w.x, max(w.y, w.z)), w);              // nearly everywhere one side is enough
	w /= w.x + w.y + w.z;
	float pixel = sqrt(length(dx) * length(dy));
	float l = 0.5 * log2(max(pixel, 1e-4) / 0.030);
	// near by the stones and the big forms under them, far away the big forms alone
	float peaks = clamp(l - 2.7, 0.0, 1.0);
	vec4 share = vec4(1.3 - 1.3 * clamp(l, 0.0, 1.0), mix(0.35, 0.9, clamp(l + 0.5, 0.0, 1.0)) * (1.0 - clamp(l - 0.7, 0.0, 1.0)), clamp(l * 1.3, 0.0, 1.0) * (1.0 - peaks), 1.35 * peaks);
	// A steep face, above all a road's cut, is broken into small rough stones, not worn into long folds.
	float cut = smoothstep(0.82, 0.66, flat_n.y) * (1.0 - smoothstep(0.15, 0.50, pixel));
	share *= mix(vec4(1.0), vec4(0.6, 0.35, 0.35, 1.0), cut);
	float away = clamp(l - 0.8, 0.0, 1.0);                     // kilometres off each block is a pixel: with its full contrast the mountain is salt and pepper
	float light = 0.0, number = 0.0;
	vec3 add = vec3(0.0);
	if (w.y > 0.0) {
		vec4 t = crag_read(vec2(p.x, -p.z), vec2(dx.x, -dx.z), vec2(dy.x, -dy.z), share, 1.7 * cut);
		add += w.y * vec3(t.x, 0.0, -t.y); light += w.y * t.z; number += w.y * t.w;
	}
	if (w.x > 0.0) {
		vec4 t = crag_read(vec2(p.z, -p.y), vec2(dx.z, -dx.y), vec2(dy.z, -dy.y), share, 1.7 * cut);
		add += w.x * vec3(0.0, t.y, -t.x); light += w.x * t.z; number += w.x * t.w;
	}
	if (w.z > 0.0) {
		vec4 t = crag_read(vec2(p.x, -p.y), vec2(dx.x, -dx.y), vec2(dy.x, -dy.y), share, 1.7 * cut);
		add += w.z * vec3(t.x, t.y, 0.0); light += w.z * t.z; number += w.z * t.w;
	}
	light = mix(light, 0.2 + 0.8 * light, away);
	number *= 1.0 - 0.35 * away;
	n = normalize(n + add * CRAG_SLOPE);
	vec2 at = vec2(p.x, -p.z);
	float lod = clamp(log2(max(pixel, 1e-4) * 20.0), 0.0, 8.0);
	float wide = textureLod(weather_tex, at / 96.0, max(lod - 2.0, 0.0)).r - 0.5, small = textureLod(weather_tex, (at + p.y) / 12.0, lod).r - 0.5;
	vec3 c = mix(ROCK_WARM, ROCK_COLD, clamp(0.22 + 1.6 * wide + 0.9 * small + 0.55 * smoothstep(2100.0, 2400.0, up), 0.0, 1.0));
	return c * (1.0 + 0.80 * number) * (1.0 + 0.7 * small) * clamp(light, 0.10, 1.7);
}
