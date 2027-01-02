class_name TreeField
extends Node3D
## The trees near the camera, as real models. For every variant, detail level and quarter round the camera there is one MultiMesh; a
## worker fills them anew when the camera has moved some metres. Which level a tree shows is decided in the shader by its distance,
## so the lists may overlap (MARGIN) and nothing is seen of the change. Farther trees: TreeLibrary.plant.

const STEP := 7.0                      ## m the camera moves before the lists are made again
const EACH := (TreeLibrary.LEVELS + 1) * 4      ## lists of a variant: its levels and its shadow, four quarters each
const MARGIN := 10.0                   ## m that the lists reach over a level's span

const UNDER_TO := 95.0                 ## m to the end of the undergrowth, times the detail
## The player's choices (Graphics "woods"): share of the places in a wood that have a bush
const THICK := [0.0, 0.7, 1.0]

var world: TicinoWorld
var thick := 0.0
var _under := {}                       # [tile, square] -> rows of the undergrowth; only the worker touches it while it runs
var _under_thick := -1.0               # the share they were made with
var _woods := {}                       # zone -> TreeLibrary.woods_of
var _nodes := {}                       # variant * EACH + level * 4 + quarter -> MultiMeshInstance3D; the level after the last is the shadow
var _task := -1
var _made := {}
var _at := Vector3.INF                 # of the camera when the lists were made
var _tile := Vector2i.ZERO             # the lists' positions count from this tile
var _changed := true
var _asked_for := Vector2.ZERO         # the shortest and the longest detail the lists being made are for
var made_for := Vector2.ZERO           ## the same of the lists that are drawn


func _init(w: TicinoWorld) -> void:
	world = w
	WorldOrigin.shifted.connect(_on_shifted)


func _on_shifted(delta: Vector3) -> void:
	_at += delta
	position = WorldOrigin.to_scene(_tile)


## A tile with trees came or went.
func changed() -> void:
	_changed = true


func set_thick(choice: int) -> void:
	thick = THICK[choice]
	_changed = true


## Do the lists have every tree at the level that the shader shows with this detail? While the detail distances change the shader waits for it
## (TicinoWorld._shift). It was not so up to build 45b: after a step of CardLimit whole rings of trees round a standing car were missing.
func fits(detail: float) -> bool:
	return made_for.x < detail + 0.001 and made_for.y > detail - 0.001 or not is_inside_tree() or get_viewport().get_camera_3d() == null or TreeLibrary.all.is_empty()


## How far (m) the ground's data is needed.
func under_reach() -> float:
	return UNDER_TO * maxf(InstanceChunk.detail, InstanceChunk.detail_was) if thick > 0.0 and TreeLibrary.by_species.has("bramble") else 0.0


## Which layers of a zone's ground are the inside of a wood.
func woods_of(zone: String) -> PackedByteArray:
	if not _woods.has(zone):
		_woods[zone] = TreeLibrary.woods_of(world.index.zones[zone].layers)
	return _woods[zone]


func _exit_tree() -> void:
	if _task >= 0:
		Pool.wait(_task)
		_task = -1


func _process(_dt: float) -> void:
	if _task >= 0 and WorkerThreadPool.is_task_completed(_task):
		Pool.wait(_task)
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
	var span := Vector2(minf(InstanceChunk.detail, InstanceChunk.detail_was), maxf(InstanceChunk.detail, InstanceChunk.detail_was))
	_asked_for = span
	var reach := TreeLibrary.FADE_TO * span.y + MARGIN
	var tile := WorldOrigin.tile_at(eye)
	var local := eye - WorldOrigin.to_scene(tile)
	var near := []
	var under := []
	for y in range(floori((-local.z - reach) / 384.0), floori((-local.z + reach) / 384.0) + 1):
		for x in range(floori((local.x - reach) / 384.0), floori((local.x + reach) / 384.0) + 1):
			var n: Node3D = world.loaded.get("objects_%d_%d_4" % [tile.x + x, tile.y + y])
			if n and n.has_meta("trees"):
				near.append([n.get_meta("trees"), Vector3(x * 384.0, 0, -y * 384.0), 0.0])
			var g: Node3D = world.loaded.get("plants_%d_%d_0" % [tile.x + x, tile.y + y])
			if g and g.has_meta("terrain") and under_reach() > 0.0:
				under.append({"tile": tile + Vector2i(x, y), "off": Vector3(x * 384.0, 0, -y * 384.0), "ground": g.get_meta("terrain"),
						"woods": woods_of(g.get_meta("job").zone)})
	_task = WorkerThreadPool.add_task(_fill.bind(near, under, local, tile, span, thick))


