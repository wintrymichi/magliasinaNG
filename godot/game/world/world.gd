class_name TicinoWorld
extends Node3D
## Streams the map round a point: terrain, objects and collision, from the zone packages.
##
## Resources are read by ResourceLoader's own threads and nodes are put together on worker threads; the main thread only
## adds what is ready, nearest first, for at most ADD_BUDGET_MS a frame. Nothing calls load() while others load: a
## load() in a worker or on the main thread can wait for the other one for ever. Every tile is one node, placed from its whole tile coordinates.

const ADD_BUDGET_MS := 3.0
const MAX_JOBS := 4
## Distance (m, from the point to the tile) up to which the terrain is drawn with a vertex every 1, 2, 4... samples.
const LOD_M: Array[float] = [90.0, 300.0, 800.0, 2000.0, 4500.0]

@export var terrain_radius := 10        ## tiles
@export var object_radius := 6          ## tiles: the limit over each object's own radius
var index := ZoneIndex.new()
var focus := Vector3.ZERO               ## set by the game every frame
var velocity := Vector3.ZERO
var loaded := {}                        # String key -> Node
var _jobs := {}                         # key -> job, asked and not in the scene yet
var _queue: Array[Dictionary] = []      # wanted and not started, nearest first
var _reading: Array[Dictionary] = []    # their files are being read
var _ready_list: Array[Dictionary] = []
var _lock := Mutex.new()
var _running := 0
var _run := 0                            # counts the jumps
var budget_ms := ADD_BUDGET_MS
var _near_all := 0                       # pieces load_now waits for
var _near_m := 0.0
var _shaders := {}                      # zone -> {parameter: value} of its terrain
var _kept: Array[Shader] = []
var _last_focus := Vector3.INF
var _last_cell := Vector2i(1 << 30, 0)
var stats := {"added": 0, "worst_add_ms": 0.0, "worst_kind": ""}


func _ready() -> void:
	# compiled and kept from the start: a worker must never be the first to need them
	for a in ["opaque", "scissor", "blend"]:
		for b in ["", "_2s"]:
			_kept.append(load("res://shaders/world_%s%s.gdshader" % [a, b]))
	_kept.append(preload("res://shaders/terrain.gdshader"))
	# load() alone does not make the shader on the GPU side: its first user does, holding the shader's lock while it waits
	# for the main thread. When that was a worker and a frame needed the same shader, the game stopped for ever.
	for s: Shader in _kept:
		s.get_rid()
		s.get_shader_uniform_list()
	WorldOrigin.shifted.connect(_on_shifted)


func _on_shifted(delta: Vector3) -> void:
	focus += delta
	_last_focus += delta
	for k: String in loaded:
		var n: Node3D = loaded[k]
		n.position = _place(n.get_meta("job"))


func _place(job: Dictionary) -> Vector3:
	if job.kind == "cell":
		var t := Vector2i(floori(job.at.x / 6.0), floori(job.at.y / 6.0))
		var c: Vector2i = job.at - t * 6
		return WorldOrigin.to_scene(t, Vector3(c.x * 64.0, 0, -c.y * 64.0))
	return WorldOrigin.to_scene(job.at)


# ---------------------------------------------------------------- what is wanted
func _want() -> Dictionary:
	var out := {}
	var here := WorldOrigin.tile_at(focus)
	for dy in range(-terrain_radius, terrain_radius + 1):
		for dx in range(-terrain_radius, terrain_radius + 1):
			var t := here + Vector2i(dx, dy)
			var zone: String = index.tiles.get(t, "")
			if zone == "":
				continue
			var ring := maxi(absi(dx), absi(dy))
			var dist := _tile_dist(t)
			_add_job(out, "terrain", t, zone, 0, dist)
			if dist < 60.0:
				_add_job(out, "ground", t, zone, 0, dist - 1000.0)
			for r: String in index.zones[zone].tiles["%d_%d" % [t.x, t.y]].get("radii", {}):
				if ring <= mini(int(r), object_radius):
					_add_job(out, "objects", t, zone, int(r), dist + 100.0)
	# collision cells: 3 x 3 round the car and the same a little ahead
	for p: Vector3 in [focus, focus + velocity * 1.5]:
		var c := _cell_at(p)
		for dy in [-1, 0, 1]:
			for dx in [-1, 0, 1]:
				var k: Vector2i = c + Vector2i(dx, dy)
				if index.cells.has(k):
					_add_job(out, "cell", k, index.cells[k], 0, -500.0 + 10.0 * (absi(dx) + absi(dy)))
	return out


