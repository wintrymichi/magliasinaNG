// Shop windows (export/shopwins.py): a pane with a modelled room behind it. The pictures are renders of beamng/blender/shop_scenes.py, seen
// from SHOP_EYE in front of the glass: the room with what stands at its walls, and with an alpha what stands in the window. Every pixel
// follows its ray through the glass to the window's things, a plane, and to the room, a box, and asks the picture what is there: two
// reads, no search. Two textures of all shops, no draw call more than before.

#include "res://shaders/shop_scenes.gdshaderinc"

global uniform sampler2DArray shop_room : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
global uniform sampler2DArray shop_front : source_color, filter_linear_mipmap_anisotropic, repeat_disable;

const vec3 SHOP_M = vec3(3.0, 3.25, 4.0);          // width and height of a picture at the glass, and how far its eye is from it
const float SHOP_EYE = 1.5;                        // m over the floor

vec2 shop_uv(vec2 p, float deep) {
	float k = SHOP_M.z / (SHOP_M.z + deep);
	return vec2(0.5 + p.x * k / SHOP_M.x, 1.0 - (SHOP_EYE + (p.y - SHOP_EYE) * k) / SHOP_M.y);
}

// 1 on a bar of the frame whose middle is d away; px: metres a pixel
float shop_bar(float d, float half_m, float px) {
	return clamp((half_m - d) / max(px, 1e-4) + 0.5, 0.0, 1.0) * min(1.0, 2.0 * half_m / max(px, 1e-4));
}

// The street in the glass: the houses across it, which the sky of the engine does not know. r: the mirrored ray in the map's axes; n: of the
// pane. a: how much of the sky they hide
vec4 shop_street(vec3 place, float over, vec3 n, vec3 r) {
	float go = 13.0 / max(dot(r, n), 0.08);
	vec3 q = place + r * go;
	float h = over + r.y * go;
	float x = q.x * n.z - q.z * n.x + 200.0;
	float one = floor(x / 13.0);
	float h1 = hash_at(vec2(one, 3.0), 1.0), h2 = hash_at(vec2(one, 5.0), 2.0);
	float roof = 8.0 + 8.0 * h1;
	vec2 wide = fwidth(vec2(x, h)) + 0.15;                     // a street in a pane is never sharp
	vec3 wall = mix(vec3(0.46, 0.36, 0.22), vec3(0.50, 0.48, 0.43), h2) * (0.75 + 0.4 * h1);
	vec2 g = abs(fract(vec2(x / 2.9, h / 3.3 + 0.15)) - 0.5) * vec2(2.9, 3.3);
	float pane = (1.0 - smoothstep(0.55 - wide.x, 0.55 + wide.x, g.x)) * (1.0 - smoothstep(0.9 - wide.y, 0.9 + wide.y, g.y));
	wall = mix(wall, vec3(0.05, 0.06, 0.07), 0.85 * pane * (1.0 - smoothstep(1.5, 4.0, max(wide.x, wide.y))));
	wall = mix(vec3(0.13, 0.13, 0.13), wall, smoothstep(-wide.y, wide.y, h));
	return vec4(wall, 1.0 - smoothstep(roof - wide.y, roof + wide.y, h));
}

