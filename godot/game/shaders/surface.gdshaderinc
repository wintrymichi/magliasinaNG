// The road and everything else that looks up, after rain (Graphics' road): damp ground is darker and shines a little, puddles
// lie where it is flat. Read after a material has said what it is; dry, it does nothing.

global uniform float wet;                            // 0 dry, 0.5 damp, 1 wet
global uniform sampler2D surface_noise : filter_linear_mipmap, repeat_enable;      // see daylight.gd: b, wide spots

#include "res://shaders/rain.gdshaderinc"

// `place`: east and north in the scene, which jumps only by whole tiles of 384 m; `open_`: 0 under a roof (open_sky); `up`, `flat_n`: the normal of the mesh,
// up part in the world and whole in view space; `hard`: 1 where water can stand (roads, concrete), 0 where it seeps away
void make_wet(vec2 place, float open_, float up, vec3 flat_n, float hard, inout vec3 albedo, inout float rough, inout vec3 n, inout float spec) {
	float k = wet * open_ * smoothstep(0.25, 0.8, up);
	if (k <= 0.0) return;
	vec2 p = place / 384.0;
	float spots = texture(surface_noise, p * 9.0).b * 0.65 + texture(surface_noise, p.yx * 31.0).b * 0.35;
	// how high the water stands: more in the hollows, none on slopes
	// the puddles grow from the deepest spots outwards
	float level = (1.0 - wet) * 1.2;
	float pool = open_ * hard * smoothstep(0.985, 0.998, up) * smoothstep(0.57 + level, 0.64 + level, spots) * step(0.75, wet);
	float porous = smoothstep(0.3, 0.7, rough);
	float damp = k * mix(0.75 + 0.5 * spots, 1.0, wet);
	albedo *= mix(1.0, mix(0.80, mix(0.68, 0.36, hard), porous), clamp(damp, 0.0, 1.0));
	rough = mix(rough, mix(min(rough, 0.62), min(rough, 0.24), hard), clamp(damp, 0.0, 1.0));
	rough = mix(rough, 0.05, pool);
	n = normalize(mix(n, flat_n, max(pool, 0.6 * k * hard)));
	spec = mix(spec, 0.30, pool);
}
