#include "res://shaders/light_field.gdshaderinc"
// The car's materials, bent by its cage (car/car_cage.gd). The numbers in dmg_at are CarCage.LO, HI - LO and N.
#include "res://shaders/rain.gdshaderinc"
global uniform vec4 day_light : source_color;
uniform vec4 albedo : source_color = vec4(1.0);
uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic, hint_default_white;
uniform float roughness = 0.5;
uniform sampler2D roughness_map : filter_linear_mipmap_anisotropic, hint_default_white;
uniform vec4 roughness_channel = vec4(1.0, 0.0, 0.0, 0.0);
uniform float metallic = 0.0;
uniform sampler2D metallic_map : filter_linear_mipmap_anisotropic, hint_default_white;
uniform vec4 metallic_channel = vec4(1.0, 0.0, 0.0, 0.0);
uniform float specular = 0.5;
uniform bool has_normal_map = false;
uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic;
uniform float normal_scale = 1.0;
uniform vec4 emission : source_color = vec4(0.0, 0.0, 0.0, 1.0);
uniform sampler2D emission_map : source_color, filter_linear_mipmap_anisotropic, hint_default_white;
uniform float emission_energy = 0.0;
uniform float clearcoat = 0.0;
uniform float clearcoat_roughness = 0.1;
uniform vec2 uv_scale = vec2(1.0);
uniform vec2 uv_offset = vec2(0.0);
uniform bool vertex_colour = false;
uniform sampler3D dmg_cage : filter_nearest, repeat_disable;
uniform float dmg_paint = 0.0;
global uniform float car_mirror;
uniform float flake = 0.0;                    // metal grains in the paint
uniform float thin = 0.0;                     // width in m of the gap between two panels that this material fills
uniform vec4 beside : source_color = vec4(0.0, 0.0, 0.0, 1.0);        // the paint on both sides of it
instance uniform vec4 dmg_x = vec4(1.0, 0.0, 0.0, 0.0);
instance uniform vec4 dmg_y = vec4(0.0, 1.0, 0.0, 0.0);
instance uniform vec4 dmg_z = vec4(0.0, 0.0, 1.0, 0.0);
instance uniform float dmg_give = 1.0;        // the cabin's things go along less, and without folds
uniform float dmg_on = 0.0;                   // 0: a whole car, nothing to work out
varying vec4 dmg_v;                           // the place in the car, how far it is pushed
varying vec3 dmg_n;                           // the normal of the whole car, in the car's axes

float dmg_noise(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	vec4 a = vec4(0.0, 57.0, 113.0, 170.0) + dot(i, vec3(1.0, 57.0, 113.0));
	vec4 b = fract(sin(a) * 43758.5453);
	vec4 c = fract(sin(a + 1.0) * 43758.5453);
	vec4 m = mix(b, c, f.x);
	vec2 n = mix(m.xz, m.yw, f.y);
	return mix(n.x, n.y, f.z) * 2.0 - 1.0;
}

// Sheet metal does not wave, it folds: flat fields 20 to 30 cm wide with sharp lines between them. 0 to 1; CarCage.fold() is the same.
float dmg_fold(vec3 p) {
	p += 0.05 * sin(p.yzx * 3.7 + 1.0);
	vec3 t = abs(fract(vec3(dot(p, vec3(0.7, 1.3, 1.5)), dot(p, vec3(-1.1, 0.7, 1.2)), dot(p, vec3(1.0, -1.6, 0.6))) + vec3(0.13, 0.57, 0.31)) - 0.5) * 2.0;
	return max(min(t.x, t.y), t.z * 0.8);
}

