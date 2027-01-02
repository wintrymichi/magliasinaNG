// The falling rain (world/weather.gd): one mesh of streaks, each with a place of its own in a box that goes along with the camera.
// A drop stays where it is in the world while the box moves over it, and comes in again on the other side.
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, specular_disabled;
#include "res://shaders/rain.gdshaderinc"

uniform vec3 box = vec3(24.0, 16.0, 24.0);     // m; 384 is a multiple of x and z
uniform vec3 middle;                   // of the box, in the scene
uniform vec3 fallen;                   // how far the rain has come, wrapped by the box
uniform vec3 speed;                    // m/s, of the rain as the camera sees it
uniform mat4 car_in;                   // from the scene into the car
uniform float amount = 1.0;            // 0 to 1, the share of the streaks that is drawn
uniform float wide = 0.0022;           // m
uniform float strong = 1.0;            // more where the picture is put together from the last ones (TAA, FSR 2): a streak is in one of them only

varying float seen;

void vertex() {
	vec3 low = middle - box * 0.5;
	vec3 p = mod(VERTEX * box + fallen - low, box) + low;
	vec3 eye = CAMERA_POSITION_WORLD;
	vec3 to = p - eye;
	float far = length(to);
	vec3 in_car = abs((car_in * vec4(p, 1.0)).xyz - vec3(0.0, 0.75, 0.05));
	vec3 rim = abs(p - middle) / (box * 0.5);
	float edge = max(rim.x, max(rim.y, rim.z));
	seen = (1.0 - smoothstep(0.75, 1.0, edge)) * smoothstep(0.35, 1.2, far);
	if (UV2.x > amount || roof_at(p.xz) > p.y || all(lessThan(in_car, vec3(0.86, 0.72, 2.15)))) seen = 0.0;
	// as long as its way while the shutter is open, and never thinner than a pixel: paler instead
	vec3 along = speed * 0.020;
	float len = clamp(length(along), 0.10, 1.1);
	along = normalize(along) * len;
	float px = far * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	float w = max(wide * strong, px * (strong > 1.0 ? 1.8 : 1.1));
	seen *= clamp(wide * strong / w * 1.6, 0.05, 1.0) * mix(1.0, 0.75, smoothstep(0.2, 1.1, len));
	vec3 across = normalize(cross(along, to) + vec3(1e-5, 0.0, 0.0));
	VERTEX = seen > 0.0 ? p + across * (UV.x - 0.5) * w + along * (UV.y - 0.5) : vec3(0.0, -1e6, 0.0);
	NORMAL = vec3(0.0, 1.0, 0.0);
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(VERTEX, 1.0);
	VERTEX = (VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	NORMAL = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
}

void fragment() {
	ALBEDO = vec3(0.85, 0.90, 1.0);
	ROUGHNESS = 1.0;
	float side = 1.0 - abs(UV.x * 2.0 - 1.0), end = 1.0 - abs(UV.y * 2.0 - 1.0);
	ALPHA = seen * smoothstep(0.0, 0.6, side) * smoothstep(0.0, 0.5, end) * min(0.62 * strong, 1.0);
}

// water has no side in the shade: it takes the light of lamps and headlights from anywhere, most when one looks towards them
void light() {
	float on = dot(-LIGHT, VIEW);
	DIFFUSE_LIGHT += LIGHT_COLOR * ATTENUATION * (LIGHT_IS_DIRECTIONAL ? 0.10 : 0.10 + 0.55 * pow(max(on, 0.0), 6.0) + 0.10 * max(-on, 0.0));
}
