class_name FarWood
## The woods beyond the real tiles, tree by tree. The packages have them only as a closed surface 12 m wide from point to point (kind "trees" of
## the far view). It is not drawn: what is read from it is where a wood is, how high, and its conifers. The trees stand in a pattern of places
## that is the same in every tile, and the card works out which grow there (shaders/far_wood.gdshaderinc). Farther out, where the far view has
## only its coarse cells, a tree is a pixel or two: that surface is drawn with a picture of crowns (far.gdshader).
##
## Their shadows, and those of the real trees from the end of the sun's shadow map on, are flat pictures too (shaders/tree_shadow.gdshaderinc).

const SIDE := 33                         ## corners of the 12 m squares of a tile
const BLOCK := 48.0                      ## m: places of a square without a wood are left out
const BLOCKS := 8
const SPECIES := ["chestnut", "oak", "robinia", "beech", "birch", "spruce", "larch"]      ## the order of far_wood.gdshaderinc
const SHADOW_END := 4600.0               ## m, as in tree_shadow.gdshaderinc
const SHADOW_FROM_M := 4.0               ## lower trees and bushes throw none out there

## Only to measure: --far_trees=0 draws the surface as it was, --far_shadows=0 leaves out the shadows.
static var singles := Game.option("far_trees", "1") != "0"
static var shaded := Game.option("far_shadows", "1") != "0"

static var _places: Array[PackedFloat32Array] = []      # of each block: 8 numbers a tree
static var _kinds: Array[Vector4] = []
static var _quad: ArrayMesh
static var _trees: Shader
static var _shade: Shader
static var _near_shade: ShaderMaterial


## On the main thread, after TreeLibrary.setup().
static func setup() -> void:
	if not _places.is_empty():
		return
	for i in BLOCKS * BLOCKS:
		_places.append(PackedFloat32Array())
	var p: Array = JSON.parse_string(FileAccess.get_file_as_string("res://trees/far_wood.json")).trees
	for i in range(0, p.size(), 4):
		# the rows of a flat transform: see far_wood.gdshaderinc
		_places[mini(int(p[i + 1] / BLOCK), BLOCKS - 1) * BLOCKS + mini(int(p[i] / BLOCK), BLOCKS - 1)].append_array(
				[p[i], p[i + 2], 0.0, 0.0, p[i + 1], p[i + 3], 0.0, 0.0])
	for s: String in SPECIES:
		var list: Array = TreeLibrary.by_species.get(s + "_f", TreeLibrary.by_species[s])
		for k in 3:
			var t: Dictionary = TreeLibrary.all[list[k % list.size()]]
			_kinds.append(Vector4(t.layer, t.frame, t.height * 0.5, t.height))
	_quad = TreeLibrary._quad_mesh
	_trees = load("res://shaders/far_wood.gdshader")
	_shade = load("res://shaders/far_wood_shadow.gdshader")
	_near_shade = ShaderMaterial.new()
	_near_shade.shader = load("res://shaders/tree_shadow.gdshader")
	_near_shade.set_shader_parameter("albedo_tex", TreeLibrary.far_material.get_shader_parameter("albedo_tex"))
	_near_shade.set_shader_parameter("last", 384.0 * TicinoWorld.TREES_R)


static func shaders() -> Array[Shader]:
	return [_trees, _shade, _near_shade.shader]


# ---------------------------------------------------------------- on worker threads
## A tile's wood from the files of its two surfaces, the wood's and the ground's. Null if there is none.
static func tile(wood_file: String, ground_file: String) -> Node3D:
	var wood := _corners(wood_file)
	if wood[0].is_empty():
		return null
	var ground := _corners(ground_file) if FileAccess.file_exists(ground_file) else [PackedFloat32Array(), PackedByteArray()]
	var w: PackedFloat32Array = wood[0]
	var g: PackedFloat32Array = ground[0]
	var c: PackedByteArray = wood[1]
	var pix := PackedFloat32Array()
	pix.resize(SIDE * SIDE * 4)
	var thick := PackedByteArray()
	thick.resize(BLOCKS * BLOCKS)
	var low := INF
	var high := -INF
	for j in SIDE:
		for i in SIDE:
			var k := j * SIDE + i
			var top := w[k]
			var foot := g[k] if not g.is_empty() else -INF
			if foot == -INF:
				if top == -INF:
					continue
				foot = top - 14.0
			pix[k * 4] = foot
			if top < foot + 1.0:               # out of the wood its surface goes under the ground
				continue
			pix[k * 4 + 1] = top - foot
			pix[k * 4 + 2] = 1.0
			# the exporter's three greens: a conifer's has more blue
			pix[k * 4 + 3] = clampf((float(c[k * 4 + 2]) / maxf(c[k * 4 + 1], 1.0) - 0.56) / 0.08, 0.0, 1.0)
			low = minf(low, foot)
			high = maxf(high, top)
			for y in range(maxi((j - 1) / 4, 0), mini(j / 4, BLOCKS - 1) + 1):
				for x in range(maxi((i - 1) / 4, 0), mini(i / 4, BLOCKS - 1) + 1):
					thick[y * BLOCKS + x] = 1
	if high == -INF:
		return null
	# a corner without ground beside one of the wood: the trees between them stand on that one's height
	if g.is_empty():
		for k in SIDE * SIDE:
			if w[k] == -INF:
				pix[k * 4] = low
	var buf := PackedFloat32Array()
	for b in BLOCKS * BLOCKS:
		if thick[b]:
			buf.append_array(_places[b])
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_2D
	m.mesh = _quad
	var box := AABB(Vector3(-10, low - 25, -394), Vector3(404, high - low + 45, 404))
	m.custom_aabb = box
	m.instance_count = buf.size() / 8
	m.buffer = buf
	var tex := ImageTexture.create_from_image(Image.create_from_data(SIDE, SIDE, false, Image.FORMAT_RGBAF, pix.to_byte_array()))
	var out := _node(m, box, _trees, tex)
	if not shaded:
		return out
	var shade := _node(m, box, _shade, tex)
	shade.visibility_range_end = SHADOW_END + 300.0         # from the middle of the tile
	out.add_child(shade)
	return out