// The push at a place and how it changes along x, y and z: smooth between the points of the cage, no lines along its grid.
vec3 dmg_at(vec3 p, out mat3 j) {
	const vec3 per = (vec3(9.0, 6.0, 17.0) - 1.0) / vec3(2.1600, 1.6200, 4.7000);
	vec3 g = clamp((p - vec3(-1.0800, 0.0000, -2.3500)) * per, vec3(0.0), vec3(8.0, 5.0, 16.0));
	vec3 at = floor(g + 0.5);
	vec3 f = g - at;
	mat3 w = mat3(0.5 * (0.5 - f) * (0.5 - f), 0.75 - f * f, 0.5 * (0.5 + f) * (0.5 + f));
	mat3 v = mat3(f - 0.5, -2.0 * f, f + 0.5);
	vec3 d = vec3(0.0);
	j = mat3(vec3(0.0), vec3(0.0), vec3(0.0));
	for (int z = 0; z < 3; z++) for (int y = 0; y < 3; y++) for (int x = 0; x < 3; x++) {
		vec3 c = texelFetch(dmg_cage, clamp(ivec3(at) + ivec3(x, y, z) - 1, ivec3(0), ivec3(8, 5, 16)), 0).xyz;
		d += c * w[x].x * w[y].y * w[z].z;
		j[0] += c * v[x].x * w[y].y * w[z].z;
		j[1] += c * w[x].x * v[y].y * w[z].z;
		j[2] += c * w[x].x * w[y].y * v[z].z;
	}
	j[0] *= per.x;
	j[1] *= per.y;
	j[2] *= per.z;
	float deep = length(d);
	float much = dmg_give < 1.0 ? 0.0 : 0.30 * smoothstep(0.02, 0.12, deep);
	if (much > 0.0) {
		float s = dmg_fold(p);
		const float e = 0.004;
		vec3 ds = vec3(dmg_fold(p + vec3(e, 0.0, 0.0)), dmg_fold(p + vec3(0.0, e, 0.0)), dmg_fold(p + vec3(0.0, 0.0, e))) - s;
		j = j * (1.0 + much * (s - 0.5)) + outerProduct(d, ds / e * much);
		d *= 1.0 + much * (s - 0.5);
	}
	j *= dmg_give;
	return d * dmg_give;
}

// What becomes of a normal when the places are pushed so.
vec3 dmg_turn(mat3 j, vec3 n) {
	mat3 f = mat3(1.0) + j;
	vec3 m = mat3(cross(f[1], f[2]), cross(f[2], f[0]), cross(f[0], f[1])) * n;
	return dot(m, m) > 1e-8 ? normalize(m) : n;
}

#ifdef NEEDLE
// The needles of the two large dials turn round the dials' middles (CarBody.DIALS); the small one between them stands still.
uniform vec3 dial_at = vec3(-0.44, 0.92, -0.5);        // the middle of the left one, in the mesh
uniform vec3 dial_next = vec3(0.16, 0.05, 0.0);        // how far to the right the other one is, the radius
uniform vec2 dial_turn = vec2(0.0);                    // radians to the right from where the model has them

vec3 needle_turn(vec3 v, vec3 at, float by) {
	const vec3 axis = vec3(0.0, 0.2419, 0.9703);       // the dials lean back by 14 degrees
	vec3 q = v - at;
	float c = cos(by);
	float s = -sin(by);
	return q * c + cross(axis, q) * s + axis * dot(axis, q) * (1.0 - c);
}
#endif

#ifdef MIRROR
// What a mirror shows is drawn here and not the world a second time: the road one comes from, its verges, woods and the sky.
global uniform float lamps;
uniform vec3 road = vec3(0.0);                         // m driven, how the road bends behind the car (1/m), the car's heading
uniform float glass_y = 1.295;                          // the middle of the cabin's mirror
varying vec2 glass_at;                                 // -1 to 1 over the glass

