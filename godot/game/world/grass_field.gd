class_name GrassField
extends Node3D
## Grass, flowers and ferns near the camera, everywhere the ground's layers say so: nothing of it is in the packages.
##
## Every 64 m cell (those of the collision) gets a mask of what stands or lies on its ground: roads, houses, walls, made from the
## collision's triangles. The patches of 4 m that have a free piece of the right ground are drawn, in five levels of detail; which
## blades really stand there is decided in shaders/grass.gdshader. A worker makes the masks and the lists.

const CELL := 64.0
const PATCH := 4.0
const SIDE := 16                       ## patches along a cell
const MASK := 128                      ## squares of the mask along a cell, half a metre each
const STEP := 3.0                      ## m the camera moves before the lists are made again
const MARGIN := 6.0                    ## m that the lists reach over a level's span: half a patch's diagonal and the step
const THIN := 0.56                     ## share of the blades up to which the second level's mesh is enough from the start (KEPT in make_grass.py)
const CELLS_AT_ONCE := 4               ## new masks before what is there is shown
const LEVELS := 5
const STONES_TO := 4                   ## this many levels have the loose stones of the alps
## The player's choices (Graphics "grass"): share of the blades, m where the levels change, m where it ends. KEPT in make_grass.py fits these.
const CHOICES := [[0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [0.5, 8.0, 18.0, 25.0, 40.0, 60.0], [0.7, 11.0, 28.0, 40.0, 65.0, 95.0],
		[1.0, 14.0, 38.0, 55.0, 95.0, 145.0], [1.0, 16.0, 42.0, 60.0, 110.0, 180.0]]
## What grows on a layer, by the beginning of its name: height in metres, share of the blades. The first that fits.
const MEADOW := [["GardenGrassVerge", 0.17, 0.95], ["GardenGrass", 0.12, 1.0], ["GrassVerge", 0.42, 0.95], ["Grass", 0.42, 1.0], ["Moss", 0.12, 0.8], ["Rock", 0.28, 1.0], ["Gravel", 0.28, 1.0],
		["ForestFloorVerge", 0.26, 0.5], ["ForestFloor2Verge", 0.26, 0.5], ["BankWood", 0.24, 0.3], ["Bank", 0.26, 0.55]]
const WOOD := [["ForestFloorVerge", 0.42, 1.0], ["ForestFloor2Verge", 0.42, 1.0], ["ForestRock", 0.30, 0.35], ["ForestFloor", 0.46, 1.0],
		["BankWood", 0.42, 0.8]]
## Where nobody mows: above the meadow's plants, away from the houses
const TALL := [["GardenGrass", 0.0, 0.0], ["GrassVerge", 1.0, 1.0], ["Grass", 1.0, 1.0], ["Rock", 1.0, 0.8], ["Gravel", 1.0, 0.8], ["ForestFloorVerge", 0.6, 0.4], ["ForestFloor2Verge", 0.6, 0.4],
		["BankWood", 0.0, 0.0], ["Bank", 0.85, 0.7]]
const KINDS := ["meadow", "wood", "tall"]
const TALLS := [0.0, 0.45, 1.0]        ## share of the tall blades (Graphics "tall")
const NEAR := 0.36                     ## m: squares whose middle is this near to a triangle are marked too, so walls are closed lines
const LAWN := Vector2(10.0, 24.0)      ## m from a house's wall: mown so far, and all wild from there

var world: TicinoWorld
var choice := -1
var tall := 0
var _meshes := []                      # [kind][level]
var _nodes := {}                       # [cell, kind, level] -> MultiMeshInstance3D
var _cells := {}                       # cell -> what _make_cell gives; only the worker touches it while it runs
var _kept := {}                          # worker: [cell, kind, level] -> [its buffer, MultiMesh]
var _walls := {}                       # cell -> [points of its houses' walls, m from the cell's corner; its triangles that reach over
                                       # its edge]; the worker's too
var _plants := {}                      # zone -> [plants of the layers for each kind]
var _task := -1
var _made := {}
var _at := Vector3.INF
var _changed := true
var _more := false                     # cells are still missing


func _init(w: TicinoWorld) -> void:
	world = w
	WorldOrigin.shifted.connect(_on_shifted)
	for k: String in KINDS:
		var levels := []
		for l in LEVELS:
			var f := "res://trees/grass/%s_%d.res" % [k, l]
			if ResourceLoader.exists(f):
				levels.append(load(f))
		if levels.size() == LEVELS:
			if k == "meadow":
				for l in STONES_TO:
					levels[l] = _with_stones(levels[l])
			_meshes.append(levels)


func _on_shifted(delta: Vector3) -> void:
	_at += delta
	for key: Array in _nodes:
		_nodes[key].position = WorldOrigin.to_scene(_tile_of(key[0]))


static func _tile_of(cell: Vector2i) -> Vector2i:
	return Vector2i(floori(cell.x / 6.0), floori(cell.y / 6.0))


func set_choice(c: int, t: int) -> void:
	if c != choice or t != tall:
		choice = c
		tall = t
		_changed = true


## A tile's ground came or went.
func changed() -> void:
	_changed = true


## How far (m) the ground's data is needed.
func reach() -> float:
	return CHOICES[choice][LEVELS] if choice > 0 and _meshes.size() == KINDS.size() else 0.0


func _exit_tree() -> void:
	if _task >= 0:
		Pool.wait(_task)
		_task = -1


## Where the car presses the grass down.
func press(at: Transform3D, half: Vector2) -> void:
	var way := Vector2(-at.basis.z.x, -at.basis.z.z).normalized()
	RenderingServer.global_shader_parameter_set("grass_car", Vector4(at.origin.x, at.origin.y, at.origin.z, half.x))
	RenderingServer.global_shader_parameter_set("grass_way", Vector4(way.x, way.y, half.y, 0.0))


func _process(_dt: float) -> void:
	if _task >= 0 and WorkerThreadPool.is_task_completed(_task):
		Pool.wait(_task)
		_task = -1
		_apply()
	var cam := get_viewport().get_camera_3d()
	if _task >= 0 or cam == null:
		return
	var eye := cam.global_position
	if not _changed and not _more and eye.distance_squared_to(_at) < STEP * STEP:
		return
	_changed = false
	_at = eye
	var far := reach()
	if far <= 0.0:
		for key: Array in _nodes:
			_nodes[key].queue_free()
		_nodes.clear()
		_cells.clear()
		_kept.clear()
		_more = false
		return
	# the cells within reach whose ground is there, with all that the worker needs of the scene
	var want := []
	var here := world._cell_at(eye)
	var ring := ceili((far + MARGIN) / CELL)
	for y in range(-ring, ring + 1):
		for x in range(-ring, ring + 1):
			var c := here + Vector2i(x, y)
			var t := _tile_of(c)
			var ground: Node3D = world.loaded.get("plants_%d_%d_0" % [t.x, t.y])
			var drawn: Node3D = world.loaded.get("terrain_%d_%d_0" % [t.x, t.y])
			if ground == null or not ground.has_meta("terrain") or drawn == null or drawn is not MeshInstance3D:
				continue
			var from := WorldOrigin.to_scene(t)
			var in_tile := Vector2(c - t * 6) * CELL
			var e := Vector2(eye.x - from.x, from.z - eye.z)       # the camera in the tile, east and north
			var d := (e - in_tile - Vector2(32, 32)).abs() - Vector2(32, 32)
			var dist := d.max(Vector2.ZERO).length()
			if dist > far + MARGIN:
				continue
			var zone: String = ground.get_meta("job").zone
			if not _plants.has(zone):
				_plants[zone] = _plants_of(world.index.zones[zone].layers)
			var near := []                 # what stands in it and round it: [cell, file, the houses' ground type]
			for ny in range(-1, 2):
				for nx in range(-1, 2):
					var n := c + Vector2i(nx, ny)
					if world.index.cells.has(n):
						var z: String = world.index.cells[n]
						near.append([n, world.index.path(z, "col/c_%d_%d.bin" % [n.x, n.y]), world.index.zones[z].ground_types.find("default")])
			want.append({"cell": c, "dist": dist, "near": near, "eye": e, "corner": in_tile, "ground": ground.get_meta("terrain"),
					"look": drawn.material_override, "plants": _plants[zone]})
	want.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.dist < b.dist)
	_task = WorkerThreadPool.add_task(_fill.bind(want, choice, tall))


