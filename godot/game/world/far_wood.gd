class_name FarWood
## The woods beyond the real tiles, tree by tree. The packages have them only as a closed surface 12 m wide from point to point (kind "trees" of
## the far view). It is not drawn: what is read from it is where a wood is, how high, and its conifers. The trees stand in a pattern of places
## that is the same in every tile, and the card works out which grow there (shaders/far_wood.gdshaderinc). Farther out, where the far view has
## only its coarse cells, a tree is a pixel or two: that surface is drawn with a picture of crowns (far.gdshader).
## Trees in gardens, meadows and thin strips, which that surface leaves out, are read from the tile's own objects.
##
## Their shadows, and those of the real trees from the end of the sun's shadow map on, are flat pictures too (shaders/tree_shadow.gdshaderinc).

const SIDE := 33                         ## corners of the 12 m squares of a tile
const BLOCK := 48.0                      ## m: places of a square without a wood are left out
const BLOCKS := 8
const SPECIES := ["chestnut", "oak", "robinia", "beech", "birch", "spruce", "larch"]      ## the order of far_wood.gdshaderinc
const SHADOW_END := 4600.0               ## m, as in tree_shadow.gdshaderinc
const SHADE := 0.42                      ## of the ground's colour (sRGB) under a wood, WOOD_SHADE in terrain.gdshader
const GAPS: Array[float] = [0.80, 1.0, 0.93]                     ## WOOD_GAPS there
const LONE_FROM_M := 3.0                 ## lower trees outside the woods are left out
const SHADOW_FROM_M := 4.0               ## lower trees and bushes throw none out there

## Only to measure: --far_trees=0 draws the surface as it was, --far_shadows=0 leaves out the shadows,
## --far_lone=0 the trees outside the woods.
static var singles := Game.option("far_trees", "1") != "0"
static var lone := Game.option("far_lone", "1") != "0"
static var shaded := Game.option("far_shadows", "1") != "0"

static var _places: Array[PackedFloat32Array] = []      # of each block: 8 numbers a tree
static var _kinds: Array[Vector4] = []
static var _every: Array[Vector4] = []
static var _tall := {}                   # mesh of a packaged tree -> its height
static var _lock := Mutex.new()
static var _late: Array[Dictionary] = []                # tiles whose trees outside the woods are still to be read
static var _late_now: Array[Dictionary] = []            # being read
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
	for t: Dictionary in TreeLibrary.all:
		_every.append(Vector4(t.layer, t.frame, t.height * 0.5, t.height))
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
## A tile's trees: the wood from the files of its two surfaces, the wood's and the ground's, and those that stand in no wood from its
## objects, at their own places: these come a moment later (later(), more()), reading them takes five times as long as the wood. Null if
## there are none.
static func tile(wood_file: String, ground_file: String, objects_file: String, at: Vector2i) -> Node3D:
	var wood := _corners(wood_file)
	var ground := _corners(ground_file)
	if wood[0].is_empty() and ground[0].is_empty():
		return null
	var w: PackedFloat32Array = wood[0]
	if w.is_empty():
		w.resize(SIDE * SIDE)
		w.fill(-INF)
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
	# a corner without ground beside one of the wood: the trees between them stand on that one's height
	if g.is_empty() and low < INF:
		for k in SIDE * SIDE:
			if w[k] == -INF:
				pix[k * 4] = low
	var buf := PackedFloat32Array()
	for b in BLOCKS * BLOCKS:
		if thick[b]:
			buf.append_array(_places[b])
	var late := lone and FileAccess.file_exists(objects_file)
	if buf.is_empty() and not late:
		return null
	if high == -INF:
		low = 0.0
		high = 0.0
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_2D
	m.mesh = _quad
	var box := AABB(Vector3(-10, low - 25, -394), Vector3(404, high - low + 45, 404))
	m.custom_aabb = box
	m.instance_count = buf.size() / 8
	if not buf.is_empty():
		m.buffer = buf
	var tex := ImageTexture.create_from_image(Image.create_from_data(SIDE, SIDE, false, Image.FORMAT_RGBAF, pix.to_byte_array()))
	var out := _node(m, box, _trees, tex)
	if late:
		out.set_meta("late", {"thick": thick, "pix": pix, "file": objects_file, "at": at, "box": box})
	if not shaded:
		return out
	var shade := _node(m, box, _shade, tex)
	shade.visibility_range_end = SHADOW_END + 300.0         # from the middle of the tile
	out.add_child(shade)
	return out