vec3 behind(vec2 at, float side) {
	// the door mirrors look a little outwards and see wider
	vec3 d = normalize(vec3(at.x * (side == 0.0 ? 0.22 : 0.30) + side * 0.16, at.y * (side == 0.0 ? 0.055 : 0.17) - (side == 0.0 ? 0.012 : 0.045), 1.0));
	// with a low sun nearly all light comes from the sky, which is brighter than what reaches level ground
	float dusk = smoothstep(0.03, 0.09, day_light.a);
	vec3 light = day_light.rgb * day_light.a + vec3(0.0045, 0.0050, 0.0060) + vec3(0.13, 0.15, 0.18) * dusk;
	float way = atan(d.x, d.z) + road.z;
	float woods = 0.040 + 0.018 * sin(way * 9.0 + 1.0) + 0.012 * sin(way * 23.0) + 0.006 * sin(way * 71.0 + 2.0);
	float hills = 0.075 + 0.035 * sin(way * 3.0 + 0.5) + 0.012 * sin(way * 11.0);
	vec3 sky = mix(vec3(0.62, 0.68, 0.74), vec3(0.20, 0.34, 0.60), clamp(d.y * 4.0, 0.0, 1.0)) * (day_light.a * 0.55 + 0.010 + 0.30 * dusk);
	vec3 far = mix(vec3(0.030, 0.045, 0.028) * light, sky, 0.30);
	// in rain the sky behind is as grey as the one in front, the woods are pale with haze
	float grey = smoothstep(0.0, 0.25, rain_fall.x);
	sky = mix(sky, vec3(0.50, 0.53, 0.57) * (day_light.a * 0.5 + 0.006 + 0.10 * dusk) * (1.0 - 0.35 * rain_fall.x), grey);
	far = mix(far, sky, 0.60 * grey);
	float soft = fwidth(d.y) + 0.002;
	vec3 c = mix(far, sky, smoothstep(hills - soft, hills + soft, d.y));
	c = mix(mix(mix(vec3(0.030, 0.045, 0.018), vec3(0.030, 0.034, 0.028), grey) * light, sky, 0.35 * grey), c, smoothstep(woods - soft, woods + soft, d.y));
	if (d.y < -0.004) {
		float z = 1.15 / -d.y * d.z;
		float x = side * 0.95 + d.x / -d.y * 1.15 - road.y * z * min(z, 60.0) * 0.5;
		float w = fwidth(x) + 0.02;
		float on = smoothstep(-5.3 - w, -5.3 + w, x) * (1.0 - smoothstep(1.9 - w, 1.9 + w, x));
		vec3 ground = mix(mix(vec3(0.060, 0.080, 0.032), vec3(0.046, 0.052, 0.036), grey), vec3(0.105, 0.105, 0.108), on);
		float thin_ = min(1.0, 0.12 / w);
		float dash_ = mix(smoothstep(0.0, 0.05, 0.33 - abs(fract((z - road.x) / 9.0) - 0.5)), 0.5, smoothstep(40.0, 90.0, z));
		float lines_ = (1.0 - smoothstep(0.06, 0.06 + w, abs(x + 1.75))) * dash_ + 1.0 - smoothstep(0.06, 0.06 + w, abs(x - 1.65));
		ground = mix(ground, vec3(0.55), clamp(lines_, 0.0, 1.0) * thin_ * on);
		// the red of the own rear lamps on the asphalt
		vec3 lit = light + vec3(0.10, 0.006, 0.004) * lamps * exp(-z / 5.0) * exp(-x * x * 0.25);
		// a wet road is dark and has the sky in it, the more the flatter one looks
		vec3 soaked = ground * lit * mix(1.0, on > 0.5 ? 0.5 : 0.7, grey) + sky * grey * on * 0.45 * exp(d.y * 14.0) + vec3(0.10, 0.006, 0.004) * lamps * 0.25 * grey * on * exp(-x * x) * exp(-z / 14.0);
		c = mix(soaked, c, smoothstep(mix(60.0, 25.0, grey), mix(260.0, 140.0, grey), z));
	}
	c = mix(c, vec3(0.94, 1.0, 1.05) * dot(c, vec3(0.25, 0.65, 0.10)), 0.85 * grey);
	return c;
}
#endif

// Drops that stand on paint and glass: xy how far their face leans, z 1 inside one. `p` in m on the surface, `k` how many of them.
vec3 drops_on(vec2 p, float size, float k, float turn, float grown) {
	vec2 g = p / size, cell = floor(g);
	float h = rain_hash(cell + turn * 17.3);
	if (h > k) return vec3(0.0);
	float r = mix(0.16, 0.42, rain_hash(cell + turn * 9.1 + 40.0)) * grown;
	vec2 d = g - cell - 0.5 - (0.48 - r) * (vec2(rain_hash(cell + turn + 3.0), rain_hash(cell + turn + 71.0)) * 2.0 - 1.0);
	float q = length(d) / r;
	return q < 1.0 ? vec3(d / r, smoothstep(1.0, 0.8, q)) : vec3(0.0);
}

#ifdef BLEND
// The windscreen: what the two wipers left. x: how full of drops it is at `p` (across, up the glass from the wipers' axles), y: 1 on a
// blade, z: a number that changes with each sweep.
const float SWEEP = 0.9;                       // s, there and back
const float WIDE = 1.85;                       // rad
vec3 wiped(vec2 p) {
	vec3 back = vec3(1.0, 0.0, 0.0);
	if (rain_fall.w <= 0.0) return back;
	float t = mod(rain_fall.y, rain_fall.w), turn = floor(rain_fall.y / rain_fall.w);
	float now_ = t < SWEEP ? WIDE * 0.5 * (1.0 - cos(TAU * t / SWEEP)) : 0.0;
	for (int i = 0; i < 2; i++) {
		vec2 d = p - vec2(i == 0 ? -0.02 : 0.56, 0.0);
		float r = length(d), a = atan(d.y, -d.x);
		if (r < 0.10 || r > (i == 0 ? 0.74 : 0.66) || a < 0.0 || a > WIDE) continue;
		float up_ = SWEEP * acos(clamp(1.0 - 2.0 * a / WIDE, -1.0, 1.0)) / TAU, down_ = SWEEP - up_;
		float since = t > down_ ? t - down_ : t > up_ ? t - up_ : t + rain_fall.w - down_;
		back.x = min(back.x, since * mix(0.06, 0.26, rain_fall.x));
		back.z = turn + (t > down_ ? 0.5 : t > up_ ? 0.25 : -0.5);
		back.y = max(back.y, smoothstep(0.009, 0.006, abs(a - now_) * r));
	}
	return back;
}
#endif

