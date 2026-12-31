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

// 0 near, 1 where the things drawn up to `last` metres are gone; `rel`: east and north from the camera
float tile_fade(vec2 rel, float last) {
	last = min(last, view_m);
	return smoothstep(last - TILE_M, last - LATE_M, max(abs(rel.x), abs(rel.y)));
}