func _add_job(out: Dictionary, kind: String, at: Vector2i, zone: String, r: int, prio: float) -> void:
	out["%s_%d_%d_%d" % [kind, at.x, at.y, r]] = {"kind": kind, "at": at, "zone": zone, "r": r, "prio": prio}


func _cell_at(p: Vector3) -> Vector2i:
	return WorldOrigin.tile * 6 + Vector2i(floori(p.x / 64.0), floori(-p.z / 64.0))


func _tile_dist(t: Vector2i) -> float:
	var c := WorldOrigin.to_scene(t)
	var dx := maxf(maxf(c.x - focus.x, focus.x - c.x - 384.0), 0.0)
	var dz := maxf(maxf(focus.z - c.z, c.z - 384.0 - focus.z), 0.0)
	return sqrt(dx * dx + dz * dz)


func _refresh() -> void:
	var want := _want()
	for k: String in loaded.keys():
		if not want.has(k) and not _keep(loaded[k].get_meta("job")):
			loaded[k].queue_free()
			loaded.erase(k)
	_queue.clear()
	for k: String in want:
		if not loaded.has(k) and not _jobs.has(k):
			var j: Dictionary = want[k]
			j.key = k
			_queue.append(j)
	_queue.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.prio < b.prio)
	_terrain_levels()


## A little more than what is wanted stays, so that driving along an edge does not load and unload.
func _keep(j: Dictionary) -> bool:
	if j.kind == "cell":
		var c := _cell_at(focus)
		return maxi(absi(j.at.x - c.x), absi(j.at.y - c.y)) <= 2
	if j.kind == "ground":
		return _tile_dist(j.at) < 150.0
	var d: Vector2i = j.at - WorldOrigin.tile_at(focus)
	var r: int = terrain_radius if j.kind == "terrain" else mini(j.r, object_radius)
	return maxi(absi(d.x), absi(d.y)) <= r + 1


# ---------------------------------------------------------------- frames
func _process(_dt: float) -> void:
	if index.zones.is_empty():
		return
	if focus.distance_squared_to(_last_focus) > 16.0 * 16.0 or _cell_at(focus) != _last_cell:
		_last_focus = focus
		_last_cell = _cell_at(focus)
		_refresh()
	_start_jobs()
	_add_ready(budget_ms)


func _files(j: Dictionary) -> PackedStringArray:
	match j.kind:
		"terrain":
			var out := PackedStringArray([index.path(j.zone, "terrain/%d_%d.res" % [j.at.x, j.at.y])])
			if not _shaders.has(j.zone):
				out.append(index.path(j.zone, "terrain/layers.res"))
				for l: Dictionary in index.zones[j.zone].layers:
					var m := index.path(j.zone, "materials/%s.res" % str(l.material).validate_filename())
					if not m in out:
						out.append(m)
			return out
		"ground":
			return [index.path(j.zone, "terrain/%d_%d.res" % [j.at.x, j.at.y])]
		"objects":
			return [index.path(j.zone, "tiles/%d_%d_r%d.scn" % [j.at.x, j.at.y, j.r])]
	return []


func _start_jobs() -> void:
	var most := MAX_JOBS if budget_ms <= ADD_BUDGET_MS else 24
	while _running < most and not _queue.is_empty():
		var j: Dictionary = _queue.pop_front()
		_jobs[j.key] = j
		j.run = _run
		_running += 1
		j.files = _files(j)
		for f: String in j.files:
			ResourceLoader.load_threaded_request(f)
		_reading.append(j)
	for j: Dictionary in _reading.duplicate():
		if Array(j.files).any(func(f: String) -> bool:
				return ResourceLoader.load_threaded_get_status(f) == ResourceLoader.THREAD_LOAD_IN_PROGRESS):
			continue
		_reading.erase(j)
		j.res = Array(j.files).map(func(f: String) -> Resource: return ResourceLoader.load_threaded_get(f))
		if j.kind == "terrain":
			if not _shaders.has(j.zone):
				_zone_shader(j.zone, j.files, j.res)
			j.shader = _shaders[j.zone]
		j.erase("files")
		WorkerThreadPool.add_task(_work.bind(j))


