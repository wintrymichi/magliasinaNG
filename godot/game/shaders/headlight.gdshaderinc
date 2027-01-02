// The high beam must reach the asphalt at 100 m, which it only grazes; a wall at 50 m takes the same light full on and became a white
// shape without windows. An eye looks past that, a picture cannot: what stands upright in the high beam gives back less, the more the
// more it gets, so that its colour and its windows stay (world/night_lights.gd).
global uniform sampler2D headlight_map : source_color, filter_linear, repeat_disable;     // NightLights.beam(true)
global uniform vec4 headlight_at;      // the lamp's place in the scene, its energy; 0: no high beam
global uniform vec4 headlight_to;      // where it points to, its range

const float GLARE = 0.80;              // the most light an upright thing gives back of it, for a white wall

// `n`: the smooth normal in the scene's axes. How much of its colour is left, 1 outside the beam.
float in_beam(vec3 place, vec3 n) {
	if (headlight_at.w <= 0.0) return 1.0;
	vec3 to = place - headlight_at.xyz;
	float ahead = dot(to, headlight_to.xyz);
	float far_m = length(to);
	if (ahead < 1.0 || far_m > headlight_to.w) return 1.0;
	vec3 right = normalize(cross(headlight_to.xyz, vec3(0.0, 1.0, 0.0)));
	vec2 at = vec2(dot(to, right), -dot(to, cross(right, headlight_to.xyz))) / (ahead * 1.11061);          // tan of 48 degrees
	if (max(abs(at.x), abs(at.y)) > 1.0) return 1.0;
	float end = far_m / headlight_to.w;
	end = max(1.0 - end * end * end * end, 0.0);
	float light = headlight_at.w * textureLod(headlight_map, at * 0.5 + 0.5, 0.0).r * pow(far_m, -0.7) * end * end;
	light *= 1.0 - pow(max((1.0 - ahead / far_m) / 0.33087, 1e-4), 0.35);                 // the engine's fall-off to the edge of the cone
	float upright = 1.0 - smoothstep(0.5, 0.85, n.y);
	return 1.0 / (1.0 + upright * light * max(dot(n, -to) / far_m, 0.0) / GLARE);
}
