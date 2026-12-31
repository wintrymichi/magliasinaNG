// The car's materials, bent by its cage (car/car_cage.gd). The numbers in dmg_at are CarCage.LO, HI - LO and N.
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

void vertex() {
	UV = UV * uv_scale + uv_offset;
	dmg_v = vec4(0.0);
	dmg_n = vec3(0.0, 1.0, 0.0);
	if (flake > 0.0) {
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
		NORMAL_MAP = texture(normal_map, UV).rgb;
		NORMAL_MAP_DEPTH = normal_scale;
	}
	float px = -VERTEX.z * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);        // metres in one pixel
	if (flake > 0.0) {
		// lit from the front the grains shine, at a slant one looks into the dark between them
		float face = clamp(dot(normalize(NORMAL), VIEW), 0.0, 1.0);
		ALBEDO *= mix(1.0 - 0.30 * flake, 1.0 + 0.95 * flake, face * face);
		METALLIC = mix(METALLIC, 0.55, flake);
		// The sky is all that the engine mirrors where the screen shows nothing. Below the roofs and hills round the car it would
		// not be seen: there the paint keeps its own dark colour, and the edge between the two is what makes it look wet.
		vec3 back_ = mat3(INV_VIEW_MATRIX) * reflect(-VIEW, normalize(NORMAL));
		float way = atan(back_.z, back_.x);
		float roofs = 0.13 + 0.05 * sin(way * 3.0 + 1.0) + 0.035 * sin(way * 7.0);
		float open_ = smoothstep(roofs - 0.035, roofs + 0.035, back_.y);
		SPECULAR *= mix(0.22, 1.25, open_);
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
	EMISSION = emission.rgb * texture(emission_map, UV).rgb * emission_energy;
	CLEARCOAT = clearcoat;
	CLEARCOAT_ROUGHNESS = clearcoat_roughness;
#ifdef BLEND
	ALPHA = a.a;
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
}