func _add_ready(limit_ms: float) -> void:
	var t0 := Time.get_ticks_usec()
	while true:
		_lock.lock()
		var j: Dictionary = _ready_list.pop_front() if not _ready_list.is_empty() else {}
		_lock.unlock()
		if j.is_empty():
			return
		_running -= 1
		if j.run != _run:
			if j.node:
				j.node.free()
			continue
		_jobs.erase(j.key)
		if j.node == null:
			push_error("could not load " + j.key)
			j.node = Node3D.new()          # an empty place: it is not asked for again
		var t1 := Time.get_ticks_usec()
		var n: Node3D = j.node
		j.erase("node")
		n.set_meta("job", j)
		n.position = _place(j)
		add_child(n)
		loaded[j.key] = n
		if j.kind == "terrain":
			_terrain_levels()
		var ms := (Time.get_ticks_usec() - t1) / 1000.0
		stats.added += 1
		if ms > stats.worst_add_ms:
			stats.worst_add_ms = ms
			stats.worst_kind = j.key
		if (Time.get_ticks_usec() - t0) / 1000.0 > limit_ms:
			return


## Loads all that is wanted at `focus` within `dist`, over several frames: await it (a start or a jump). It must not
## block the main thread, which the workers need for what they make on the GPU.
func load_now(dist := 500.0) -> void:
	_last_focus = focus
	_last_cell = _cell_at(focus)
	_refresh()
	budget_ms = 100.0
	_near_m = dist
	_near_all = _count_near()
	while not index.zones.is_empty() and (_near(_queue, dist) or _near(_jobs.values(), dist)):
		await get_tree().process_frame
	budget_ms = ADD_BUDGET_MS
	stats = {"added": 0, "worst_add_ms": 0.0, "worst_kind": ""}


func _count_near() -> int:
	var n := 0
	for jobs: Array in [_queue, _jobs.values()]:
		for j: Dictionary in jobs:
			n += int(j.prio <= _near_m)
	return n


## How much of what load_now waits for is there, 0 to 1.
func progress() -> float:
	return 1.0 - float(_count_near()) / _near_all if _near_all > 0 else 0.0


static func _near(jobs: Array, dist: float) -> bool:
	return jobs.any(func(j: Dictionary) -> bool: return j.prio <= dist)


## Forgets everything; what the workers still make is thrown away when it comes.
func clear() -> void:
	_run += 1
	_queue.clear()
	_jobs.clear()
	_near_all = 0
	for k: String in loaded:
		loaded[k].free()
	loaded.clear()
	_last_focus = Vector3.INF


# ---------------------------------------------------------------- worker threads
func _work(j: Dictionary) -> void:
	var node: Node3D = null
	match j.kind:
		"terrain":
			var d: TerrainTileData = j.res[0]
			if d:
				node = _terrain_node(d, j.shader)
		"ground":
			var d: TerrainTileData = j.res[0]
			if d:
				node = StaticBody3D.new()
				node.add_child(TerrainMesh.collider(d))
				node.set_meta("terrain", d)
		"objects":
			var ps: PackedScene = j.res[0]
			if ps:
				node = ps.instantiate()
				for c in node.get_children():
					if c is InstanceChunk:
						c.build()
		"cell":
			node = _cell_node(FileAccess.get_file_as_bytes(index.path(j.zone, "col/c_%d_%d.bin" % [j.at.x, j.at.y])))
	j.erase("res")
	j.node = node
	_lock.lock()
	_ready_list.append(j)
	_lock.unlock()


func _terrain_node(d: TerrainTileData, par: Dictionary) -> Node3D:
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/terrain.gdshader")
	for k: String in par:
		m.set_shader_parameter(k, par[k])
	m.set_shader_parameter("heights", ImageTexture.create_from_image(
			Image.create_from_data(257, 257, false, Image.FORMAT_RF, d.heights.to_byte_array())))
	m.set_shader_parameter("normals", ImageTexture.create_from_image(d.normals))
	m.set_shader_parameter("layers", ImageTexture.create_from_image(d.layers))
	var mi := MeshInstance3D.new()
	mi.material_override = m
	mi.custom_aabb = AABB(Vector3(0, d.low - 1, -384), Vector3(384, d.high - d.low + 2, 384))
	mi.set_meta("step", 0)
	return mi


