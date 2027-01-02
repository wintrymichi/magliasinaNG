// The light that comes from everywhere, by the place (world/light_field.gd): how much of the sky a spot sees, and what the ground and
// the walls round it throw back. Without it, or beyond its reach, all shade has the one light of the Environment.

global uniform vec4 light_at;                        // place of the scene's zero in the grid (parts of its side), 1 / its side in m; w 0: off
global uniform vec4 light_middle;                    // x, z of the middle in the scene, m to the edge, width of the soft edge
global uniform vec4 light_all;                       // the Environment's one colour times its share, rgb; w: the sky's share
global uniform int light_there;                       // a bit for each of the 5 x 5 places: its tile has its light
global uniform vec3 light_new;                       // the place whose light has just come, and how far it has faded in
global uniform vec4 light_tune;                      // x: of what is thrown back, y: what is left where no sky is seen, z: how blue the shade is, w: lifts half open places
global uniform sampler2D light_ground : filter_linear, repeat_enable, hint_default_black;
global uniform sampler3D light_a : filter_linear, repeat_enable;
global uniform sampler3D light_b : filter_linear, repeat_enable;
global uniform sampler3D light_c : filter_linear, repeat_enable;

global uniform sampler2D rt_light : filter_nearest, repeat_disable, hint_default_transparent;       // traced (world/ray_light.gd); a: how far away the surface is for which it was made

// The traced light instead of all that, where this pixel has some.
vec4 traced_light(vec4 li, vec2 uv, float away) {
	vec4 rt_here = textureLod(rt_light, uv, 0.0);
	if (rt_here.a <= 0.0 || abs(rt_here.a - away) > 0.05 + away * 0.02) return li;
	float rt_share = smoothstep(220.0, 180.0, away), rt_all = 1.0 - (1.0 - rt_share) * (1.0 - li.a);
	// the grid's alpha may be below 0 (see below): dividing by a small number of the wrong sign made glaring spots where both are mixed, 180 to 220 m away
	if (abs(rt_all) < 0.002) rt_all = 0.002;
	return vec4(((1.0 - rt_share) * li.rgb * li.a + rt_share * rt_here.rgb) / rt_all, rt_all);
}

