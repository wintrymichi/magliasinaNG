// Fog that drifts in banks over the ground (world/daylight.gd). The engine's own volumetric fog lights it: every street lamp, headlight and
// lit sign near the car gives it its colour, and the sun throws beams through it.
shader_type fog;

uniform sampler3D banks : filter_linear, repeat_enable;     // R: soft noise
uniform vec3 at;                       // what to add to the scene's place to get the true one, wrapped, with the drift of the wind
uniform float ground = 0.0;            // m, about the road's height
uniform float amount = 0.02;           // density in the middle of a bank
uniform float height = 14.0;           // m over the ground where a third is left

void fog() {
	vec3 p = (WORLD_POSITION + at) / vec3(160.0, 60.0, 160.0);     // both lengths go into the pattern of 24 km
	float n = texture(banks, p).r * 0.65 + texture(banks, p * vec3(3.0, 2.0, 3.0) + vec3(0.37, 0.0, 0.71)).r * 0.35;
	float h = max(WORLD_POSITION.y - ground, 0.0);
	// the tops of the banks are torn: higher up only the thickest parts are left
	float bank = smoothstep(0.46, 0.66, n + 0.06 - 0.010 * h);
	DENSITY = amount * bank * exp(-h / height);
	ALBEDO = vec3(0.92);
}