func _cell_node(data: PackedByteArray) -> Node3D:
	var root := Node3D.new()
	var by := ColCell.read(data)
	for g: int in by:
		var s := ConcavePolygonShape3D.new()
		s.set_faces(by[g])
		var cs := CollisionShape3D.new()
		cs.shape = s
		var b := StaticBody3D.new()
		b.set_meta("ground", g)
		b.add_child(cs)
		root.add_child(b)
	return root


# ---------------------------------------------------------------- terrain look
func _zone_shader(zone: String, files: PackedStringArray, res: Array) -> void:
	var m: Dictionary = index.zones[zone]
	var tint := PackedColorArray()
	var rep := PackedFloat32Array()
	var rough := PackedFloat32Array()
	tint.resize(32)
	rep.resize(32)
	rough.resize(32)
	for i in mini(m.layers.size(), 32):
		var mat: ShaderMaterial = res[files.find(
				index.path(zone, "materials/%s.res" % str(m.layers[i].material).validate_filename()))]
		tint[i] = mat.get_shader_parameter("tint")
		rough[i] = mat.get_shader_parameter("roughness_k")
		# a whole number of repeats in a tile: no seam and no global coordinate
		rep[i] = roundf(384.0 / float(m.layers[i].get("world_m", 6.0)))
	var arr := Texture2DArray.new()
	arr.create_from_images((res[1] as TerrainLayers).images)
	_shaders[zone] = {"albedo": arr, "layer_tint": tint,
			"layer_repeat": rep, "layer_rough": rough}


func _step_for(t: Vector2i) -> int:
	var d := _tile_dist(t)
	for i in LOD_M.size():
		if d < LOD_M[i]:
			return TerrainMesh.STEPS[i]
	return TerrainMesh.STEPS[-1]


func _terrain_levels() -> void:
	for k: String in loaded:
		var n: Node3D = loaded[k]
		if n is not MeshInstance3D or not n.has_meta("step"):
			continue
		var t: Vector2i = n.get_meta("job").at
		var s := _step_for(t)
		var edges := Vector4(_step_for(t + Vector2i.LEFT), _step_for(t + Vector2i.RIGHT),
				_step_for(t + Vector2i(0, -1)), _step_for(t + Vector2i(0, 1)))
		if n.get_meta("step") == s and n.get_meta("edges", Vector4.ZERO) == edges:
			continue
		n.set_meta("step", s)
		n.set_meta("edges", edges)
		(n as MeshInstance3D).mesh = TerrainMesh.grid(s)
		var m: ShaderMaterial = n.material_override
		m.set_shader_parameter("step_here", float(s))
		m.set_shader_parameter("step_edges", edges)


# ---------------------------------------------------------------- questions
## Name of the ground type a ray hit ("ASPHALT", "GRASS"...).
func ground_name(body: Object, point: Vector3) -> String:
	if body == null:
		return "default"
	if body.has_meta("ground"):
		var m: Dictionary = index.zones[body.get_parent().get_meta("job").zone]
		return m.ground_types[body.get_meta("ground")]
	if body.has_meta("terrain"):
		var j: Dictionary = body.get_meta("job")
		var p := point - WorldOrigin.to_scene(j.at)
		var l: int = body.get_meta("terrain").layer_at(p.x, -p.z)
		var layers: Array = index.zones[j.zone].layers
		return str(layers[l].get("ground", "default")) if l < layers.size() else "default"
	return "default"


func ready_at(p: Vector3) -> bool:
	var t := WorldOrigin.tile_at(p)
	return not index.tiles.has(t) or loaded.has("ground_%d_%d_0" % [t.x, t.y])


## The lowest ground of the tile at `p`; far below the map while it is not loaded.
func lowest_at(p: Vector3) -> float:
	var t := WorldOrigin.tile_at(p)
	var n: Node = loaded.get("ground_%d_%d_0" % [t.x, t.y])
	return (n.get_meta("terrain") as TerrainTileData).low if n and n.has_meta("terrain") else -1000.0