void vertex() {
	UV = UV * uv_scale + uv_offset;
#ifdef NEEDLE
	for (float i = 0.0; i < 2.0; i++) {
		vec3 at = dial_at + vec3(dial_next.x * i, 0.0, 0.0);
		if (abs(VERTEX.x - at.x) < dial_next.y && distance(VERTEX, at) < dial_next.y) {
			float by = i == 0.0 ? dial_turn.x : dial_turn.y;
			VERTEX = at + needle_turn(VERTEX, at, by);
			NORMAL = needle_turn(NORMAL, vec3(0.0), by);
			break;
		}
	}
#endif
#ifdef MIRROR
	// the glass of the cabin's mirror is 21 cm by 5, those on the doors 16 by 9 with their hinge at the inner end
	glass_at = dmg_x.w == 0.0 ? vec2(VERTEX.x / 0.106, (VERTEX.y - glass_y) / 0.024)
			: vec2((VERTEX.x - sign(dmg_x.w) * 0.132) / 0.083, (VERTEX.y - 0.074) / 0.050);
#endif
	dmg_v = vec4(0.0);
	dmg_n = vec3(0.0, 1.0, 0.0);
	if (flake > 0.0 || rain_fall.z > 0.0) {
		dmg_n = vec3(dot(dmg_x.xyz, NORMAL), dot(dmg_y.xyz, NORMAL), dot(dmg_z.xyz, NORMAL));
		dmg_v.xyz = vec3(dot(dmg_x, vec4(VERTEX, 1.0)), dot(dmg_y, vec4(VERTEX, 1.0)), dot(dmg_z, vec4(VERTEX, 1.0)));
	}
	if (dmg_on > 0.0) {
		vec4 p4 = vec4(VERTEX, 1.0);
		mat3 m = transpose(mat3(dmg_x.xyz, dmg_y.xyz, dmg_z.xyz));     // from the mesh to the car
		mat3 back = inverse(m);
		vec3 p = vec3(dot(dmg_x, p4), dot(dmg_y, p4), dot(dmg_z, p4));
		mat3 j;
		vec3 d = dmg_at(p, j);
		dmg_v = vec4(p, length(d));
		dmg_n = normalize(transpose(back) * NORMAL);
		if (dmg_v.w > 0.001) {
			NORMAL = normalize(transpose(m) * dmg_turn(j, dmg_n));
			VERTEX += back * d;
		}
	}
}

void fragment() {
	vec4 a = albedo * texture(albedo_map, UV);
	if (vertex_colour) {
		a *= COLOR;
	}
	ALBEDO = a.rgb;
	ROUGHNESS = roughness * dot(texture(roughness_map, UV), roughness_channel);
	METALLIC = metallic * dot(texture(metallic_map, UV), metallic_channel);
	SPECULAR = specular;
	if (dmg_on > 0.0 && dmg_v.w > 0.001) {
		// a fold is sharper than the triangles are small
		mat3 j;
		dmg_at(dmg_v.xyz, j);
		vec3 n = dmg_turn(j, normalize(dmg_n));
		NORMAL = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(mat3(dmg_x.xyz, dmg_y.xyz, dmg_z.xyz) * n, 0.0)).xyz);
#ifdef TWO
		if (!FRONT_FACING) NORMAL = -NORMAL;