// g: metres from the middle and the foot of the window. say: the vertices' colour, 0 to 255. v: from the eye to the pixel, to the right, up
// and against the pane; r, n, place: in the map's axes
void shop_add(vec2 g, vec4 say, vec3 v, vec3 r, vec3 n, vec3 place, float lit, out vec3 albedo, out vec3 glow_out, out float rough, out float spec) {
	int scene = int(say.r + 0.5), bits = int(say.a + 0.5);
	vec2 size = round(say.gb) * 0.05;
	bool door = (bits & 2) != 0, shut = (bits & 4) != 0;
	int paint = (bits >> 3) & 3;
	float turn = (bits & 1) != 0 ? -1.0 : 1.0;
	vec2 gx = dFdx(g), gy = dFdy(g);
	float px = 0.5 * (length(gx) + length(gy));

	// through the glass
	vec2 p = vec2(g.x * turn, min(g.y, SHOP_M.y - 0.03)), d = vec2(v.x * turn, v.y) / max(-v.z, 0.06);
	float front = SHOP_SCENES[scene].x, back = SHOP_SCENES[scene].y;
	vec2 far = (mix(vec2(-SHOP_M.x * 0.5, 0.0), vec2(SHOP_M.x * 0.5, SHOP_M.y - 0.05), greaterThan(d, vec2(0.0))) - p) / (d + vec2(1e-5) * (step(vec2(0.0), d) * 2.0 - 1.0));
	float deep = clamp(min(min(far.x, far.y), back), 0.0, back);
	vec2 flip = vec2(turn, -1.0) / SHOP_M.xy;
	vec3 see = textureGrad(shop_room, vec3(shop_uv(p + d * deep, deep), float(scene)), gx * flip * 0.8, gy * flip * 0.8).rgb;
	vec2 at = shop_uv(p + d * front, front);
	vec4 thing = textureGrad(shop_front, vec3(at, float(scene)), gx * flip * 0.8, gy * flip * 0.8);
	vec2 edge = step(vec2(0.0), at) * step(at, vec2(1.0));
	see = mix(see, thing.rgb, thing.a * edge.x * edge.y);

	see = mix(see, see * see * 1.7, 0.4);          // the renders are soft: a lit room behind glass has deeper shades

	// the frame: round the window, a bar between two panes, one over them where the window is high, a rail at the foot
	float side = size.x * 0.5 - abs(g.x), bar = door ? 0.075 : 0.045;
	float frame = max(shop_bar(side, bar, px), max(shop_bar(size.y - g.y, bar, px), shop_bar(g.y, door ? 0.16 : 0.07, px)));
	if (size.x > 1.75) frame = max(frame, size.x > 2.75 ? shop_bar(abs(abs(g.x) - size.x / 6.0), 0.022, px) : shop_bar(abs(g.x), 0.022, px));
	float over = size.y > 2.7 ? 2.42 : 99.0;
	frame = max(frame, shop_bar(abs(g.y - over), 0.03, px));
	frame = max(frame, smoothstep(SHOP_M.y - 0.06 - px, SHOP_M.y - 0.06 + px, g.y));         // above the room: a panel
	float grip = door ? shop_bar(max(abs(g.x - size.x * 0.5 + 0.17) - 0.0, abs(g.y - 1.05) - 0.28), 0.016, px) : 0.0;
	vec3 metal = paint == 0 ? vec3(0.035, 0.037, 0.040) : paint == 1 ? vec3(0.055, 0.038, 0.028) : paint == 2 ? vec3(0.30, 0.30, 0.30) : vec3(0.012, 0.012, 0.013);
	// where the pane meets the frame a room is darker, and the frame throws a shade on it
	float rim = smoothstep(0.0, 0.10, side - bar) * smoothstep(0.0, 0.14, size.y - g.y - bar);

	float cos_v = clamp(-v.z, 0.0, 1.0), f = 0.10 + 0.90 * pow(1.0 - cos_v, 5.0);
	vec4 street = shop_street(place, g.y, n, r);
	float pane = 1.0 - max(frame, grip);
	float day = 0.54, night = shut ? 0.03 : 1.25;
	vec3 tone = mix(vec3(1.0), vec3(1.0, 0.93, 0.82), lit);       // the eye, used to daylight, sees the same lamps warmer at night
	albedo = mix(metal + 0.45 * grip, see * 0.16 * (1.0 - f) + street.rgb * street.a * f * 0.9, pane);
	glow_out = see * tone * mix(day, night, lit) * (1.0 - f) * mix(0.55, 1.0, rim) * pane
			+ street.rgb * street.a * f * pane * mix(0.65, 0.02, lit);           // by day the houses across stand in the light, the pane often not
	rough = mix(0.42, 0.03, pane);
	spec = mix(0.5, 0.75 * (1.0 - street.a), pane);
}
