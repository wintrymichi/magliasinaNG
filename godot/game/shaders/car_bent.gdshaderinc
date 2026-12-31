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
uniform sampler3D dmg_cage : filter_linear, repeat_disable;
uniform float dmg_paint = 0.0;
instance uniform vec4 dmg_x = vec4(1.0, 0.0, 0.0, 0.0);
instance uniform vec4 dmg_y = vec4(0.0, 1.0, 0.0, 0.0);
instance uniform vec4 dmg_z = vec4(0.0, 0.0, 1.0, 0.0);
varying vec4 dmg_v;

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

vec3 dmg_at(vec3 p) {
	vec3 d = textureLod(dmg_cage, ((p - vec3(-1.0800, 0.0000, -2.3500)) / vec3(2.1600, 1.6200, 4.7000) * (vec3(9.0, 6.0, 17.0) - 1.0) + 0.5) / vec3(9.0, 6.0, 17.0), 0.0).xyz;
	// sheet metal folds where it is pushed
	float l = length(d);
	return d + (l > 0.015 ? d * 0.35 * dmg_noise(p * 7.0) + vec3(0.05, 0.05, 0.05) * l * dmg_noise(p * 15.0 + 7.0) : vec3(0.0));
}

void vertex() {
	UV = UV * uv_scale + uv_offset;
	vec4 dmg_p4 = vec4(VERTEX, 1.0);
	vec3 dmg_p = vec3(dot(dmg_x, dmg_p4), dot(dmg_y, dmg_p4), dot(dmg_z, dmg_p4));
	vec3 dmg_d = dmg_at(dmg_p);
	dmg_v = vec4(dmg_p, length(dmg_d));
	if (dmg_v.w > 0.001) {
		mat3 dmg_m = transpose(mat3(dmg_x.xyz, dmg_y.xyz, dmg_z.xyz));
		mat3 dmg_i = inverse(dmg_m);
		vec3 dmg_n = normalize(transpose(dmg_i) * NORMAL);
		vec3 dmg_t = normalize(cross(dmg_n, abs(dmg_n.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0)));
		vec3 dmg_b = cross(dmg_n, dmg_t);
		vec3 dmg_t2 = dmg_t * 0.05 + dmg_at(dmg_p + dmg_t * 0.05) - dmg_d;
		vec3 dmg_b2 = dmg_b * 0.05 + dmg_at(dmg_p + dmg_b * 0.05) - dmg_d;
		vec3 dmg_c = cross(dmg_t2, dmg_b2);
		if (dot(dmg_c, dmg_c) > 1e-9) {
			NORMAL = normalize(transpose(dmg_m) * normalize(dmg_c));
		}
		VERTEX += dmg_i * dmg_d;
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
	if (has_normal_map) {
		NORMAL_MAP = texture(normal_map, UV).rgb;
		NORMAL_MAP_DEPTH = normal_scale;
	}
	EMISSION = emission.rgb * texture(emission_map, UV).rgb * emission_energy;
	CLEARCOAT = clearcoat;
	CLEARCOAT_ROUGHNESS = clearcoat_roughness;
#ifdef BLEND
	ALPHA = a.a;
#endif
	if (dmg_paint > 0.0 && dmg_v.w > 0.01) {
		float dmg_s = dmg_paint * smoothstep(0.05, 0.30, dmg_v.w) * smoothstep(0.25, 0.75, dmg_noise(dmg_v.xyz * vec3(16.0, 75.0, 16.0)) * 0.7
				+ dmg_noise(dmg_v.xyz * 7.0) * 0.5 + dmg_v.w);
		ALBEDO = mix(ALBEDO, ALBEDO * 0.35 + 0.035, dmg_s * 0.8);
		ROUGHNESS = mix(ROUGHNESS, 0.65, dmg_s);
	}
}
