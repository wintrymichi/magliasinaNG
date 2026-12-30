// The look of everything in the packages except the ground. Our own shaders and not StandardMaterial3D: setting up one
// of those on a loading thread takes a lock that the main thread wants every frame, and the two can wait for each
// other for ever (docs/lezioni/godot.md).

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
uniform vec3 glow : source_color = vec3(0.0);
uniform vec2 uv_scale = vec2(1.0);

varying vec4 vcol;

void vertex() {
	UV *= uv_scale;
	// repeated things: this one may be too near or too far for this detail level (InstanceChunk.lod)
	if (INSTANCE_CUSTOM.x + INSTANCE_CUSTOM.y > 0.0) {
		float d = distance(MODEL_MATRIX[3].xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
		if (d < INSTANCE_CUSTOM.x || INSTANCE_CUSTOM.y > 0.0 && d >= INSTANCE_CUSTOM.y) VERTEX = vec3(0.0);
		else if (INSTANCE_CUSTOM.z > 0.0) VERTEX *= min(1.0, (INSTANCE_CUSTOM.y - d) / INSTANCE_CUSTOM.z);
	}
	vcol = vec4(1.0);
	if (vertex_colour) {
		// sRGB, as the exporter writes them
		vcol = vec4(mix(pow((COLOR.rgb + 0.055) / 1.055, vec3(2.4)), COLOR.rgb / 12.92, lessThan(COLOR.rgb, vec3(0.04045))), COLOR.a);
	}
}

void fragment() {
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
	AO = orm.r;
	ROUGHNESS = orm.g * roughness_k;
	METALLIC = orm.b * metallic_k;
	SPECULAR = 0.4;
	if (lamps > 0.0 && glow.r > 0.0) EMISSION = glow * lamps * (1.0 - smoothstep(0.10, 0.25, orm.g)) * (0.35 + 2.5 * c.rgb);
	if (has_normal) NORMAL_MAP = texture(normal_tex, UV).rgb;
}