# ---------------------------------------------------------------- worker thread
## The squares of undergrowth round the camera, made when they first come near; in the shape of a tile's "trees".
func _undergrowth(under: Array, eye: Vector3, end: float, share: float) -> Array:
	if share != _under_thick:
		_under.clear()
		_under_thick = share
	const C := TreeLibrary.CELL
	var out := []
	var used := {}
	for u: Dictionary in under:
		var cells := {}
		for y in range(-8, 0):
			for x in 8:
				var dx := maxf(absf(u.off.x + (x + 0.5) * C - eye.x) - C * 0.5, 0.0)
				var dz := maxf(absf(u.off.z + (y + 0.5) * C - eye.z) - C * 0.5, 0.0)
				if dx * dx + dz * dz > (end + MARGIN) * (end + MARGIN):
					continue
				var key := [u.tile, Vector2i(x, y)]
				used[key] = true
				if not _under.has(key):
					_under[key] = TreeLibrary.undergrowth(key[1], u.tile, u.ground, u.woods, share)
				if not _under[key].is_empty():
					cells[key[1]] = [_under[key]]
		out.append([cells, u.off, end])
	for key: Array in _under.keys():
		if not used.has(key):
			_under.erase(key)
	return out


func _fill(near: Array, under: Array, eye: Vector3, tile: Vector2i, detail: Vector2, share: float) -> void:
	var lists := {}
	var spans := TreeLibrary.SPANS
	var reach := TreeLibrary.FADE_TO * detail.y + MARGIN
	const C := TreeLibrary.CELL
	const F := TreeLibrary.FLOATS
	for e: Array in near + _undergrowth(under, eye, UNDER_TO * detail.y, share):
		var off: Vector3 = e[1]
		var end: float = e[2] / detail.y        # 0: a flat picture takes over
		if end > 0.0:
			reach = end * detail.y + MARGIN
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
				for l in TreeLibrary.LEVELS + 1:
					var shade := l == TreeLibrary.SHADE
					if shade:
						# the shadows of bushes some way off are lost in those of the trees, and cost as much as the bushes
						if end > 0.0 and d > spans[1] * detail.y:
							continue
					elif d < spans[l] * detail.x - MARGIN or d > spans[l + 1] * detail.y + MARGIN:
						continue
					var key := int(rows[a + 13]) * EACH + l * 4 + quarter
					if not lists.has(key):
						lists[key] = [PackedFloat32Array(), p, p]
					var one: Array = lists[key]
					one[0].append_array(row)
					one[0].append_array([0.0 if shade else spans[l], spans[-1] + 1.0 if l >= TreeLibrary.LEVELS - 1 else spans[l + 1], end])
					one[1] = p.min(one[1])
					one[2] = p.max(one[2])
	var made := {}
	for key: int in lists:
		var one: Array = lists[key]
		var m := MultiMesh.new()
		m.transform_format = MultiMesh.TRANSFORM_3D
		m.use_custom_data = true
		m.mesh = TreeLibrary.meshes[key / EACH][key % EACH / 4]
		m.custom_aabb = AABB(one[1] - Vector3(12, 3, 12), one[2] - one[1] + Vector3(24, 45, 24))
		m.instance_count = one[0].size() / 16
		m.buffer = one[0]
		made[key] = m
	_made = {"lists": made, "tile": tile}


# ---------------------------------------------------------------- main thread
func _apply() -> void:
	_tile = _made.tile
	made_for = _asked_for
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
			n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY if key % EACH / 4 == TreeLibrary.SHADE else \
					GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			add_child(n)
			_nodes[key] = n
		n.multimesh = lists[key]
		n.custom_aabb = lists[key].custom_aabb
		n.visible = true
	_made = {}