#endif
	}
	if (has_normal_map) {
		// By hand: the engine lights the clear coat with the plain normal of the triangles, and the houses in it got ragged edges.
		vec3 t = vec3(texture(normal_map, UV).rg * 2.0 - 1.0, 0.0);
		t.z = sqrt(max(0.0, 1.0 - dot(t.xy, t.xy)));
		NORMAL = normalize(mix(NORMAL, TANGENT * t.x + BINORMAL * t.y + NORMAL * t.z, normal_scale));
	}
	float px = -VERTEX.z * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);        // metres in one pixel
	if (flake > 0.0) {
		// lit from the front the grains shine, at a slant one looks into the dark between them
		float face = clamp(dot(normalize(NORMAL), VIEW), 0.0, 1.0);
		ALBEDO *= mix(1.0 - 0.30 * flake, 1.0 + 0.95 * flake, face * face);
		METALLIC = mix(METALLIC, mix(0.55, 0.22, car_mirror), flake);      // the clear coat mirrors: the colour under it must stay
		ALBEDO *= 1.0 + 0.5 * car_mirror;
		// The sky is all that the engine mirrors where the screen shows nothing. Below the roofs and hills round the car it would
		// not be seen: there the paint keeps its own dark colour, and the edge between the two is what makes it look wet.
		vec3 back_ = mat3(INV_VIEW_MATRIX) * reflect(-VIEW, normalize(NORMAL));
		float way = atan(back_.z, back_.x);
		float roofs = 0.13 + 0.05 * sin(way * 3.0 + 1.0) + 0.035 * sin(way * 7.0);
		float open_ = smoothstep(roofs - 0.035, roofs + 0.035, back_.y);
		open_ = mix(open_, 1.0, car_mirror);            // it has the true roofs then (world/car_mirror.gd)
		SPECULAR *= mix(0.22, mix(1.25, 0.65, car_mirror), open_);
		METALLIC *= mix(0.55, 1.0, open_);
		float near = clamp(1.6 - px / 0.0012, 0.0, 1.0);
		if (near > 0.0) {
			vec3 g = floor(dmg_v.xyz * 900.0);
			vec3 r = fract(sin(vec3(dot(g, vec3(12.99, 78.23, 37.72)), dot(g, vec3(39.35, 11.13, 83.15)), dot(g, vec3(73.16, 52.24, 9.15)))) * 43758.5453) - 0.5;
			ALBEDO *= 1.0 + near * flake * 1.1 * r.x;
			ROUGHNESS += near * flake * 0.10 * r.y;
		}
	}
	if (thin > 0.0) {
		// a gap narrower than a pixel is hit or missed by chance and draws a dotted line: it gets paler instead
		ALBEDO = mix(beside.rgb * 0.55, ALBEDO + beside.rgb * 0.05, clamp(thin / px, 0.0, 1.0));
		ROUGHNESS = mix(0.4, ROUGHNESS, clamp(thin / px, 0.0, 1.0));
	}
	float gap = flake > 0.0 ? 1.0 - texture(albedo_map, UV).r : 0.0;      // the lines between the panels: nothing shines in them
	if (flake > 0.0) {
		SPECULAR *= 1.0 - gap;
		METALLIC *= 1.0 - gap;
		ROUGHNESS = mix(ROUGHNESS, 0.9, gap);
	}
#ifndef BLEND
	if (flake > 0.0 && rain_fall.z > 0.0) {
		float near = 1.0 - smoothstep(0.0015, 0.0045, px);
		ROUGHNESS = mix(ROUGHNESS, 0.05, rain_fall.z);
		if (near > 0.0) {
			vec3 f = abs(dmg_n);
			bool top = f.y > max(f.x, f.z), side = f.x > f.z;
			vec2 at = top ? dmg_v.xz : side ? dmg_v.zy : dmg_v.xy;
			vec3 b = drops_on(at, 0.011, 0.75 * rain_fall.z, 0.0, 1.0) + drops_on(at + 0.37, 0.006, 0.5 * rain_fall.z, 1.0, 1.0);
			vec3 lean = top ? vec3(b.x, 0.0, b.y) : side ? vec3(0.0, b.y, b.x) : vec3(b.xy, 0.0);
			NORMAL = normalize(NORMAL + (VIEW_MATRIX * MODEL_MATRIX * vec4(mat3(dmg_x.xyz, dmg_y.xyz, dmg_z.xyz) * lean, 0.0)).xyz * 0.6 * near * min(b.z, 1.0));
			METALLIC *= 1.0 - 0.7 * near * min(b.z, 1.0);
			CLEARCOAT_ROUGHNESS = 0.05;
		}
	}
#endif
	EMISSION = emission.rgb * texture(emission_map, UV).rgb * emission_energy;
#ifdef MIRROR
	ALBEDO = vec3(0.0);
	METALLIC = 0.0;
	SPECULAR = 0.0;
	ROUGHNESS = 1.0;
	EMISSION = behind(glass_at, sign(dmg_x.w)) * 0.85;