## [PackedVector2Array for the meadow's plants, for the wood's, for the tall ones]
static func _plants_of(names: Array) -> Array:
	var out := []
	for table: Array in [MEADOW, WOOD, TALL]:
		var p := PackedVector2Array()
		p.resize(32)
		for i in mini(names.size(), 32):
			for row: Array in table:
				if str(names[i].name).begins_with(row[0]) and not str(names[i].name).begins_with("BankFall"):
					p[i] = Vector2(row[1], row[2])
					break
		out.append(p)
	return out


# ---------------------------------------------------------------- worker thread
func _fill(want: Array, which: int, talls: int) -> void:
	var c: Array = CHOICES[which]
	var lists := {}
	var used := {}
	var fresh := 0
	var missing := false
	for w: Dictionary in want:
		if not _cells.has(w.cell):
			if fresh >= CELLS_AT_ONCE:
				missing = true
				continue
			fresh += 1
			_cells[w.cell] = _make_cell(w)
		used[w.cell] = true
		var one: Dictionary = _cells[w.cell]
		# The meadow of the mountains is short and grows on every slope: seen over its whole width it cost more than the valley's, and ends sooner.
		var reach := lerpf(1.0, 0.55, smoothstep(1300.0, 1700.0, one.low)) if one.low != INF else 1.0
		var ends := PackedFloat32Array([0.0])
		for e: float in c.slice(1):
			ends.append(e * reach)
		var eye: Vector2 = w.eye - w.corner
		# all of the cell in one level, as it was the last time: nothing to count
		var least := eye.distance_to(eye.clamp(Vector2.ZERO, Vector2(CELL, CELL)))
		var most := maxf(eye.distance_to(Vector2.ZERO), maxf(eye.distance_to(Vector2(CELL, 0)), maxf(eye.distance_to(Vector2(0, CELL)), eye.distance_to(Vector2(CELL, CELL)))))
		var whole := -1
		for l in range(1, LEVELS):
			if least >= ends[l] + MARGIN and most < ends[l + 1] - MARGIN:
				whole = l
		var as_was: bool = whole >= 0 and one.whole == whole and one.which == which * 10 + talls
		one.whole = whole
		for kind in KINDS.size():
			var list: PackedFloat32Array = one.patches[kind]       # east, north in the cell, 1 = few blades
			if list.is_empty() or kind == 2 and talls == 0:
				continue
			var m: ShaderMaterial = one.looks[kind]
			if one.which != which * 10 + talls:
				m.set_shader_parameter("spans", ends)
				m.set_shader_parameter("share", c[0] * (TALLS[talls] if kind == 2 else 1.0))
			if as_was and _kept.has([w.cell, kind, whole]):
				lists[[w.cell, kind, whole]] = [_kept[[w.cell, kind, whole]][1], m]
				continue
			var bufs := []
			for l in LEVELS:
				bufs.append(PackedFloat32Array())
			for a in range(0, list.size(), 3):
				var dx := list[a] - eye.x
				var dy := list[a + 1] - eye.y
				var d := sqrt(dx * dx + dy * dy)
				if d > ends[LEVELS] + MARGIN:
					continue
				var x: float = list[a] + w.corner.x
				var y: float = list[a + 1] + w.corner.y
				var turn := float((int(list[a] * 7.0) ^ int(list[a + 1] * 3.0)) % 4)
				for l in LEVELS:
					if d >= ends[l] - MARGIN and d < ends[l + 1] + MARGIN:
						# where few blades grow, the second level's mesh has them all
						var thin: bool = l == 0 and (list[a + 2] > 0.0 or kind == 2 and TALLS[talls] <= THIN)
						bufs[1 if thin else l].append_array([1.0, 0.0, 0.0, x, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, -y, x, y, turn, float(LEVELS) if thin else float(l)])
			for l in LEVELS:
				if bufs[l].is_empty():
					continue
				# most cells are as they were: only what changed goes to the graphics card
				var was: Array = _kept.get([w.cell, kind, l], [])
				if was and was[1].mesh == _meshes[kind][l] and was[0] == bufs[l]:
					lists[[w.cell, kind, l]] = [was[1], m]
					continue
				var mm := MultiMesh.new()
				mm.transform_format = MultiMesh.TRANSFORM_3D
				mm.use_custom_data = true
				mm.mesh = _meshes[kind][l]
				mm.custom_aabb = AABB(Vector3(w.corner.x, one.low - 1.0, -w.corner.y - CELL), Vector3(CELL, one.high - one.low + 3.0, CELL))
				mm.instance_count = bufs[l].size() / 16
				mm.buffer = bufs[l]
				lists[[w.cell, kind, l]] = [mm, m]
				_kept[[w.cell, kind, l]] = [bufs[l], mm]
		one.which = which * 10 + talls
	for k: Vector2i in _cells.keys():
		if not used.has(k):
			_cells.erase(k)
	for k: Vector2i in _walls.keys():
		if not range(9).any(func(i: int) -> bool: return used.has(k + Vector2i(i % 3 - 1, i / 3 - 1))):
			_walls.erase(k)
	for k: Array in _kept.keys():
		if not lists.has(k):
			_kept.erase(k)
	_made = {"lists": lists, "missing": missing}


