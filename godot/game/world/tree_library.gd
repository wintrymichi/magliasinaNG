class_name TreeLibrary
## The trees of Ticino that the game brings along (res://trees, made by godot/trees): which one stands where a package has
## one of its simple trees, and with which materials. The packages say where a tree stands and how big it is; the species follows
## from the kind of tree there, the altitude and the place, always the same for the same spot.

## The flat picture takes over from the near trees between these distances (as in shaders/tree.gdshaderinc).
const FADE_FROM := 112.0
const FADE_TO := 140.0
const SPANS := [0.0, 30.0, 50.0, 80.0, FADE_TO]
const LEVELS := 4
const SHADE := LEVELS                  ## the mesh after the levels: what the sun sees of a tree at every distance

## Bushes: whose leaves and bark they have, and how much darker or lighter these are.
const LOOKS := {"hazel": ["beech", Color(1.0, 1.0, 0.92)], "bramble": ["beech", Color(0.72, 0.80, 0.70)], "laurel": ["chestnut", Color(0.62, 0.78, 0.66)],
		"spruce": ["spruce", Color(0.98, 1.06, 1.06)]}
## Layers of the ground inside the woods, by the beginning of their name. Roads and houses never stand on them (they are on the
## verges' layers), so undergrowth and more trees can go there without looking for them.
const TREES_END := 2250.0             ## m above the sea: no tree higher up (shaders/mountain.gdshaderinc)
const IN_WOOD := 2.0                  ## added to the seed of a tree that stands in a wood (shaders/tree.gdshaderinc, tree_tint)
const FILLED := 0.92                   ## share of a wood's empty places that get a crown from afar (_fill)
const FILLED_ROCK := 0.88              ## the same on rocks and banks inside a wood (_rock_has_crown)
static var filled := Game.option("fill_woods", "1") != "0"                 ## only to measure
const WOODS := ["ForestFloor", "BankWood"]

static var all: Array = []             ## library.json
static var by_species := {}            ## species -> [indices of open trees], species + "_f" -> those of closed woods
static var meshes: Array = []          ## [variant][level]
static var far_material: ShaderMaterial
static var _materials := {}


## On the main thread, before the map loads.
static func setup() -> void:
	if not all.is_empty():
		return
	all = JSON.parse_string(FileAccess.get_file_as_string("res://trees/library.json"))
	for i in all.size():
		var t: Dictionary = all[i]
		var wood: bool = t.name.get_slice("_", 1) in ["f", "g"]
		by_species.get_or_add(t.species + ("_f" if wood else ""), []).append(i)
		var mats := materials(t.species)
		var levels := []
		for l in LEVELS + 1:
			var m: Mesh = load("res://trees/mesh/%s_%d.res" % [t.name, l])
			m.surface_set_material(0, mats[0])
			m.surface_set_material(1, mats[1])
			levels.append(m)
		meshes.append(levels)
	_make_quad()
	far_material = ShaderMaterial.new()
	far_material.shader = load("res://shaders/tree_far.gdshader")
	far_material.set_shader_parameter("albedo_tex", load("res://trees/textures/far_albedo.webp"))
	far_material.set_shader_parameter("normal_tex", load("res://trees/textures/far_normal.webp"))


## One material for each shader of the trees.
static func shaders() -> Array[ShaderMaterial]:
	return [_materials.beech[0], _materials.beech[1], far_material]


## [wood, leaves] of a species.
static func materials(species: String) -> Array:
	if not _materials.has(species):
		var out := []
		for part in ["wood", "leaves"]:
			var m := ShaderMaterial.new()
			m.shader = load("res://shaders/tree_%s.gdshader" % part)
			var look: Array = LOOKS.get(species, [species, Color.WHITE])
			var f: String = ("bark_" if part == "wood" else "leaf_") + look[0]
			if part == "leaves":
				m.set_shader_parameter("look", look[1])
			m.set_shader_parameter("albedo_tex", load("res://trees/textures/%s.webp" % f))
			m.set_shader_parameter("normal_tex", load("res://trees/textures/%s_n.webp" % f))
			out.append(m)
		if species in ["spruce", "palm", "cypress"]:
			out[1].set_shader_parameter("through", 0.2)
		_materials[species] = out
	return _materials[species]