static func _node(m: MultiMesh, box: AABB, shader: Shader, tex: Texture2D) -> MultiMeshInstance3D:
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("ground", tex)
	mat.set_shader_parameter("kinds", _kinds)
	mat.set_shader_parameter("albedo_tex", TreeLibrary.far_material.get_shader_parameter("albedo_tex"))
	if shader == _trees:
		mat.set_shader_parameter("normal_tex", TreeLibrary.far_material.get_shader_parameter("normal_tex"))
	mat.set_shader_parameter("last", 384.0 * TicinoWorld.TREES_R)
	return _dress(MultiMeshInstance3D.new(), m, box, mat)


static func _dress(n: MultiMeshInstance3D, m: MultiMesh, box: AABB, mat: ShaderMaterial) -> MultiMeshInstance3D:
	n.multimesh = m
	n.custom_aabb = box
	n.material_override = mat
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	return n


## Heights and colours at the 33 x 33 corners of a surface of the far view; -INF where it has none. Its skirts lie lower.
static func _corners(file: String) -> Array:
	var all := MeshFile.raw(file)
	if all.is_empty():
		return [PackedFloat32Array(), PackedByteArray()]
	var s: Dictionary = all[0]
	var v: PackedVector3Array = s.vertex_data.slice(0, s.vertex_count * 12).to_vector3_array()
	var col: PackedByteArray = s.attribute_data
	var wide := col.size() / v.size()
	var z := PackedFloat32Array()
	z.resize(SIDE * SIDE)
	z.fill(-INF)
	var c := PackedByteArray()
	c.resize(SIDE * SIDE * 4)
	for i in v.size():
		var k := clampi(roundi(-v[i].z / 12.0), 0, SIDE - 1) * SIDE + clampi(roundi(v[i].x / 12.0), 0, SIDE - 1)
		if v[i].y > z[k]:
			z[k] = v[i].y
			c.encode_u32(k * 4, col.decode_u32(i * wide))
	return [z, c]


## The shadows of a real tile's trees, for where the sun's shadow map does not reach: one draw a tile. `cells`: what
## TreeLibrary.plant left at the tile's node ("trees").
static func shadows(root: Node3D, cells: Dictionary, ground: TerrainTileData) -> void:
	if not shaded:
		return
	const F := TreeLibrary.FLOATS
	var buf := PackedFloat32Array()
	var low := Vector3.INF
	var high := -Vector3.INF
	for c: Vector2i in cells:
		var rows: PackedFloat32Array = cells[c][0]
		for a in range(0, rows.size(), F):
			var t: Dictionary = TreeLibrary.all[int(rows[a + 13])]
			var size := Vector3(rows[a + 1], rows[a + 5], rows[a + 9]).length()
			if t.height * size < SHADOW_FROM_M:
				continue
			var p := Vector3(rows[a + 3], rows[a + 7], rows[a + 11])
			var east := 0.0
			var south := 0.0
			if ground:
				var h := ground.height_at(p.x, -p.z)
				east = (ground.height_at(p.x + 5.0, -p.z) - ground.height_at(p.x - 5.0, -p.z)) / 10.0
				south = (ground.height_at(p.x, -p.z - 5.0) - ground.height_at(p.x, -p.z + 5.0)) / 10.0
				if absf(h - p.y) > 3.0:           # on a roof or in a pot: level there
					east = 0.0
					south = 0.0
			buf.append_array([size, t.frame, t.height * 0.5, p.x, atan2(rows[a + 2], rows[a + 10]), east, 0.0, p.y, t.layer, south, 0.0, p.z])
			low = low.min(p)
			high = high.max(p)
	if buf.is_empty():
		return
	var box := AABB(low - Vector3(40, 30, 40), high - low + Vector3(80, 60, 80))
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.mesh = _quad
	m.custom_aabb = box
	m.instance_count = buf.size() / 12
	m.buffer = buf
	root.add_child(_dress(MultiMeshInstance3D.new(), m, box, _near_shade))