func _make_cell(w: Dictionary) -> Dictionary:
	var d: TerrainTileData = w.ground
	var corner: Vector2 = w.corner
	var bits := PackedByteArray()
	bits.resize(MASK * MASK)
	for n: Array in w.near:
		if n[0] == w.cell:
			var by := _read(n)
			for g: int in by:
				cover(bits, by[g], d, corner)
	# a triangle is in the cell of its middle: the long ones of a road reach into the next cell, where grass stood on the asphalt
	for n: Array in w.near:
		if n[0] != w.cell:
			if not _walls.has(n[0]):
				_read(n)
			var by := Vector3(n[0].x - w.cell.x, 0.0, w.cell.y - n[0].y) * CELL
			cover(bits, Transform3D(Basis.IDENTITY, by) * (_walls[n[0]][1] as PackedVector3Array), d, corner)
	var out := {"patches": [], "looks": [], "low": INF, "high": -INF, "which": -1, "whole": -1}
	var lay := d.layers.get_data()
	var crag: PackedFloat32Array = w.look.get_shader_parameter("layer_crag")
	var alps: bool = d.high > 1300.0               # below, nothing grows on rock and gravel (shaders/mountain.gdshaderinc)
	var short := _lawn(w)
	var short_tex: ImageTexture = null
	var tex: ImageTexture = null
	for kind in KINDS.size():
		var plants: PackedVector2Array = w.plants[kind]
		var list := PackedFloat32Array()
		for j in SIDE:
			for i in SIDE:
				if kind == 2 and mini(mini(short[j * 17 + i], short[j * 17 + i + 1]), mini(short[j * 17 + i + 17], short[j * 17 + i + 18])) > 150:
					continue
				# five by five points of the patch: does anything grow at one of them?
				var free := false
				var most := 0.0
				for q in 25:
					var x := i * PATCH + 0.25 + (q % 5) * 0.85
					var y := j * PATCH + 0.25 + (q / 5) * 0.85
					if bits[int(y * 2.0) * MASK + int(x * 2.0)] > 0:
						continue
					var l := lay[(int((corner.y + y) / 1.5) + 1) * 258 + int((corner.x + x) / 1.5) + 1]
					if l < 32 and plants[l].y > 0.0 and (alps or crag[l] == 0.0):
						free = true
						most = maxf(most, plants[l].y)
						if most > THIN:
							break
				if not free:
					continue
				var mx := i * PATCH + PATCH / 2
				var my := j * PATCH + PATCH / 2
				for e: Vector2 in [Vector2(-2, -2), Vector2(2, -2), Vector2(-2, 2), Vector2(2, 2)]:
					var h := d.height_at(corner.x + mx + e.x, corner.y + my + e.y)
					out.low = minf(out.low, h)
					out.high = maxf(out.high, h)
				list.append_array([mx, my, 1.0 if most <= THIN else 0.0])
		out.patches.append(list)
		var m: ShaderMaterial = null
		if not list.is_empty():
			if tex == null:
				tex = ImageTexture.create_from_image(Image.create_from_data(MASK, MASK, false, Image.FORMAT_R8, bits))
				short_tex = ImageTexture.create_from_image(Image.create_from_data(17, 17, false, Image.FORMAT_R8, short))
			m = ShaderMaterial.new()
			m.shader = preload("res://shaders/grass.gdshader")
			for k: String in ["heights", "normals", "layers", "albedo", "layer_tint", "layer_repeat", "layer_kind", "layer_crag", "layer_alp"]:
				m.set_shader_parameter(k, w.look.get_shader_parameter(k))
			m.set_shader_parameter("mask", tex)
			m.set_shader_parameter("mask_from", corner)
			m.set_shader_parameter("plants", plants)
			m.set_shader_parameter("mown", short_tex)
			m.set_shader_parameter("tall", kind == 2)
		out.looks.append(m)
	return out