# ---------------------------------------------------------------- planting: on worker threads
const CELL := 48.0                     ## m: the near trees are kept in squares, to find those round the camera
const FLOATS := 14                     ## of a tree: the rows of its transform, seed, variant
const FAR_SIDE := 192.0

static var _kind := RegEx.create_from_string("tree_(oak|beech|aspen|douglasfir)_(forest|large|small|sml)|(holm_oak)_\\d|(palm|cypress_tree)|(fluffy_bush|generibush|tree_\\w+_bush)")


## Takes the packaged trees out of a tile's scene and puts the game's own in their place. The finest chunks stay, not drawn:
## the collision and the sound of the woods go by them.
## `ground` and `woods` (which layers are a wood's, see woods_of): with them the woods get more trees than the package has.
static func plant(root: Node3D, tile: Vector2i, ground: TerrainTileData = null, woods := PackedByteArray()) -> void:
	var cells := {}
	var far := {}
	for c in root.get_children():
		var chunk := c as InstanceChunk
		if chunk == null or chunk.mesh == null:
			continue
		var hit := _kind.search(chunk.mesh.resource_path.get_file())
		if hit == null or hit.get_string(5) != "" and not by_species.has("bramble"):
			continue
		if chunk.get_meta("level", 0) > 0:
			root.remove_child(chunk)
			chunk.free()
			continue
		chunk.silent = true
		chunk.visible = false
		if ground and hit.get_string(2) == "forest":
			_more_trees(chunk, tile, ground, woods)
		_plant_chunk(chunk, hit, tile, cells, far, ground, woods)
	if cells.is_empty():
		return
	root.set_meta("trees", cells)
	if ground and filled:
		var fill := _fill(tile, ground, woods, cells)
		root.set_meta("fill", fill)               # NearSolids draws a square anew when one of its trees breaks
		for at: Vector2i in fill:
			(far.get_or_add(at, [PackedFloat32Array()]) as Array)[0].append_array(fill[at][0])
	for at: Vector2i in far:
		root.add_child(named(_far_node(far[at])))


static func _hash(a: float, b: float, c: float) -> float:
	return fposmod(sin(a * 127.1 + b * 311.7 + c * 74.7) * 43758.5453, 1.0)


## For each layer 1 if it is the inside of a wood, 2 if only its trees are counted to one: its edges, rocks and banks.
static func woods_of(names: Array) -> PackedByteArray:
	var out := PackedByteArray()
	out.resize(256)
	for i in names.size():
		var n: String = names[i].name
		if WOODS.any(func(w: String) -> bool: return n.begins_with(w)) and not n.ends_with("Verge"):
			out[i] = 1
		elif n.begins_with("Forest") or n.begins_with("Bank"):
			out[i] = 2
	return out


const MORE_TREES := 0.35               ## of a wood's trees that get a younger neighbour

