// Soft changes: what goes and what comes in its place are drawn side by side in a pattern of pixels, each pixel by one of the two.
// So they need the same numbers in both shaders and no blending.

const float TILE_M = 384.0;
// The map comes and goes in tiles, so the distance is the greater one of east and north. A thing drawn for n tiles round the car
// is surely there for less than n * TILE_M; the last metres are for its loading.
const float LATE_M = 60.0;

global uniform float view_m;           // the real ground reaches as far (m)

float fade_grain(vec2 p) {
	return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715))));
}

// For what gives way to its likeness of the far view a kilometre off and more: 12 m of the map go together, a tree or a corner of a house,
// each at a distance of its own and in a few steps. Pixel by pixel the whole band was a pattern of dots, seen from the air.
// `at`: place in the scene, whose origin moves by whole tiles.
float fade_patch(vec2 at) {
	uvec2 c = uvec2(floor(mod(at, TILE_M) / 12.0));
	uint h = (c.x * 374761393u + c.y * 668265263u) ^ 1274126177u;
	h = (h ^ (h >> 13u)) * 1274126177u;
	return float((h ^ (h >> 16u)) & 1023u) / 1024.0;
}
// On high ground a patch that is gone beside one that still stands was a hole in the crest, with the sky in it: there all of it goes at one distance.
float fade_hill(vec2 at, float up) {
	return mix(fade_patch(at), 0.5, smoothstep(1300.0, 1700.0, up));
}
// The same for a house: a value of its own, from the two bytes of its middle.
float house_grain(int middle) {
	uint h = (uint(middle) * 2654435769u) ^ 1274126177u;
	h = (h ^ (h >> 15u)) * 2246822519u;
	return float((h ^ (h >> 13u)) & 1023u) / 1024.0;
}
float fade_far(float clump, vec2 p) {
	return clump * 0.88 + fade_grain(p) * 0.12;
}

// The real ground and the far one do not lie at the same height: where both are half there, a pixel of a crest could meet the hole of the one and
// then the hole of the other, and the sky shone through the mountain. So the one that comes is whole before the other begins to go.
float fade_comes(float part) {
	return clamp(part * 2.0, 0.0, 1.0);
}
float fade_goes(float part) {
	return clamp(part * 2.0 - 1.0, 0.0, 1.0);
}

// 0 near, 1 where the things drawn up to `last` metres are gone; `rel`: east and north from the camera
float tile_fade(vec2 rel, float last) {
	last = min(last, view_m);
	return smoothstep(last - TILE_M, last - LATE_M, max(abs(rel.x), abs(rel.y)));
}