## The triangles of a cell [cell, file, the houses' ground type] by ground type; what the cells round it need of them goes into _walls.
func _read(n: Array) -> Dictionary:
	var data := FileAccess.get_file_as_bytes(n[1])
	var by := ColCell.read(data) if data.size() > 10 else {}
	if not _walls.has(n[0]):
		var over := PackedVector3Array()
		for g: int in by:
			over.append_array(over_edge(by[g]))
		_walls[n[0]] = [walls_of(by.get(n[2], PackedVector3Array())), over]
	return by


## The meadow's patch with a few loose stones, which only the alps show (shaders/grass.gdshader, rank 2 and more): no draw of their own.
static func _with_stones(m: ArrayMesh) -> ArrayMesh:
	var a := m.surface_get_arrays(0)
	var r := RandomNumberGenerator.new()
	r.seed = 7
	var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var n: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
	var c: PackedColorArray = a[Mesh.ARRAY_COLOR]
	var c0: PackedFloat32Array = a[Mesh.ARRAY_CUSTOM0]
	var c1: PackedFloat32Array = a[Mesh.ARRAY_CUSTOM1]
	var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	for s in 4:
		var foot := Vector2(r.randf_range(-1.7, 1.7), r.randf_range(-1.7, 1.7))
		var number := r.randf()
		# rings of corners from the ground up, and a lid: a block with plain faces, no egg
		var long := r.randf_range(0.65, 1.0)
		var way := r.randf() * TAU
		var rings := []
		for ring: Vector2 in [Vector2(1.0, -0.35), Vector2(0.95, 0.30), Vector2(0.52, 0.68)]:
			var one := []
			for k in 6:
				var t := way + (k + r.randf_range(-0.28, 0.28)) * TAU / 6.0
				var q := Vector2(cos(t), sin(t) * long).rotated(way) * ring.x * r.randf_range(0.8, 1.1)
				one.append(Vector3(q.x, ring.y * r.randf_range(0.8, 1.2), q.y))
			rings.append(one)
		var tris := []
		for k in 6:
			var e := (k + 1) % 6
			for j in 2:
				tris.append_array([rings[j][k], rings[j][e], rings[j + 1][e], rings[j][k], rings[j + 1][e], rings[j + 1][k]])
			if k > 0 and k < 5:
				tris.append_array([rings[2][0], rings[2][k], rings[2][e]])
		for t in range(0, tris.size(), 3):
			var f: Vector3 = (tris[t + 1] - tris[t]).cross(tris[t + 2] - tris[t]).normalized()
			var mid: Vector3 = (tris[t] + tris[t + 1] + tris[t + 2]) / 3.0
			if f.dot(mid) < 0.0:
				f = -f
			for j in 3:
				ix.append(v.size())
				v.append(tris[t + j])
				n.append(f)
				c.append(Color(0, 0, 0, 0))
				c0.append_array([foot.x, foot.y, 2.0 + s, number])
				c1.append_array([0.0, 0.0, 0.0, clampf(tris[t + j].y, 0.0, 1.0)])
	a[Mesh.ARRAY_VERTEX] = v
	a[Mesh.ARRAY_NORMAL] = n
	a[Mesh.ARRAY_COLOR] = c
	a[Mesh.ARRAY_CUSTOM0] = c0
	a[Mesh.ARRAY_CUSTOM1] = c1
	a[Mesh.ARRAY_INDEX] = ix
	a[Mesh.ARRAY_TANGENT] = null
	var out := ArrayMesh.new()
	out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {},
			Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT | Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT)
	return out