## On the main thread: the tile's node is in the scene.
static func later(n: Node3D) -> void:
	if n.has_meta("late"):
		var j: Dictionary = n.get_meta("late")
		n.remove_meta("late")
		j.node = weakref(n)
		_late.append(j)


## On the main thread, every frame: reads the trees outside the woods for the next tiles, `most` at once.
static func more(most: int) -> void:
	for j: Dictionary in _late_now.duplicate():
		if not WorkerThreadPool.is_task_completed(j.task):
			continue
		Pool.wait(j.task)
		_late_now.erase(j)
		var n: MultiMeshInstance3D = j.node.get_ref()
		if n == null or not j.has("made"):
			continue
		n.multimesh = j.made
		n.custom_aabb = j.made.custom_aabb
		for c: MultiMeshInstance3D in n.get_children():
			c.multimesh = j.made
			c.custom_aabb = j.made.custom_aabb
	while _late_now.size() < most and not _late.is_empty():
		var j: Dictionary = _late.pop_front()
		if j.node.get_ref() == null:
			continue
		j.task = WorkerThreadPool.add_task(_read_late.bind(j))
		_late_now.append(j)


static func waiting() -> int:
	return _late.size() + _late_now.size()


## Quitting.
static func finish() -> void:
	_late.clear()
	for j: Dictionary in _late_now:
		Pool.wait(j.task)
	_late_now.clear()


static func _read_late(j: Dictionary) -> void:
	var buf := PackedFloat32Array()
	var reach := _lone(buf, j.pix, j.file, j.at)
	if buf.is_empty():
		return
	for b in BLOCKS * BLOCKS:
		if j.thick[b]:
			buf.append_array(_places[b])
	var box := AABB(Vector3(-10, reach.x - 25, -394), Vector3(404, reach.y - reach.x + 45, 404))
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_2D
	m.mesh = _quad
	m.custom_aabb = box if j.box.size.y <= 45.0 else box.merge(j.box)
	m.instance_count = buf.size() / 8
	m.buffer = buf
	j.made = m


## Adds a tile's trees outside its woods, as the real tile will have them, to `buf` (numbers: far_wood.gdshaderinc). Returns the lowest
## foot and the highest top.
static func _lone(buf: PackedFloat32Array, pix: PackedFloat32Array, file: String, at: Vector2i) -> Vector2:
	var out := Vector2(INF, -INF)
	for c: Array in MeshFile.chunks(file, TreeLibrary._kind):
		var hit := TreeLibrary._kind.search((c[0] as String).get_file())
		if hit.get_string(5) != "":
			continue                             # a bush
		var tall := _height(c[0])
		var xf: PackedFloat32Array = c[2]
		for i in range(0, xf.size(), 12):
			var h := tall * Vector3(xf[i + 1], xf[i + 5], xf[i + 9]).length()
			if h < LONE_FROM_M:
				continue
			var p: Vector3 = c[1] + Vector3(xf[i + 3], xf[i + 7], xf[i + 11])
			var x := clampf(p.x, 0.0, 383.9)
			var n := clampf(-p.z, 0.0, 383.9)
			var k := int(n / 12.0) * SIDE + int(x / 12.0)
			var fx := fmod(x, 12.0) / 12.0
			var fy := fmod(n, 12.0) / 12.0
			if _between(pix, k, 2, fx, fy) >= 0.3:                # the same in the shader: there the pattern grows
				continue
			var which := TreeLibrary._which(hit, at, p, h)
			var v := int(which.x)
			var size := clampf(h / float(TreeLibrary.all[v].height), 0.38, 1.55)
			var up := clampi(roundi((p.y - _between(pix, k, 0, fx, fy)) * 8.0) + 256, 0, 511)
			buf.append_array([x, -1.0 - v - size * 0.5, 0.0, 0.0, roundf(n * 16.0) / 16.0 + 512.0 * up,
					which.y + (TreeLibrary.IN_WOOD if hit.get_string(2) == "forest" else 0.0), 0.0, 0.0])
			out = Vector2(minf(out.x, p.y), maxf(out.y, p.y + h))
	return out