// `at`, `n` and `mirror` (where a mirror would look) in the scene. Gives what IRRADIANCE and RADIANCE are to be.
void field_light(vec3 at, vec3 n, vec3 mirror, inout vec4 irradiance, inout vec4 radiance) {
	if (light_at.w <= 0.0) return;
	vec2 off = abs(at.xz - light_middle.xy);
	float in_it = clamp((light_middle.z - max(off.x, off.y)) / light_middle.w, 0.0, 1.0);
	if (in_it <= 0.0) return;
	vec3 p = at + n * vec3(2.6, 1.0, 2.6);                     // away from the wall, or the cells inside it count
	vec2 uv = light_at.xy + vec2(p.x, -p.z) * light_at.z;
	ivec2 tile = ivec2(floor(fract(uv) * 4.99999));
	if ((light_there >> (tile.y * 5 + tile.x) & 1) == 0) return;
	if (tile == ivec2(light_new.xy)) in_it *= light_new.z;
	float up = (p.y - textureLod(light_ground, uv, 0.0).r) / 48.0;
	in_it *= smoothstep(1.35, 1.0, up);
	vec3 uvw = vec3(uv, clamp(up, 0.5 / 16.0, 15.5 / 16.0));
	vec4 c = textureLod(light_c, uvw, 0.0);
	if (in_it <= 0.0) return;
	vec4 a = textureLod(light_a, uvw, 0.0), b = textureLod(light_b, uvw, 0.0);
	if (c.w < 0.25) {
		// all cells round it lie inside of something (a thick roof edge): those a little further out
		vec3 q = at + n * vec3(5.6, 4.0, 5.6);
		vec2 uq = light_at.xy + vec2(q.x, -q.z) * light_at.z;
		vec3 uvq = vec3(uq, clamp((q.y - textureLod(light_ground, uq, 0.0).r) / 48.0, 0.5 / 16.0, 15.5 / 16.0));
		float more = 0.3 * (1.0 - c.w * 4.0);
		c += textureLod(light_c, uvq, 0.0) * more;
		a += textureLod(light_a, uvq, 0.0) * more;
		b += textureLod(light_b, uvq, 0.0) * more;
	}
	float known = smoothstep(0.0, 0.05, c.w), k = 1.0 / max(c.w, 0.01);
	a = mix(vec4(0.2, 0.5, 0.5, 0.5), a * k, known);                                 // nothing known there either: a dim corner, not the open sky
	// A tunnel: metres below the ground. The grid begins at the ground and would give it the light of the meadow over it.
	float deep = smoothstep(3.0, 6.0, -up * 48.0);
	a = mix(a, vec4(0.08, 0.5, 0.5, 0.5), deep);
	b *= k * known * (1.0 - deep);
	vec3 to_sky = (a.yzw - 0.5) * 2.0, from = (c.xyz * k * 2.0 - 1.0) * 2.0 * known;
	vec3 e = vec3(n.x, -n.z, n.y), m = vec3(mirror.x, -mirror.z, mirror.y);         // the grid's axes: east, north, up
	// How much of what is thrown back reaches this side: level ground gets nothing of the ground round it.
	float side = max(1.0 + dot(from, e), 0.0);
	vec3 back = light_tune.x * b.rgb * side;
	// The Environment's light is made for a level spot in the open, and there it stays as it is. Places that are half open are lifted (the eye,
	// the sunlit town further off), what sees no sky keeps a little.
	float raw = clamp(a.x + dot(to_sky, e), 0.0, 1.0);
	float sky = min(mix(light_tune.y, 1.0, raw * (1.0 + light_tune.w) / (1.0 + light_tune.w * raw)) + b.a * light_tune.x * side, 1.0);
	// By day a large part of that light is one colour that stands for lit ground and walls (light_all). In the shade the grid knows those
	// itself: there the sky, which is blue, takes that colour's place; not where hardly any is seen.
	float blue = light_tune.z * 4.0 * raw * (1.0 - raw), share = max(light_all.w, 0.25);
	float keep = sky * (1.0 - blue + blue / share);
	// The engine does mix(its light, IRRADIANCE.rgb, IRRADIANCE.a), also with an alpha below 0: this gives its light * keep + add.
	vec3 add = back - light_all.rgb * sky * blue / share;
	float alpha = abs(1.0 - keep) < 0.002 ? 0.002 : 1.0 - keep;
	irradiance = vec4(add / alpha, alpha * in_it);
	// A mirror in the shade shows sky only as far as it is open there, else the walls: what they throw back, of the sun and of the sky.
	float open = clamp(a.x * 2.0 * clamp(0.5 + m.z, 0.0, 1.0) + 1.5 * dot(to_sky, m) * 0.5 + 0.1, 0.0, 1.0);
	radiance = vec4(light_tune.x * (b.rgb + b.a * light_all.rgb), (1.0 - open) * in_it);
}

// At the end of fragment(): NORMAL is the last one. Each on one line: a clone with Windows line ends breaks a "\" at the end of one.
#define LIGHT_OF_THE_PLACE(at) { vec4 li = vec4(0.0), lr = vec4(0.0); vec3 ln = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz; field_light(at, ln, reflect(-(INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz, ln), li, lr); IRRADIANCE = traced_light(li, SCREEN_UV, -VERTEX.z); RADIANCE = lr; }
// The same for what mirrors more than the sky (the player's car with its CarMirror).
#define LIGHT_OF_THE_PLACE_DULL(at) { vec4 li = vec4(0.0), lr = vec4(0.0); vec3 ln = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz; field_light(at, ln, ln, li, lr); IRRADIANCE = traced_light(li, SCREEN_UV, -VERTEX.z); }