## 17 x 17 points over the cell, 4 m apart: 255 by the houses, where the grass is mown, 0 where it is left alone.
func _lawn(w: Dictionary) -> PackedByteArray:
	var walls := PackedVector2Array()
	for n: Array in w.near:
		var by := Vector2(n[0] - w.cell) * CELL
		for p: Vector2 in _walls[n[0]][0]:
			walls.append(p + by)
	var out := PackedByteArray()
	out.resize(17 * 17)
	for i in out.size():
		var at := Vector2(i % 17, i / 17) * PATCH
		var least := LAWN.y * LAWN.y
		for p in walls:
			least = minf(least, at.distance_squared_to(p))
		out[i] = int(255.0 * (1.0 - smoothstep(LAWN.x, LAWN.y, sqrt(least))))
	return out


## The triangles that reach over the cell's edge, or so near to it that cover() marks squares beyond.
static func over_edge(tris: PackedVector3Array) -> PackedVector3Array:
	var out := PackedVector3Array()
	var inner := Rect2(NEAR, NEAR - CELL, CELL - 2.0 * NEAR, CELL - 2.0 * NEAR)
	for t in range(0, tris.size(), 3):
		var a := tris[t]
		var b := tris[t + 1]
		var c := tris[t + 2]
		if not (inner.has_point(Vector2(a.x, a.z)) and inner.has_point(Vector2(b.x, b.z)) and inner.has_point(Vector2(c.x, c.z))):
			out.append_array([a, b, c])
	return out


