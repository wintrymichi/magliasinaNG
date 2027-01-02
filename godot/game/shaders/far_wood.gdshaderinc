// The trees of the far woods (world/far_wood.gd): which tree stands where, for the trees themselves (far_wood.gdshader) and their
// shadows (far_wood_shadow.gdshader), so that both agree. One MultiMesh instance is a place of the pattern (trees/far_wood.json); its
// transform holds no transform but numbers: metres east and north in the tile, rank, seed. What grows there says the tile's `ground`.

uniform sampler2D ground : filter_nearest, repeat_disable;   // 33 x 33, every 12 m from the south-west: height, the wood's height, in the wood (0, 1), conifers
uniform vec4 kinds[21];                                     // three trees of each species: layer, height of the picture, height of its middle, of the tree (m)
uniform vec4 every[64];                                     // the same of every tree of trees/library.json
uniform vec3 keep_by = vec3(1700.0, 4600.0, 0.34);          // FarWood.keep, shade_keep: from and to (m), the share of the places that is left there
instance uniform bool both = false;                          // the real tile is there too

const int CHESTNUT = 0, OAK = 1, ROBINIA = 2, BEECH = 3, BIRCH = 4, SPRUCE = 5, LARCH = 6;

struct FarTree {
	vec3 root;
	float size;
	float seed;
	float turn;
	vec3 slope;            // the ground's normal
	vec4 kind;
};

float wood_hash(vec2 p) {
	vec3 q = fract(vec3(p.xyx) * 0.1031);
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
}

// Farther out fewer trees stand for the wood, each a little bigger: a tree is some pixels there
float far_keep(float away) {
	return mix(1.0, keep_by.z, clamp((away - keep_by.x) / (keep_by.y - keep_by.x), 0.0, 1.0));
}

bool far_tree(mat4 at, vec3 eye, out FarTree t) {
	vec2 p = vec2(at[0].x, at[0].y);
	float rank = at[1].x;
	t.seed = at[1].y;                                            // 2 more: of a wood, see tree_tint
	float chance = fract(t.seed);
	// A tree outside the woods (FarWood._lone) has -1 - its number - half its size as rank, and eighths of a metre over the squares'
	// ground, 256 is none, as 512ths of its metres north
	float up_by = floor(p.y / 512.0);
	p.y -= up_by * 512.0;
	vec2 g = p / 12.0;
	ivec2 i = ivec2(floor(g));
	vec2 f = g - vec2(i);
	vec4 a = texelFetch(ground, i, 0), b = texelFetch(ground, i + ivec2(1, 0), 0);
	vec4 c = texelFetch(ground, i + ivec2(0, 1), 0), d = texelFetch(ground, i + ivec2(1, 1), 0);
	vec4 m = mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
	t.root = at[3].xyz + vec3(p.x, m.x, -p.y);
	t.slope = normalize(vec3(-(mix(b.x, d.x, f.y) - mix(a.x, c.x, f.y)) / 12.0, 1.0, (mix(c.x, d.x, f.x) - mix(a.x, b.x, f.x)) / 12.0));
	if (rank < 0.0) {
		int k = int(-rank) - 1;
		t.kind = every[k];
		t.size = (-rank - 1.0 - float(k)) * 2.0;
		t.turn = chance * TAU * 13.0;
		t.root.y += (up_by - 256.0) / 8.0;
		return true;
	}
	if (m.x > 2250.0) return false;                              // TreeLibrary.TREES_END
	float high = m.y / max(m.z, 0.01);
	// trees in a wood per place of the pattern, counted in the packages: 110 a hectare of tall ones, 160 of low ones, the young ones in between included
	float keep = far_keep(distance(t.root, eye));
	if (m.z < 0.3 || rank > mix(1.0, 0.86, smoothstep(8.0, 22.0, high)) || rank > keep) return false;
	t.seed += 2.0;
	float one = fract(chance * 57.31), two = fract(chance * 173.7);
	high *= one < 0.26 ? 0.55 + 1.2 * one : 0.84 + 0.42 * two;
	// as TreeLibrary.species_for: neighbours are mostly of one kind
	float stand = wood_hash(floor(t.root.xz / 70.0) + 400.0);
	float pick = two < 0.7 ? stand : one;
	float up = m.x;
	int s;
	if (one < m.w / max(m.z, 0.01)) s = pick < smoothstep(1250.0, 1800.0, up) * 0.8 + 0.04 ? LARCH : SPRUCE;
	else if (pick < smoothstep(1500.0, 1900.0, up)) s = pick < 0.5 ? LARCH : SPRUCE;
	else if (up < 850.0) s = pick < 0.48 ? CHESTNUT : (pick < 0.74 ? OAK : (pick < 0.88 ? ROBINIA : BEECH));
	else s = pick < 0.72 ? BEECH : (pick < 0.87 ? BIRCH : CHESTNUT);
	t.kind = kinds[s * 3 + int(fract(chance * 911.3) * 2.999)];
	t.size = clamp(high / t.kind.w, 0.38, 1.55);
	// the last ones of those that stay shrink into the ground before they go
	if (keep < 1.0) t.size *= pow(keep, -0.38) * smoothstep(0.0, 0.07, keep - rank);
	t.turn = chance * TAU * 13.0;
	return true;
}

// Which of the pictures of a tree is seen along `to` (from the tree, in the scene): side and row; `high` in degrees
vec2 tree_picture(vec3 to, float turn, out float high) {
	high = degrees(asin(clamp(to.y, -1.0, 1.0)));
	return vec2(floor(fract((atan(to.x, to.z) - turn) / TAU + 2.0) * 8.0 + 0.5), high < 15.0 ? 0.0 : (high < 41.0 ? 1.0 : 2.0));
}

// The corner of that picture, which stands as steep as it was taken
vec3 tree_corner(vec3 to, float high, vec2 corner) {
	vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), to));
	float e = radians(clamp(high, 0.0, 60.0));
	vec3 up = normalize(vec3(0.0, cos(e), 0.0) - normalize(vec3(to.x, 0.0, to.z)) * sin(e));
	return right * corner.x * 0.75 + up * corner.y;
}