## Younger trees between those of the package. They go to the end of the chunk's list, so the numbers of the others stay, and what
## makes the trunks solid and breaks them finds them like all others.
static func _more_trees(chunk: InstanceChunk, tile: Vector2i, ground: TerrainTileData, woods: PackedByteArray) -> void:
	var xf := chunk.xf
	var more := PackedFloat32Array()
	var lay := ground.layers.get_data()
	for i in range(0, xf.size(), 12):
		var p := chunk.position + Vector3(xf[i + 3], xf[i + 7], xf[i + 11])
		var one := _hash(roundf(p.x * 4.0), roundf(p.z * 4.0), posmod(tile.x, 512) * 1.3 + posmod(tile.y, 512) * 2.9)
		if one > MORE_TREES:
			continue
		one /= MORE_TREES
		var way := one * 97.0
		var off := 2.6 + 2.0 * fposmod(one * 13.7, 1.0)
		var x := p.x + cos(way) * off
		var n := -p.z + sin(way) * off
		if x < 1.0 or n < 1.0 or x > 383.0 or n > 383.0 or woods[lay[(int(n / 1.5) + 1) * 258 + int(x / 1.5) + 1]] != 1:
			continue
		var k := 0.5 + 0.35 * fposmod(one * 31.3, 1.0)
		for c in 12:
			more.append(xf[i + c] * k)
		var o := Vector3(x, ground.height_at(x, n) - 0.12, -n) - chunk.position
		more[-9] = o.x
		more[-5] = o.y
		more[-1] = o.z
	if not more.is_empty():
		xf.append_array(more)
		chunk.xf = xf
		chunk.half += 6.0


## Crowns that are drawn only from afar, as flat pictures, in the gaps of the woods: the packages have a tree every 9 m or so, and a hillside
## showed more ground than leaves. Near by the undergrowth stands there. Nothing bumps into them or breaks them: they are in no cell.
static func _fill(tile: Vector2i, ground: TerrainTileData, woods: PackedByteArray, cells: Dictionary) -> Dictionary:
	var out := {}                            # square of FAR_SIDE -> [rows]
	const SPOTS := 96
	const SIDE := 384.0 / SPOTS
	var taken := PackedByteArray()
	taken.resize(SPOTS * SPOTS)
	for c: Array in cells.values():
		var rows: PackedFloat32Array = c[0]
		for a in range(0, rows.size(), FLOATS):
			if all[int(rows[a + 13])].height * Vector3(rows[a + 1], rows[a + 5], rows[a + 9]).length() > 6.0:
				taken[clampi(int(-rows[a + 11] / SIDE), 0, SPOTS - 1) * SPOTS + clampi(int(rows[a + 3] / SIDE), 0, SPOTS - 1)] = 1
	var lay := ground.layers.get_data()
	var tx := posmod(tile.x, 512)
	var ty := posmod(tile.y, 512)
	for j in SPOTS:
		for i in SPOTS:
			if taken[j * SPOTS + i]:
				continue
			var one := _hash(i, j, tx * 1.9 + ty * 0.6)
			var two := _hash(j, i, ty * 2.1 + tx * 0.9)
			var x := (i + 0.15 + 0.7 * one) * SIDE
			var n := (j + 0.15 + 0.7 * two) * SIDE
			var on := woods[lay[(int(n / 1.5) + 1) * 258 + int(x / 1.5) + 1]]
			if two > FILLED or on == 0:
				continue
			var up := ground.height_at(x, n)
			if on == 2 and not _rock_has_crown(ground, lay, woods, x, n, up, one, _hash(floorf((x + tx * 384.0) / 22.0), floorf((ty * 384.0 + n) / 22.0), 3.0)):
				continue
			var h := 8.0 + 7.5 * fposmod(one * 37.0, 1.0)
			var stand := _hash(floorf((x + tx * 384.0) / 70.0), floorf((ty * 384.0 + n) / 70.0), 5.0)
			var v := _variant(species_for("douglasfir" if up > 1100.0 and one < 0.6 else "oak", up, h, true, stand if two < 0.6 else one), h, true, one, two)
			var b := Basis(Vector3.UP, one * TAU * 13.0).scaled(Vector3.ONE * clampf(h / float(all[v].height), 0.38, 1.55))
			(out.get_or_add(Vector2i(floori(x / FAR_SIDE), floori(-n / FAR_SIDE)), [PackedFloat32Array()]) as Array)[0].append_array(
					[b.x.x, b.y.x, b.z.x, x, b.x.y, b.y.y, b.z.y, up - 0.3, b.x.z, b.y.z, b.z.z, -n, one + IN_WOOD * 2.0, v])
	return out


