class_name TreeField
extends Node3D
## The trees near the camera, as real models. For every variant, detail level and quarter round the camera there is one MultiMesh; a
## worker fills them anew when the camera has moved some metres. Which level a tree shows is decided in the shader by its distance,
## so the lists may overlap (MARGIN) and nothing is seen of the change. Farther trees: TreeLibrary.plant.

const STEP := 7.0                      ## m the camera moves before the lists are made again
const MARGIN := 16.0                   ## m that the lists reach over a level's span

var world: TicinoWorld
var _nodes := {}                       # variant * 12 + level * 4 + quarter -> MultiMeshInstance3D
var _task := -1
var _made := {}
var _at := Vector3.INF                 # of the camera when the lists were made
var _tile := Vector2i.ZERO             # the lists' positions count from this tile
var _changed := true


func _init(w: TicinoWorld) -> void:
	world = w
	WorldOrigin.shifted.connect(_on_shifted)


func _on_shifted(delta: Vector3) -> void:
	_at += delta
	position = WorldOrigin.to_scene(_tile)


## A tile with trees came or went.
func changed() -> void:
	_changed = true


func _exit_tree() -> void:
	if _task >= 0:
		WorkerThreadPool.wait_for_task_completion(_task)
		_task = -1


func _process(_dt: float) -> void:
	if _task >= 0 and WorkerThreadPool.is_task_completed(_task):
		WorkerThreadPool.wait_for_task_completion(_task)
		_task = -1
		_apply()
	var cam := get_viewport().get_camera_3d()
	if _task >= 0 or cam == null or TreeLibrary.all.is_empty():
		return
	var eye := cam.global_position
	if not _changed and eye.distance_squared_to(_at) < STEP * STEP:
		return
	_changed = false
	_at = eye
	var reach := TreeLibrary.FADE_TO * InstanceChunk.detail + MARGIN
	var tile := WorldOrigin.tile_at(eye)
	var local := eye - WorldOrigin.to_scene(tile)
	var near := []
	for y in range(floori((-local.z - reach) / 384.0), floori((-local.z + reach) / 384.0) + 1):
		for x in range(floori((local.x - reach) / 384.0), floori((local.x + reach) / 384.0) + 1):
			var n: Node3D = world.loaded.get("objects_%d_%d_4" % [tile.x + x, tile.y + y])
			if n and n.has_meta("trees"):
				near.append([n.get_meta("trees"), Vector3(x * 384.0, 0, -y * 384.0)])
	_task = WorkerThreadPool.add_task(_fill.bind(near, local, tile, InstanceChunk.detail))


# ---------------------------------------------------------------- worker thread
func _fill(near: Array, eye: Vector3, tile: Vector2i, detail: float) -> void:
	var lists := {}
	var spans := TreeLibrary.SPANS
	var reach := TreeLibrary.FADE_TO * detail + MARGIN
	const C := TreeLibrary.CELL
	const F := TreeLibrary.FLOATS
	for e: Array in near:
		var off: Vector3 = e[1]
		for c: Vector2i in e[0]:
			var dx := maxf(absf(off.x + (c.x + 0.5) * C - eye.x) - C * 0.5, 0.0)
			var dz := maxf(absf(off.z + (c.y + 0.5) * C - eye.z) - C * 0.5, 0.0)
			if dx * dx + dz * dz > reach * reach:
				continue
			var rows: PackedFloat32Array = e[0][c][0]
			for a in range(0, rows.size(), F):
				var p := Vector3(rows[a + 3], rows[a + 7], rows[a + 11]) + off
				var d := p.distance_to(eye)
				if d > reach:
					continue
				var quarter := (1 if p.x > eye.x else 0) + (2 if p.z > eye.z else 0)
				var row := rows.slice(a, a + 13)
				row[3] = p.x
				row[7] = p.y
				row[11] = p.z
				for l in TreeLibrary.LEVELS:
					if d < spans[l] * detail - MARGIN or d > spans[l + 1] * detail + MARGIN:
						continue
					var key := int(rows[a + 13]) * 12 + l * 4 + quarter
					if not lists.has(key):
						lists[key] = [PackedFloat32Array(), p, p]
					var one: Array = lists[key]
					one[0].append_array(row)
					one[0].append_array([spans[l], spans[l + 1] + (1.0 if l == TreeLibrary.LEVELS - 1 else 0.0), 0.0])
					one[1] = p.min(one[1])
					one[2] = p.max(one[2])
	var made := {}
	for key: int in lists:
		var one: Array = lists[key]
		var m := MultiMesh.new()
		m.transform_format = MultiMesh.TRANSFORM_3D
		m.use_custom_data = true
		m.mesh = TreeLibrary.meshes[key / 12][key / 4 % 3]
		m.custom_aabb = AABB(one[1] - Vector3(12, 3, 12), one[2] - one[1] + Vector3(24, 45, 24))
		m.instance_count = one[0].size() / 16
		m.buffer = one[0]
		made[key] = m
	_made = {"lists": made, "tile": tile}


# ---------------------------------------------------------------- main thread
func _apply() -> void:
	_tile = _made.tile
	position = WorldOrigin.to_scene(_tile)
	var lists: Dictionary = _made.lists
	for key: int in _nodes:
		if not lists.has(key):
			_nodes[key].visible = false
			_nodes[key].multimesh = null
	for key: int in lists:
		var n: MultiMeshInstance3D = _nodes.get(key)
		if n == null:
			n = MultiMeshInstance3D.new()
			n.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			add_child(n)
			_nodes[key] = n
		n.multimesh = lists[key]
		n.custom_aabb = lists[key].custom_aabb
		n.visible = true
	_made = {}