#endif
	CLEARCOAT = clearcoat * (1.0 - gap);
	CLEARCOAT_ROUGHNESS = clearcoat_roughness;
	if (clearcoat > 0.0 && car_mirror > 0.0) {
		// the rounded edge of a panel is narrower than a pixel and mirrors the sky or not by chance: a row of white dots
		float edge = smoothstep(0.12, 0.55, length(fwidth(normalize(NORMAL))));
		CLEARCOAT *= 1.0 - edge;
		SPECULAR *= 1.0 - 0.8 * edge;
		METALLIC *= 1.0 - edge;
		ROUGHNESS = mix(ROUGHNESS, 0.5, edge);
	}
#ifdef BLEND
	// What glass mirrors does not fade with how little of it one sees: mixed the usual way the clouds in a rear window got a third
	// of their light. Seen from inside they stay pale, or they would lie over the road.
	ALPHA = a.a;
	ALBEDO *= a.a;
	EMISSION *= a.a;
	SPECULAR = FRONT_FACING ? max(SPECULAR, mix(SPECULAR, 0.55, car_mirror)) : SPECULAR * a.a;
	if (rain_fall.z > 0.0 && a.a < 0.9 && dmg_v.y > 0.7) {
		vec3 f = abs(dmg_n);
		bool screen_ = dmg_n.z * (dmg_n.y < 0.0 ? -1.0 : 1.0) < -0.2 && dmg_v.z < 0.3 && f.x < 0.6;
		vec2 at = f.x > 0.6 ? dmg_v.zy : vec2(dmg_v.x, (dmg_v.y - 0.945) / max(sqrt(1.0 - f.y * f.y), 0.3));
		vec3 w = screen_ ? wiped(at) : vec3(1.0, 0.0, 0.0);
		float full = clamp(w.x, 0.0, 1.0) * rain_fall.z;
		float grown = mix(0.35, 1.0, smoothstep(0.0, 0.8, full));       // just after a wiper they are small
		vec3 b = drops_on(at, 0.014, 0.55 * full, w.z, grown);
		if (b.z <= 0.0) b = drops_on(at + 0.31, 0.006, 0.60 * full, w.z + 5.0, grown);
		// from behind the car a drop is smaller than two pixels: no grey noise, only glass that is a little dull
		float fine = 1.0 - smoothstep(0.0012, 0.0030, px);
		b.z *= fine;
		// a drop shows the world on its head: the sky at its foot, the dark road at its top
		vec3 sky_ = day_light.rgb * day_light.a * 0.45 + vec3(0.004, 0.005, 0.007);
		float foot = smoothstep(0.35, -0.75, b.y);
		ALBEDO *= 1.0 - b.z;
		EMISSION += sky_ * mix(0.06, 0.85, foot * foot) * b.z * 0.62;
		ALPHA = mix(ALPHA, 0.62, b.z);
		EMISSION += sky_ * 0.05 * full * (1.0 - fine);
		ALBEDO = mix(ALBEDO, vec3(0.008), w.y);
		EMISSION *= 1.0 - w.y;
		ALPHA = mix(ALPHA, 1.0, w.y);
		ROUGHNESS = mix(ROUGHNESS, 0.6, w.y);
	}
#endif
	if (dmg_paint > 0.0 && dmg_v.w > 0.01) {
		// paint chips along the folds, and what scraped past leaves fine lines
		float chips = smoothstep(0.80, 0.90, dmg_fold(dmg_v.xyz) + 0.09 * dmg_noise(dmg_v.xyz * 60.0) + 0.05 * dmg_noise(dmg_v.xyz * 19.0));
		float lines = smoothstep(0.35, 0.75, dmg_noise(dmg_v.xyz * vec3(7.0, 260.0, 7.0))) * smoothstep(0.0, 0.6, dmg_noise(dmg_v.xyz * 5.0 + 3.0));
		float deep = smoothstep(0.06, 0.25, dmg_v.w);
		ALBEDO = mix(ALBEDO, vec3(0.16, 0.16, 0.165), dmg_paint * deep * max(chips * 0.85, lines * 0.55));
		ROUGHNESS = mix(ROUGHNESS, 0.6, dmg_paint * deep * max(max(chips, lines), 0.35));
		CLEARCOAT *= 1.0 - dmg_paint * deep * max(chips, lines);
	}
	LIGHT_OF_THE_PLACE_DULL((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz)
}
