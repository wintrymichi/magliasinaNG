#[compute]
#version 450
// The light grid, step 3: does the sun reach a cell? Houses, trees and the hills as far as the grid goes.
layout(local_size_x = 8, local_size_y = 8) in;
layout(push_constant) uniform P {
	vec4 sun;                // towards it: east, north, up
	ivec2 slot;
	int row, rows;           // of the tile's cells
	int layer, layers;
	float side;
	float reach;             // m to the edge of what is known
} u;
#include "light_field.glslinc"
#include "light_march.glslinc"
layout(set = 0, binding = 2, r8) uniform writeonly image3D sunny;

void main() {
	ivec3 c = ivec3(gl_GlobalInvocationID);
	c.y += u.row;
	c.z += u.layer;
	ivec3 at = ivec3(u.slot * 128 + c.xy, c.z);
	if (u.sun.z < 0.01) { imageStore(sunny, at, vec4(0.0)); return; }
	vec3 o = vec3((vec2(at.xy) + 0.5) * CELL, 0.0);
	o.z = ground_at(o.xy) + (float(c.z) + 0.5) * CELL;
	float left = 1.0, t = 1.2;
	for (int i = 0; i < 110 && t < u.reach; i++) {
		vec3 q = o + u.sun.xyz * t;
		float up = q.z - ground_at(q.xy);
		if (up < -0.3) { left = 0.0; break; }
		if (up < TALL && t < 160.0) {
			uint k = solid_at(q.xy, max(up, 0.0));
			if (k >= uint(FOLIAGE)) left *= 0.72;
			else if (k > 0u) { left = 0.0; break; }
			if (left < 0.03) { left = 0.0; break; }
		}
		t += t < 90.0 ? 1.35 : t * 0.05;
	}
	imageStore(sunny, at, vec4(left));
}