## Rocks, banks and verges in the middle of a wood get crowns from afar too, or they shine pale through it. Some stay bare (`patch`, one number for
## some 22 m), and so do cliffs and whatever is near a road, a meadow or a house: these are on other layers.
static func _rock_has_crown(ground: TerrainTileData, lay: PackedByteArray, woods: PackedByteArray, x: float, n: float, up: float, one: float, patch: float) -> bool:
	if one > FILLED_ROCK or patch < 0.12:
		return false
	for off: Vector2 in [Vector2(5, 0), Vector2(-5, 0), Vector2(0, 5), Vector2(0, -5)]:
		var ax := clampf(x + off.x, 0.0, 383.9)
		var an := clampf(n + off.y, 0.0, 383.9)
		if woods[lay[(int(an / 1.5) + 1) * 258 + int(ax / 1.5) + 1]] == 0 or absf(ground.height_at(ax, an) - up) > 9.0:
			return false
	return true


## The undergrowth of one square (CELL) of a tile: rows like those of the trees. `thick`: share of the places that have a bush.
static func undergrowth(at: Vector2i, tile: Vector2i, ground: TerrainTileData, woods: PackedByteArray, thick: float) -> PackedFloat32Array:
	const SPOTS := 17
	var out := PackedFloat32Array()
	var lay := ground.layers.get_data()
	var side := CELL / SPOTS
	var tx := posmod(tile.x, 512)
	var ty := posmod(tile.y, 512)
	for j in SPOTS:
		for i in SPOTS:
			var gx := at.x * SPOTS + i
			var gy := at.y * SPOTS + j
			var one := _hash(gx, gy, tx * 2.3 + ty * 0.7)
			var two := _hash(gy, gx, ty * 1.9 + tx * 1.1)
			var x := at.x * CELL + (i + 0.1 + 0.8 * one) * side
			var z := at.y * CELL + (j + 0.1 + 0.8 * two) * side
			if x < 0.0 or z >= 0.0 or x >= 384.0 or z < -384.0:
				continue
			if woods[lay[(int(-z / 1.5) + 1) * 258 + int(x / 1.5) + 1]] != 1:
				continue
			# thickets and open places, some 15 m wide
			var open := _hash(floorf((x + tx * 384.0) / 15.0), floorf((ty * 384.0 - z) / 15.0), 9.0)
			var three := fposmod(one * 57.0 + two * 23.0, 1.0)
			if three > thick * (0.45 + 0.75 * open):
				continue
			var h := ground.height_at(x, -z)
			var pick := fposmod(two * 41.0 + open * 0.5, 1.0)
			var species := "bramble" if pick < 0.40 else ("hazel" if pick < 0.75 else "laurel")
			if h > 1000.0 and pick >= 0.40:
				species = "spruce" if pick < 0.40 + 0.6 * smoothstep(1000.0, 1500.0, h) else "hazel"
			var list: Array = by_species[species]
			var v: int = list[int(one * 1000.0) % list.size()]
			var tall: float = {"bramble": 1.15, "hazel": 3.1, "laurel": 2.1, "spruce": 2.8}[species] * (0.6 + 0.7 * one)
			var b := Basis(Vector3.UP, two * TAU * 7.0).scaled(Vector3.ONE * tall / float(all[v].height))
			out.append_array([b.x.x, b.y.x, b.z.x, x, b.x.y, b.y.y, b.z.y, h - 0.05, b.x.z, b.y.z, b.z.z, z, two, v])
	return out