static func _between(pix: PackedFloat32Array, k: int, part: int, fx: float, fy: float) -> float:
	var a := k * 4 + part
	return lerpf(lerpf(pix[a], pix[a + 4], fx), lerpf(pix[a + SIDE * 4], pix[a + SIDE * 4 + 4], fx), fy)


static func _height(mesh: String) -> float:
	_lock.lock()
	var h: float = _tall.get(mesh, 0.0)
	_lock.unlock()
	if h == 0.0:
		for s: Array in MeshFile.read(mesh):
			for v: Vector3 in s[Mesh.ARRAY_VERTEX]:
				h = maxf(h, v.y)
		_lock.lock()
		_tall[mesh] = h
		_lock.unlock()
	return h


static func _node(m: MultiMesh, box: AABB, shader: Shader, tex: Texture2D) -> MultiMeshInstance3D:
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("ground", tex)
	mat.set_shader_parameter("kinds", _kinds)
	mat.set_shader_parameter("every", _every)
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


## Worker: a tile's ground of the far view, dark where the wood's surface stands over it, as terrain.gdshader has it nearer by. Its colours are
## those of meadow and rock: since the trees stand there one by one, pale ground shone between them. Open meadows have no such surface.
static func ground_mesh(ground_file: String, wood_file: String) -> Mesh:
	var all := MeshFile.raw(ground_file)
	if all.is_empty():
		return load(ground_file)
	var s: Dictionary = all[0]
	var v: PackedVector3Array = s.vertex_data.slice(0, s.vertex_count * 12).to_vector3_array()
	var box := AABB(v[0], Vector3.ZERO)          # MeshFile leaves it out, and a mesh without it is never drawn
	for p in v:
		box = box.expand(p)
	s.aabb = box
	var wood: PackedFloat32Array = _corners(wood_file)[0]
	if not wood.is_empty():
		var col: PackedByteArray = s.attribute_data
		var wide := col.size() / v.size()
		var foot := PackedFloat32Array()
		foot.resize(SIDE * SIDE)
		foot.fill(-INF)
		var at := PackedInt32Array()
		for p in v:                              # its skirts lie lower
			var k := clampi(roundi(-p.z / 12.0), 0, SIDE - 1) * SIDE + clampi(roundi(p.x / 12.0), 0, SIDE - 1)
			at.append(k)
			foot[k] = maxf(foot[k], p.y)
		for i in v.size():
			if wood[at[i]] < foot[at[i]] + 1.0:
				continue
			var a := i * wide
			var grey := col[a] * 0.3 + col[a + 1] * 0.6 + col[a + 2] * 0.1
			for c in 3:
				col[a + c] = int(lerpf(col[a + c], grey, 0.45) * SHADE * GAPS[c])
		s.attribute_data = col
	var m := ArrayMesh.new()
	m.set("_surfaces", all)
	return m


## Heights and colours at the 33 x 33 corners of a surface of the far view; -INF where it has none. Its skirts lie lower.
static func _corners(file: String) -> Array:
	var all := MeshFile.raw(file) if FileAccess.file_exists(file) else []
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
