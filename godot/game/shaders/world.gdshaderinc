// The look of everything in the packages except the ground. Our own shaders and not StandardMaterial3D: setting up one
// of those on a loading thread takes a lock that the main thread wants every frame, and the two can wait for each
// other for ever (docs/lezioni/godot.md).

#include "res://shaders/fade.gdshaderinc"
#include "res://shaders/surface.gdshaderinc"
#include "res://shaders/detail.gdshaderinc"

uniform vec4 tint : source_color = vec4(1.0);
uniform sampler2D albedo_tex : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D orm_tex : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool has_normal = false;
uniform bool has_orm = false;
uniform bool vertex_colour = false;
uniform float roughness_k = 0.9;
uniform float metallic_k = 0.0;
uniform float cutoff = 0.5;
// lights behind the glass (the smooth parts of orm_tex) when the street lamps are on
global uniform float lamps;
// ray traced ambient occlusion (world/occlusion_effect.gd), white without it
global uniform sampler2D rt_ao : hint_default_white, filter_linear, repeat_disable;
uniform vec3 glow : source_color = vec3(0.0);
uniform vec2 uv_scale = vec2(1.0);
uniform int surface = -1;              // the kind of detail.gdshaderinc, set by world/surfaces.gd; -1: none
uniform bool slope_earth = false;      // steep parts are the side of a road and show earth

// the player's choices: how far the verge grass goes, and where the detail levels change (InstanceChunk.apply)
global uniform float grass;
global uniform float detail;

// drawn up to so many metres from the car (whole tiles), 0: no end. Of repeated things in INSTANCE_CUSTOM.w
instance uniform float last = 0.0;
// a whole mesh with detail levels: its middle (w 1), and from where to where this level is drawn
instance uniform vec4 whole = vec4(0.0);
instance uniform vec2 whole_span = vec2(0.0);

varying vec4 vcol;
varying flat vec3 change;              // how far the coarser level has come, how far this one has gone, last
varying vec2 rel;
varying vec3 place;

void vertex() {
	UV *= uv_scale;
	// repeated things: this one may be too near or too far for this detail level (InstanceChunk.lod)
	change = vec3(1.0, 0.0, max(last, INSTANCE_CUSTOM.w));
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	rel = place.xz - MAIN_CAM_INV_VIEW_MATRIX[3].xz;
	if (INSTANCE_CUSTOM.x + INSTANCE_CUSTOM.y > 0.0) {
		float d = distance(MODEL_MATRIX[3].xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
		vec2 span = INSTANCE_CUSTOM.xy * (INSTANCE_CUSTOM.z > 0.0 ? grass : detail);
		if (INSTANCE_CUSTOM.z > 0.0) {
			VERTEX *= clamp((span.y - d) / INSTANCE_CUSTOM.z, 0.0, 1.0);
		} else {
			// a tenth of the distance before and behind the change, both levels are there (InstanceChunk.apply)
			if (span.x > 0.0) change.x = smoothstep(span.x * 0.9, span.x * 1.1, d);
			if (span.y > 0.0) change.y = smoothstep(span.y * 0.9, span.y * 1.1, d);
			if (change.x <= 0.0 || change.y >= 1.0) VERTEX = vec3(0.0);
		}
	}
	if (whole.w > 0.0) {
		float d = distance((MODEL_MATRIX * vec4(whole.xyz, 1.0)).xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
		if (whole_span.x > 0.0) change.x = smoothstep(whole_span.x * detail * 0.9, whole_span.x * detail * 1.1, d);
		if (whole_span.y > 0.0) change.y = smoothstep(whole_span.y * detail * 0.9, whole_span.y * detail * 1.1, d);
	}
	vcol = vec4(1.0);
	if (vertex_colour) {
		// sRGB, as the exporter writes them
		vcol = vec4(mix(pow((COLOR.rgb + 0.055) / 1.055, vec3(2.4)), COLOR.rgb / 12.92, lessThan(COLOR.rgb, vec3(0.04045))), COLOR.a);
	}
}

void fragment() {
	if (change.x < 1.0 || change.y > 0.0 || change.z > 0.0) {
		float g = fade_grain(FRAGCOORD.xy);
		if (g < change.y || g >= change.x || change.z > 0.0 && g < tile_fade(rel, change.z)) discard;
	}
	vec4 c = texture(albedo_tex, UV) * tint * vcol;
	ALBEDO = c.rgb;
#ifdef SCISSOR
	ALPHA = c.a;
	ALPHA_SCISSOR_THRESHOLD = cutoff;
	ALPHA_ANTIALIASING_EDGE = 0.3;
	ALPHA_TEXTURE_COORDINATE = UV * vec2(textureSize(albedo_tex, 0));
#endif
#ifdef BLEND
	ALPHA = c.a;
#endif
	vec3 orm = has_orm ? texture(orm_tex, UV).rgb : vec3(1.0);
	AO = orm.r * texture(rt_ao, SCREEN_UV).r;
	ROUGHNESS = orm.g * roughness_k;
	METALLIC = orm.b * metallic_k;
	SPECULAR = 0.4;
	if (lamps > 0.0 && glow.r > 0.0) EMISSION = glow * lamps * (1.0 - smoothstep(0.10, 0.25, orm.g)) * (0.35 + 2.5 * c.rgb);
	vec3 flat_n = NORMAL;
	if (surface >= 0 && surface_on > 0.0) {
		vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
		vec3 colour = ALBEDO;
		float rough = ROUGHNESS;
#ifdef BLEND
		if (surface == EDGE) {
			float a;
			edge_add(place, UV.x, length(VERTEX), n, colour, rough, a);
			ALPHA = a;
		}
#else
		if (surface == PAINT) {
			paint_add(place, length(VERTEX), n, colour, rough);
		} else {
			if (slope_earth && n.y > 0.5) {
				// the slope from the edge of the asphalt down to the ground wears the road's material
				float lip = 1.0 - smoothstep(0.935, 0.965, n.y);
				vec2 px = dFdx(place.xz), py = dFdy(place.xz);
				colour = mix(colour, verge_colour(0.45 + 1.6 * cloud_at(place.xz, 2.0, px, py), 1.0), lip);
			}
			surface_add(surface, place, length(VERTEX), n, colour, rough);
			if (surface == 0) SPECULAR = 0.2;          // asphalt: rough down into its pores, or it is white against the sun
		}
#endif
		ALBEDO = colour;
		ROUGHNESS = rough;
		NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	}
	if (has_normal) {
		// what NORMAL_MAP does, written out: the wet road needs the normal
		vec2 t = texture(normal_tex, UV).rg * 2.0 - 1.0;
		NORMAL = normalize(TANGENT * t.x + BINORMAL * t.y + NORMAL * sqrt(max(0.0, 1.0 - dot(t, t))));
	}
#ifdef SCISSOR
	ALBEDO *= 1.0 - 0.28 * wet;
#else
	if (wet > 0.0) {
		vec3 al = ALBEDO, n = NORMAL;
		float ro = ROUGHNESS, sp = SPECULAR;
		make_wet(place.xz, dot(flat_n, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz), flat_n, 1.0, al, ro, n, sp);
		ALBEDO = al; ROUGHNESS = ro; NORMAL = n; SPECULAR = sp;
	}
#endif
}