## Which tree stands at `p` of a tile for one of a package, `h` metres high, whose mesh gave `hit`: its variant and two numbers of chance.
## FarWood asks the same for the trees beyond the real tiles.
static func _which(hit: RegExMatch, tile: Vector2i, p: Vector3, h: float) -> Vector3:
	var wood := hit.get_string(2) == "forest"
	# whole numbers that stay the same for the same place
	var tx := posmod(tile.x, 512)
	var ty := posmod(tile.y, 512)
	var qx := roundf(p.x * 4.0)
	var qz := roundf(p.z * 4.0)
	var one := _hash(qx, qz, tx * 3.1 + ty)
	var two := _hash(qz, qx, ty * 1.7 + tx)
	# in a wood the neighbours are mostly of one kind
	var stand := _hash(floorf((p.x + tx * 384.0) / 70.0), floorf((ty * 384.0 - p.z) / 70.0), 5.0)
	var pick := stand if two < (0.7 if wood else 0.25) else one
	var kind := hit.get_string(1) + hit.get_string(3) + hit.get_string(4)
	var species := bush_for(h, one, p.y) if hit.get_string(5) != "" else species_for(kind, p.y, h, wood, pick)
	return Vector3(_variant(species, h, wood, one, two), one, two)


static func _plant_chunk(chunk: InstanceChunk, hit: RegExMatch, tile: Vector2i, cells: Dictionary, far: Dictionary,
		ground: TerrainTileData, woods: PackedByteArray) -> void:
	var wood := hit.get_string(2) == "forest"
	var lay := ground.layers.get_data() if ground else PackedByteArray()
	var tall := chunk.mesh.get_aabb().end.y
	var xf := chunk.xf
	if chunk.position.y + chunk.half > TREES_END - 400.0:
		var gone := false
		for i in range(0, xf.size(), 12):
			if chunk.position.y + xf[i + 7] > TREES_END:
				for k: int in [0, 1, 2, 4, 5, 6, 8, 9, 10]:            # nothing is left of it, for the eye and for the car; the others keep their numbers
					xf[i + k] = 0.0
				gone = true
		if gone:
			chunk.xf = xf
	for i in range(0, xf.size(), 12):
		var p := chunk.position + Vector3(xf[i + 3], xf[i + 7], xf[i + 11])
		if p.y > TREES_END:
			continue
		var h := tall * Vector3(xf[i + 1], xf[i + 5], xf[i + 9]).length()
		var which := _which(hit, tile, p, h)
		var v := int(which.x)
		var one := which.y
		var two := which.z
		var t: Dictionary = all[v]
		var s := clampf(h / float(t.height), 0.38, 1.55)
		var lean := two * (0.035 if wood else 0.05)
		var b := (Basis(Vector3(sin(one * 97.0), 0, cos(one * 97.0)), lean) * Basis(Vector3.UP, one * TAU * 13.0)).scaled(Vector3.ONE * s)
		var row := PackedFloat32Array([b.x.x, b.y.x, b.z.x, p.x, b.x.y, b.y.y, b.z.y, p.y, b.x.z, b.y.z, b.z.z, p.z, one, v])
		if woods[lay[(clampi(int(-p.z / 1.5), 0, 255) + 1) * 258 + clampi(int(p.x / 1.5), 0, 255) + 1]] if ground else wood:
			row[12] += IN_WOOD
		(cells.get_or_add(Vector2i(floori(p.x / CELL), floori(p.z / CELL)), [PackedFloat32Array()]) as Array)[0].append_array(row)
		(far.get_or_add(Vector2i(floori(p.x / FAR_SIDE), floori(p.z / FAR_SIDE)), [PackedFloat32Array()]) as Array)[0].append_array(row)


## The bushes of the packages: gardens and the edges of the woods.
static func bush_for(h: float, pick: float, up := 0.0) -> String:
	if up > 1600.0:                     # round leafy bushes stood on the crests of the mountains
		return "spruce"
	if h > 2.4:
		return "hazel"
	return "laurel" if h > 1.2 or pick < 0.4 else "bramble"