## Where walls of more than 2.5 m stand, one point for each 4 m square: east and north from the cell's corner.
static func walls_of(tris: PackedVector3Array) -> PackedVector2Array:
	var seen := {}
	for t in range(0, tris.size(), 3):
		var a := tris[t]
		var b := tris[t + 1]
		var c := tris[t + 2]
		if maxf(a.y, maxf(b.y, c.y)) - minf(a.y, minf(b.y, c.y)) < 2.5:
			continue
		var n := (b - a).cross(c - a)
		if absf(n.y) > 0.1 * n.length():
			continue
		for p: Vector3 in [a, b, c, (a + b) / 2, (b + c) / 2, (c + a) / 2]:
			seen[Vector2i(floori(p.x / PATCH), floori(-p.z / PATCH))] = true
	var out := PackedVector2Array()
	for k: Vector2i in seen:
		out.append((Vector2(k) + Vector2(0.5, 0.5)) * PATCH)
	return out


## Marks in `bits` the squares over which triangles stand or lie on the ground or just above it. `tris`: from the cell's south-west
## corner, `corner`: that corner in the tile. What is high above (bridges, eaves) or deep below (tunnels) does not count.
static func cover(bits: PackedByteArray, tris: PackedVector3Array, d: TerrainTileData, corner: Vector2) -> void:
	const BELOW := 0.7
	const ABOVE := 1.8
	for t in range(0, tris.size(), 3):
		var a := tris[t]
		var b := tris[t + 1]
		var c := tris[t + 2]
		var low := minf(a.y, minf(b.y, c.y))
		var high := maxf(a.y, maxf(b.y, c.y))
		if low > d.high + ABOVE or high < d.low - BELOW:
			continue
		var ax := a.x
		var ay := -a.z
		var bx := b.x
		var by := -b.z
		var cx := c.x
		var cy := -c.z
		var i0 := maxi(int((minf(ax, minf(bx, cx)) - NEAR) * 2.0), 0)
		var i1 := mini(floori((maxf(ax, maxf(bx, cx)) + NEAR) * 2.0), MASK - 1)
		var j0 := maxi(int((minf(ay, minf(by, cy)) - NEAR) * 2.0), 0)
		var j1 := mini(floori((maxf(ay, maxf(by, cy)) + NEAR) * 2.0), MASK - 1)
		if i1 < i0 or j1 < j0:
			continue
		var area := (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
		var s := 1.0 if area >= 0.0 else -1.0
		var ab := s / maxf(sqrt((bx - ax) * (bx - ax) + (by - ay) * (by - ay)), 0.001)
		var bc := s / maxf(sqrt((cx - bx) * (cx - bx) + (cy - by) * (cy - by)), 0.001)
		var ca := s / maxf(sqrt((ax - cx) * (ax - cx) + (ay - cy) * (ay - cy)), 0.001)
		var flat := absf(area) > 0.02 and high - low < 8.0 * absf(area)      # else a wall: its whole height counts
		for j in range(j0, j1 + 1):
			var y := j * 0.5 + 0.25
			for i in range(i0, i1 + 1):
				if bits[j * MASK + i] > 0:
					continue
				var x := i * 0.5 + 0.25
				var wc := (bx - ax) * (y - ay) - (by - ay) * (x - ax)
				if wc * ab < -NEAR:
					continue
				var wa := (cx - bx) * (y - by) - (cy - by) * (x - bx)
				if wa * bc < -NEAR:
					continue
				var wb := (ax - cx) * (y - cy) - (ay - cy) * (x - cx)
				if wb * ca < -NEAR:
					continue
				var from := low
				var to := high
				if flat:
					from = clampf((a.y * wa + b.y * wb + c.y * wc) / area, low, high)
					to = from
				var g := d.height_at(corner.x + x, corner.y + y)
				if from < g + ABOVE and to > g - BELOW:
					bits[j * MASK + i] = 255


# ---------------------------------------------------------------- main thread
func _apply() -> void:
	var lists: Dictionary = _made.lists
	_more = _made.missing
	for key: Array in _nodes.keys():
		if not lists.has(key):
			_nodes[key].queue_free()
			_nodes.erase(key)
	for key: Array in lists:
		var n: MultiMeshInstance3D = _nodes.get(key)
		if n == null:
			n = MultiMeshInstance3D.new()
			n.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			n.layers = CarMirror.LITTLE
			n.position = WorldOrigin.to_scene(_tile_of(key[0]))
			add_child(n)
			_nodes[key] = n
		if n.multimesh == lists[key][0] and n.material_override == lists[key][1]:
			continue
		n.multimesh = lists[key][0]
		n.material_override = lists[key][1]
		n.custom_aabb = lists[key][0].custom_aabb
	_made = {}