## What grows there. `pick` 0 to 1. Below about 900 m the woods of Ticino are chestnut with oak, birch and robinia, then beech, then
## spruce, and larch up to the last trees.
static func species_for(kind: String, high: float, h: float, wood: bool, pick: float) -> String:
	match kind:
		"palm":
			return "palm"
		"cypress_tree":
			return "cypress"
		"douglasfir":
			return "larch" if pick < smoothstep(1250.0, 1800.0, high) * 0.8 + 0.04 else "spruce"
		"holm_oak":
			return "oak"
	if high < 340.0 and h < 7.5 and not wood and pick < 0.07:
		return "palm"
	if high > 1500.0 and pick < smoothstep(1500.0, 1900.0, high):
		return "larch" if pick < 0.5 else "spruce"
	match kind:
		"aspen":
			return "robinia" if high < 800.0 and pick < 0.35 else "birch"
		"beech":
			if high < 750.0:
				return "chestnut" if pick < 0.45 else ("robinia" if pick < 0.6 else "beech")
			return "beech" if pick < 0.88 else "birch"
	if high < 950.0:
		return "chestnut" if pick < 0.5 else ("oak" if pick < 0.85 else "robinia")
	return "beech" if pick < 0.6 else ("birch" if pick < 0.8 else "chestnut")


static func _variant(species: String, h: float, wood: bool, one: float, two: float) -> int:
	var list: Array = by_species.get(species + "_f", []) if wood else []
	if list.is_empty():
		list = by_species[species]
	var best: int = list[0]
	var most := -INF
	for k in list.size():
		var v := _hash(one * 91.0, two * 57.0, k) - 1.4 * absf(log(h / float(all[list[k]].height)))
		if v > most:
			most = v
			best = list[k]
	return best


## Every node that the game adds to a tile out of a package needs a name of its own. Without one the engine takes its class and a running
## number ("@MultiMeshInstance3D@4711") and does not look whether that is free: the packages are full of such names, and when the numbers
## met, one of the two was lost from the tile (tests/names_test).
static func named(n: Node) -> Node:
	n.name = "ours_%d" % n.get_instance_id()
	return n


## The flat pictures of the trees of a quarter of a tile: one draw.
static func _far_node(list: Array) -> MultiMeshInstance3D:
	var rows: PackedFloat32Array = list[0]
	var n := rows.size() / FLOATS
	var buf := PackedFloat32Array()
	buf.resize(n * 16)
	var low := Vector3.INF
	var high := -Vector3.INF
	for i in n:
		var a := i * FLOATS
		var b := i * 16
		for k in 13:
			buf[b + k] = rows[a + k]
		var v := int(rows[a + 13])
		buf[b + 13] = v
		buf[b + 14] = all[v].frame
		buf[b + 15] = all[v].height * 0.5
		var p := Vector3(rows[a + 3], rows[a + 7], rows[a + 11])
		low = low.min(p)
		high = high.max(p)
	var box := AABB(low - Vector3(12, 6, 12), high - low + Vector3(24, 48, 24))
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_custom_data = true
	m.mesh = _quad_mesh
	m.custom_aabb = box
	m.instance_count = n
	m.buffer = buf
	var node := MultiMeshInstance3D.new()
	node.multimesh = m
	node.material_override = far_material
	node.custom_aabb = box
	node.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	return node


static var _quad_mesh: ArrayMesh


## A square of side 1; tree_far.gdshader places its corners.
static func _make_quad() -> void:
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3(-0.5, -0.5, 0), Vector3(-0.5, 0.5, 0), Vector3(0.5, 0.5, 0), Vector3(0.5, -0.5, 0)])
	a[Mesh.ARRAY_NORMAL] = PackedVector3Array([Vector3.BACK, Vector3.BACK, Vector3.BACK, Vector3.BACK])
	a[Mesh.ARRAY_TEX_UV] = PackedVector2Array([Vector2(0, 1), Vector2(0, 0), Vector2(1, 0), Vector2(1, 1)])
	a[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 1, 2, 0, 2, 3])
	_quad_mesh = ArrayMesh.new()
	_quad_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
