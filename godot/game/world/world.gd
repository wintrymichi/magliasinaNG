class_name TicinoWorld
extends Node3D
## Streams the map round a point: terrain, objects and collision, from the zone packages.
##
## Resources are read by ResourceLoader's own threads and nodes are put together on worker threads; the main thread only
## adds what is ready, nearest first, for at most ADD_BUDGET_MS a frame. Nothing calls load() while others load: a
## load() in a worker or on the main thread can wait for the other one for ever. Every tile is one node, placed from its whole tile coordinates.

const LOOK_US := 2000                    ## of a picture, for the look of a new zone (_make_looks)
const ADD_BUDGET_MS := 3.0
const MAX_JOBS := 4
const TREES_R := 4                      # tiles: the object files with the trees
const STUCK_MS := 15000
## Things that get their mesh in one frame of a drive. For each the engine looks for a free place for the shader's own numbers of
## the node, from the first place on: 0.04 ms with the 25,000 nodes of Lugano, and a tile can bring hundreds at once.
const MESHES_A_FRAME := 30
## While the car stands (after a jump, at the lights) more is read at once and shown in a frame: all of Lugano in 20 s, not 34.
const MESHES_STANDING := 90
const JOBS_STANDING := 16
const JOBS_FLYING := 8
## But not at the cost of the picture: with frames longer than this a standing car's map comes as on a drive.
const EASE_MS := 24.0
## While the card is full (CardLimit) the things further away than this wait; the far view stands there instead.
const FULL_M := 500.0
## Behind the loading screen the new map waits until the old one is gone, and these frames more: the card gives the memory back only when it has drawn what it was told.
const REST_FRAMES := 4
## Flying: from this height over the ground on the car's collision, grass and undergrowth are not needed; how far ahead (s) the
## ground is loaded all the same, for the jet looks for it; and from this speed on nobody sees the small things.
const LOW_M := 160.0
const PLANTS_LOW_M := 40.0
const AHEAD_S: Array[float] = [0.8, 1.6, 2.4, 3.2, 4.0]
const FAST := 120.0
const TILE_UP_M := 384.0
const SLICE := 24                       # nodes added or freed at once: a tile can have 2,000 (verge grass)
## Distance (m, from the point to the tile) up to which the terrain is drawn with a vertex every 1, 2, 4... samples.
const LOD_M: Array[float] = [90.0, 300.0, 800.0, 2000.0, 4500.0]

@export var terrain_radius := 10        ## tiles
@export var object_radius := 10         ## tiles: the limit over each object's own radius
var index := ZoneIndex.new()
var focus := Vector3.ZERO               ## set by the game every frame
var velocity := Vector3.ZERO
## Somebody aims at this place far away: the ground and the walls there get their bodies too. INF: nobody does.
var aim := Vector3.INF
var _last_aim := Vector2i.MAX
## rad/s, how fast the way flown turns (the jet): the ground ahead is asked for along the bend too.
var turning := 0.0
var flight := false                     ## the player flies (Jet)
var above := 0.0                        ## then: m over the ground
var loaded := {}                        # String key -> Node
var _jobs := {}                         # key -> job, asked and not in the scene yet
var _tiles_for := Vector2i(1 << 30, 0)
var _least := 0                         # rings of small things that are left out now (flying)
var _least_for := 0
var _tiles_task := -1
var _tiles_made := {}
var _near_loaded := {}                  # keys of the collision that is loaded
var _near_queue: Array[Dictionary] = [] # as _queue, for the collision: first of all
var _steps := {}                        # tile -> its terrain's detail level
var _far_rings: Array = []
var _want_now := {}                     # the terrain and objects wanted
var _queue: Array[Dictionary] = []      # wanted and not started, nearest first
var _reading: Array[Dictionary] = []    # their files are being read
var _ready_list: Array[Dictionary] = []
var _growing: Array[Dictionary] = []    # jobs whose nodes are partly in the scene
var _leaving: Array[Node3D] = []        # big tiles that are not wanted any more
var _lock := Mutex.new()
var _running := 0
var _works: Array[int] = []              # worker tasks that may still run
var _run := 0                            # counts the jumps
var budget_ms := ADD_BUDGET_MS
var took: Array[int] = [0, 0, 0, 0]     ## us of the last frame: tiles, far view, starting jobs, adding (SlowFrames)
var _loaders := int(Game.option("loaders", "0"))      # tests: at most so many pieces read and sent to the card side by side
var _meshes_left := MESHES_A_FRAME
var _look_again := false                 # the far view has changed: tiles that waited for it may go
var _rest := 0
var card_full := false                   ## CardLimit: no more room on the graphics card
var _frame_ms := 0.0                     ## of late
var _near_all := 0                       # pieces load_now waits for
var _near_m := 0.0
var _longest := 0                        # ms, of the frames of load_now
var _told := {}                         # zone -> its materials that have a kind of surface (Surfaces)
var _looks := {}                        # zone -> its look while it is being made: {files, asked, res, at, others, albedo, task}
var _shaders := {}                      # zone -> {parameter: value} of its terrain
var _kept: Array[Shader] = []
const SHIFT_US := 1000
var _shifting := []                     # nodes that still need the distances of another choice of detail
var _shift_round := 0                   # 1: getting those of both choices, 2: losing the old ones, 0: done
var _far_materials := {}                # kind -> material
var _border := MeshInstance3D.new()     # the land beyond the map's edge (tools/build_far_border.gd)
var trees: TreeField
var grass: GrassField
var levels := Levels.new()
var casters := Casters.new()
var chunks := ChunkRange.new()
var _far_casts := false
var _last_focus := Vector3.INF
var _last_cell := Vector2i(1 << 30, 0)
var stats := {"added": 0, "worst_add_ms": 0.0, "worst_kind": ""}


func _ready() -> void:
	# compiled and kept from the start: a worker must never be the first to need them
	for a in ["opaque", "scissor", "blend"]:
		for b in ["", "_2s", "_many", "_many_2s"]:
			_kept.append(load("res://shaders/world_%s%s.gdshader" % [a, b]))
	_kept.append(load("res://shaders/water.gdshader"))
	_kept.append(preload("res://shaders/terrain.gdshader"))
	for step in TerrainMesh.STEPS:             # 30 ms, not when the first tile comes
		TerrainMesh.grid(step)
	_kept.append(preload("res://shaders/far.gdshader"))
	# load() alone does not make the shader on the GPU side: its first user does, holding the shader's lock while it waits
	# for the main thread. When that was a worker and a frame needed the same shader, the game stopped for ever.
	for s: Shader in _kept:
		s.get_rid()
		s.get_shader_uniform_list()
	TreeLibrary.setup()
	RoadRails.setup()
	FarWood.setup()
	RoadPlants.setup()
	for s: Shader in FarWood.shaders():
		s.get_rid()
		s.get_shader_uniform_list()
		_kept.append(s)
	Surfaces.setup()
	for m: ShaderMaterial in TreeLibrary.shaders():
		m.shader.get_rid()
		m.shader.get_shader_uniform_list()
		_kept.append(m.shader)
	trees = TreeField.new(self)
	add_child(trees)
	_kept.append(preload("res://shaders/grass.gdshader"))
	_kept[-1].get_rid()
	_kept[-1].get_shader_uniform_list()
	grass = GrassField.new(self)
	add_child(grass)
	index.far.real_of = _real
	_far_rings = index.far.near.keys().filter(func(k: String) -> bool: return k != "ground").map(func(k: String) -> int: return index.far.near[k])
	index.far.zone_of = func(t: Vector2i) -> String: return index.tiles.get(t, "")
	for kind: String in index.far.near:
		_far_materials[kind] = ShaderMaterial.new()
		_far_materials[kind].shader = preload("res://shaders/far.gdshader")
		_far_materials[kind].set_shader_parameter("last", 0.0 if kind == "ground" else 384.0 * index.far.near[kind])
	_far_materials.ground.set_shader_parameter("ground", true)
	_far_materials.trees.set_shader_parameter("crowns", load("res://trees/textures/far_wood.webp"))
	_far_materials.trees.set_shader_parameter("wood", true)
	RenderingServer.global_shader_parameter_set("view_m", 384.0 * terrain_radius)
	_border.mesh = load("res://world/far_border.res")
	_border.material_override = _far_materials.ground
	_border.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_border.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	_border.visible = false
	add_child(_border)
	WorldOrigin.shifted.connect(_on_shifted)


## The player's choices: grass and undergrowth (GrassField.CHOICES, TreeField.THICK).
func set_plants(grass_choice: int, woods_choice: int, tall_choice: int) -> void:
	grass.set_choice(grass_choice, tall_choice)
	trees.set_thick(woods_choice)
	_last_focus = Vector3.INF               # the ground's data may be needed farther out


## The player's choice: by what the distances of the detail levels are multiplied.
func set_detail(detail: float) -> void:
	shift_detail(detail)
	_shift(1 << 50)


## The same while driving, a few nodes a frame: Lugano has ten thousand of them, 80 ms. First each is given the distances of both
## choices, then the shaders change over, then each loses what it has too much. So nothing is missing in between.
func shift_detail(detail: float) -> void:
	_shift(1 << 50)                          # what was still changing
	if detail == InstanceChunk.detail:
		return
	InstanceChunk.detail = detail
	trees.changed()
	_last_focus = Vector3.INF                # the undergrowth's ground may be needed farther out
	_shifting = _with_detail()
	_shift_round = 1


func _with_detail() -> Array:
	var out := []
	for k: String in loaded:
		if loaded[k].get_meta("job").kind == "objects":
			out.append_array(loaded[k].get_children())
	return out


func _shift(us: int) -> void:
	var until := Time.get_ticks_usec() + us
	while _shift_round > 0 and Time.get_ticks_usec() < until:
		if _shifting.is_empty():
			if _shift_round == 1 and us < 1 << 50 and not trees.fits(InstanceChunk.detail):
				return
			_shift_round = (_shift_round + 1) % 3
			if _shift_round == 2:
				InstanceChunk.detail_was = InstanceChunk.detail
				RenderingServer.global_shader_parameter_set("detail", InstanceChunk.detail)
				_shifting = _with_detail()
				trees.changed()
			continue
		var c: Variant = _shifting.pop_back()
		if is_instance_valid(c) and c is GeometryInstance3D:
			InstanceChunk.apply(c)


## How many tiles round the car are the real ones; the far view takes the others' place. Not less than its houses' ring.
func set_view(tiles: int) -> void:
	if tiles == terrain_radius:
		return
	_update_tiles(true)
	terrain_radius = tiles
	object_radius = tiles
	RenderingServer.global_shader_parameter_set("view_m", 384.0 * tiles)
	_tiles_for = Vector2i(1 << 30, 0)
	index.far.set_ground(tiles)


func _on_shifted(delta: Vector3) -> void:
	focus += delta
	if aim.is_finite():
		aim += delta
	_last_focus += delta
	for all: Dictionary in [loaded, index.far.nodes]:
		for k: String in all:
			var n: Node3D = all[k]
			n.position = _place(n.get_meta("job"))


func _place(job: Dictionary) -> Vector3:
	if job.kind == "cell":
		var t := Vector2i(floori(job.at.x / 6.0), floori(job.at.y / 6.0))
		var c: Vector2i = job.at - t * 6
		return WorldOrigin.to_scene(t, Vector3(c.x * 64.0, 0, -c.y * 64.0))
	return WorldOrigin.to_scene(job.at)


# ---------------------------------------------------------------- what is wanted
## The collision wanted round the focus.
func _want_near() -> Dictionary:
	var here := WorldOrigin.tile_at(focus)
	var out := {}
	var plants := _plants_m() if not flight or above < PLANTS_LOW_M and velocity.length_squared() < 60.0 * 60.0 else 0.0
	for dy in [-1, 0, 1]:
		for dx in [-1, 0, 1]:
			var t: Vector2i = here + Vector2i(dx, dy)
			var dist := _tile_dist(t)
			if dist < 60.0 and index.tiles.has(t):
				_add_job(out, "ground", t, index.tiles[t], 0, dist - 1000.0)
			if dist < plants and index.tiles.has(t):
				_add_job(out, "plants", t, index.tiles[t], 0, dist)
	if flight:
		for s in AHEAD_S:
			# straight on, and along the bend (the chord of the arc)
			var a := clampf(turning * s, -PI, PI) / 2.0
			for p: Vector3 in [focus + velocity * s, focus + velocity.rotated(Vector3.UP, a) * s * (sin(a) / a if absf(a) > 0.01 else 1.0)]:
				var t := WorldOrigin.tile_at(p)
				if index.tiles.has(t):
					_add_job(out, "ground", t, index.tiles[t], 0, _tile_dist(t) - 1000.0)
		if aim.is_finite():
			for dx: float in [-90.0, 90.0]:
				for dz: float in [-90.0, 90.0]:
					var t := WorldOrigin.tile_at(aim + Vector3(dx, 0, dz))
					if index.tiles.has(t):
						_add_job(out, "ground", t, index.tiles[t], 0, -700.0)
			_want_cells(out, aim)
		if above > LOW_M:
			return out
	# collision cells: 3 x 3 round the car and the same a little ahead
	for p: Vector3 in [focus, focus + velocity * 1.5]:
		_want_cells(out, p)
	return out


func _want_cells(out: Dictionary, p: Vector3) -> void:
	var c := _cell_at(p)
	for dy in [-1, 0, 1]:
		for dx in [-1, 0, 1]:
			var k: Vector2i = c + Vector2i(dx, dy)
			if index.cells.has(k):
				_add_job(out, "cell", k, index.cells[k], 0, -500.0 + 10.0 * (absi(dx) + absi(dy)))


## m from the focus to the tiles whose layers and heights the grass and the undergrowth need. The camera is behind the car.
func _plants_m() -> float:
	var m := maxf(grass.reach(), trees.under_reach())
	return m + 50.0 if m > 0.0 else 0.0


## Terrain and objects wanted round tile `here`. On a worker thread.
func _want_tiles(here: Vector2i, least := 0) -> Dictionary:
	var out := {}
	for dy in range(-terrain_radius, terrain_radius + 1):
		for dx in range(-terrain_radius, terrain_radius + 1):
			var t := here + Vector2i(dx, dy)
			var zone: String = index.tiles.get(t, "")
			if zone == "":
				continue
			var ring := maxi(absi(dx), absi(dy))
			_add_job(out, "terrain", t, zone, 0, 0.0)
			for r: int in index.radii[t]:
				# what the far view has too must be there, or there would be a hole
				if ring <= mini(r, object_radius) and (r >= least or r in _far_rings):
					_add_job(out, "objects", t, zone, r, 0.0)
	return out


## The node that draws tile `t` for real, "" if there is none (see FarView).
func _real(kind: String, t: Vector2i) -> String:
	var zone: String = index.tiles.get(t, "")
	if zone == "":
		return ""
	if kind == "ground":
		return "terrain_%d_%d_0" % [t.x, t.y]
	var r: int = index.far.near[kind]
	if not index.zones[zone].tiles["%d_%d" % [t.x, t.y]].get("radii", {}).has(str(r)):
		return ""
	return "objects_%d_%d_%d" % [t.x, t.y, r]


func _add_job(out: Dictionary, kind: String, at: Vector2i, zone: String, r: int, prio: float) -> void:
	out["%s_%d_%d_%d" % [kind, at.x, at.y, r]] = {"kind": kind, "at": at, "zone": zone, "r": r, "prio": prio}


func _cell_at(p: Vector3) -> Vector2i:
	return WorldOrigin.tile * 6 + Vector2i(floori(p.x / 64.0), floori(-p.z / 64.0))


func _tile_dist(t: Vector2i) -> float:
	var c := WorldOrigin.to_scene(t)
	var dx := maxf(maxf(c.x - focus.x, focus.x - c.x - 384.0), 0.0)
	var dz := maxf(maxf(focus.z - c.z, c.z - 384.0 - focus.z), 0.0)
	return sqrt(dx * dx + dz * dz)


## The focus moved. Near things and the terrain's levels at once; the tiles, which are many, only when the focus is in
## another tile, and worked out by a worker (_update_tiles).
func _refresh() -> void:
	var want := _want_near()
	for k: String in _near_loaded.keys():
		if not want.has(k) and not _keep(loaded[k].get_meta("job")):
			_near_loaded.erase(k)
			_drop(k)
	_near_queue = _missing(want)
	_terrain_levels()


func _missing(want: Dictionary) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for k: String in want:
		if not loaded.has(k) and not _jobs.has(k):
			var j: Dictionary = want[k].duplicate()          # `want` is kept for the next time
			j.key = k
			if j.kind == "terrain" or j.kind == "objects":
				var m := _tile_dist(j.at)
				# the ground that is farther away comes with the far view's ground, before the things on it
				j.prio = m + 100.0 if j.kind == "objects" else minf(m, 400.0 + 0.01 * maxf(m - 400.0, 0.0))
			out.append(j)
	out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.prio < b.prio)
	return out


func _update_tiles(wait := false) -> void:
	if _tiles_task >= 0 and (wait or WorkerThreadPool.is_task_completed(_tiles_task)):
		Pool.wait(_tiles_task)
		_tiles_task = -1
		_want_now = _tiles_made
		_refresh_tiles()
	var here := WorldOrigin.tile_at(focus)
	_least = _small_rings()
	if _tiles_task < 0 and (here != _tiles_for or _least != _least_for):
		_tiles_for = here
		_least_for = _least
		var least := _least
		_tiles_task = WorkerThreadPool.add_task(func() -> void: _tiles_made = _want_tiles(here, least))
		if wait:
			_update_tiles(true)


## Objects of smaller rings than this are left out: from high up, or flying fast, nobody sees them. It changes with some slack.
func _small_rings() -> int:
	if not flight:
		return 0
	var up := floori(above / TILE_UP_M)
	if up < _least and above > _least * TILE_UP_M - 60.0:
		up = _least
	var v := velocity.length()
	return maxi(up, 3 if v > FAST or _least == 3 and v > FAST - 15.0 else 0)


func _refresh_tiles() -> void:
	for k: String in loaded.keys():
		if not _want_now.has(k) and not _near_loaded.has(k) and not _keep(loaded[k].get_meta("job")):
			_drop(k)
	_queue = _missing(_want_now)


## Big tiles leave the scene as they come, a few nodes a frame.
func _free_slowly(until: int) -> void:
	while not _leaving.is_empty() and Time.get_ticks_usec() < until:
		var n: Node3D = _leaving[-1]
		for i in mini(SLICE, n.get_child_count()):
			n.get_child(-1).free()
		if n.get_child_count() == 0:
			_leaving.pop_back()
			n.queue_free()


func _drop(key: String) -> void:
	var n: Node3D = loaded[key]
	var j: Dictionary = n.get_meta("job")
	loaded.erase(key)
	if n.has_meta("trees") or j.kind == "plants":
		trees.changed()
	if j.kind == "plants":
		grass.changed()
	n.hide()
	if n.get_child_count() > SLICE:
		_leaving.append(n)
	else:
		n.queue_free()
	index.far.real_changed(j.kind, j.at, key, loaded)


## A little more than what is wanted stays, so that driving along an edge does not load and unload.
func _keep(j: Dictionary) -> bool:
	if j.kind == "cell":
		var c := _cell_at(focus)
		var a := _cell_at(aim) if aim.is_finite() else c
		return mini(maxi(absi(j.at.x - c.x), absi(j.at.y - c.y)), maxi(absi(j.at.x - a.x), absi(j.at.y - a.y))) <= 2
	if j.kind == "ground":
		return _tile_dist(j.at) < (1000.0 if flight else 150.0)
	if j.kind == "plants":
		return _tile_dist(j.at) < _plants_m() + 60.0 and (not flight or above < PLANTS_LOW_M + 20.0)
	if index.far.holds(j):
		return true
	var d: Vector2i = j.at - WorldOrigin.tile_at(focus)
	if j.kind == "objects" and j.r < _least and not j.r in _far_rings:
		return false
	var r: int = terrain_radius if j.kind == "terrain" else mini(j.r, object_radius)
	return maxi(absi(d.x), absi(d.y)) <= r + 1


# ---------------------------------------------------------------- frames
func _process(dt: float) -> void:
	_frame_ms = lerpf(_frame_ms, dt * 1000.0, 0.1)
	if index.zones.is_empty():
		return
	_border.visible = index.zones.has("far")
	_border.position = WorldOrigin.to_scene(Vector2i.ZERO)      # a jump sets the origin without a word
	_shift(SHIFT_US)
	if focus.distance_squared_to(_last_focus) > (64.0 * 64.0 if flight and above > LOW_M else 16.0 * 16.0) or _cell_at(focus) != _last_cell or aim.is_finite() and _cell_at(aim) != _last_aim:
		_last_focus = focus
		_last_cell = _cell_at(focus)
		_last_aim = _cell_at(aim) if aim.is_finite() else Vector2i.MAX
		_refresh()
	var t0 := Time.get_ticks_usec()
	_update_tiles()
	var t1 := Time.get_ticks_usec()
	if _look_again:                         # in the picture after: both take some milliseconds
		_look_again = false
		_refresh_tiles()
	elif index.far.update(WorldOrigin.tile_at(focus), loaded):
		_look_again = true
	var t2 := Time.get_ticks_usec()
	_start_jobs()
	var t3 := Time.get_ticks_usec()
	_meshes_left = 1 << 30
	if budget_ms <= ADD_BUDGET_MS:
		_meshes_left = MESHES_STANDING if _stands() else MESHES_A_FRAME
	_meshes_left -= levels.step(self, _meshes_left)
	casters.step(self)
	chunks.step(self)
	if _far_casts != Daylight.mountains:         # with a low sun the mountains throw their shadow over the valleys
		_far_casts = Daylight.mountains
		for k: String in index.far.nodes:
			_far_cast(k, index.far.nodes[k])
	_add_ready(budget_ms)
	# one at a time while nearer things are on their way
	FarWood.more(3 if _running == 0 else 0 if budget_ms > ADD_BUDGET_MS else 1)
	FarWood.thin(focus)
	took = [t1 - t0, t2 - t1, t3 - t2, Time.get_ticks_usec() - t3]


func _files(j: Dictionary) -> PackedStringArray:
	match j.kind:
		"terrain":
			if not _shaders.has(j.zone):
				_look_of(j.zone)
			return [index.path(j.zone, "terrain/%d_%d.res" % [j.at.x, j.at.y])]
		"ground", "plants":
			return [index.path(j.zone, "terrain/%d_%d.res" % [j.at.x, j.at.y])]
		"objects":
			var out := PackedStringArray([index.path(j.zone, "tiles/%d_%d_r%d.scn" % [j.at.x, j.at.y, j.r])])
			if j.r == TREES_R:                   # where the trees are: more of them stand on the ground of the woods
				out.append(index.path(j.zone, "terrain/%d_%d.res" % [j.at.x, j.at.y]))
			return out
		"far":
			if FarWood.singles and j.far == "trees" and j.level == 0:       # FarWood reads them itself, the card never gets them
				return []
			if FarWood.singles and j.far == "ground" and j.level == 0:      # the same: it is darker under the woods
				return []
			if j.zone == "":                     # leads to finer cells only (FarView._lone)
				return []
			return [index.path(j.zone, "mesh/far.%s.%d.%d_%d_0.res" % [j.far, j.level, j.cell.x, j.cell.y])]
	return []


func _start(j: Dictionary) -> void:
	_jobs[j.key] = j
	j.run = _run
	_running += 1
	if j.kind == "objects" and j.r == TREES_R:
		j.woods = trees.woods_of(j.zone)
	j.files = _files(j)
	for f: String in j.files:
		ResourceLoader.load_threaded_request(f)
	_reading.append(j)


## Quitting: what is still being made is finished and freed first. Nodes that are in no scene when the engine has gone
## broke the exported game's memory (0xc0000374).
func _exit_tree() -> void:
	if _tiles_task >= 0:
		Pool.wait(_tiles_task)
		_tiles_task = -1
	for t: int in _works:
		Pool.wait(t)
	_works.clear()
	for l: Dictionary in _looks.values():
		if l.task >= 0:
			Pool.wait(l.task)
	for j: Dictionary in _reading + _looks.values().filter(func(l: Dictionary) -> bool: return l.asked and l.res.is_empty()):
		for f: String in j.files:
			ResourceLoader.load_threaded_get(f)
	_looks.clear()
	for j: Dictionary in _ready_list + _growing:
		for c: Node in j.get("kids", []):
			c.free()
		if j.get("node") and j.node.get_parent() == null:
			j.node.free()
	for l: Array in [_reading, _ready_list, _growing]:
		l.clear()
	_jobs.clear()
	_running = 0
	levels.finish()
	FarWood.finish()


func _stands() -> bool:
	return velocity.length_squared() < 1.0 and _frame_ms < EASE_MS


## The first of the queue that may come now, -1: none. The ground always may.
func _next() -> int:
	if not card_full:
		return -1 if _queue.is_empty() else 0
	var most := maxf(_near_m, FULL_M) if budget_ms > ADD_BUDGET_MS else FULL_M
	return _queue.find_custom(func(j: Dictionary) -> bool: return j.kind != "objects" or j.prio <= most)


func _start_jobs() -> void:
	if not _leaving.is_empty() and budget_ms > ADD_BUDGET_MS:
		_rest = REST_FRAMES
	if _rest > 0:
		_rest -= 1
		return
	var most := (JOBS_STANDING if _stands() else JOBS_FLYING if flight else MAX_JOBS) if budget_ms <= ADD_BUDGET_MS else 24
	if _loaders > 0:
		most = mini(most, _loaders)
	while (_running < most or not _near_queue.is_empty()) and not (_near_queue.is_empty() and _queue.is_empty() and
			index.far.queue.is_empty()):
		if not _near_queue.is_empty():
			_start(_near_queue.pop_front())
			continue
		var i := _next()
		if index.far.queue.is_empty() and i < 0:
			break
		var far: bool = i < 0 or not index.far.queue.is_empty() and index.far.queue[0].prio < _queue[i].prio
		_start(index.far.next() if far else _queue.pop_at(i))
	for t: int in _works.duplicate():
		if WorkerThreadPool.is_task_completed(t):
			Pool.wait(t)
			_works.erase(t)
	_make_looks()
	for j: Dictionary in _reading.duplicate():
		if j.kind == "terrain" and not _shaders.has(j.zone):
			continue
		if Array(j.files).any(func(f: String) -> bool:
				return ResourceLoader.load_threaded_get_status(f) == ResourceLoader.THREAD_LOAD_IN_PROGRESS):
			continue
		_reading.erase(j)
		j.res = Array(j.files).map(func(f: String) -> Resource: return ResourceLoader.load_threaded_get(f))
		if j.kind == "terrain":
			j.shader = _shaders[j.zone]
		j.erase("files")
		j.here = focus - _place(j)
		_works.append(WorkerThreadPool.add_task(_work.bind(j)))


func _add_ready(limit_ms: float) -> void:
	var t0 := Time.get_ticks_usec()
	var later: Array[Dictionary] = []
	_free_slowly(t0 + (1000 if budget_ms <= ADD_BUDGET_MS else 20000))      # behind the loading screen its room is needed first
	while (Time.get_ticks_usec() - t0) / 1000.0 <= limit_ms:
		var j := {}
		_lock.lock()
		# the collision comes before the rest of a big tile
		if not _ready_list.is_empty() and (_growing.is_empty() or _ready_list[0].kind in ["cell", "ground"]):
			j = _ready_list.pop_front()
		elif _meshes_left <= 0:
			# no more small things in this frame: the time left is for the ground and the far view
			for i in _ready_list.size():
				if _ready_list[i].kind != "objects":
					j = _ready_list.pop_at(i)
					break
		_lock.unlock()
		if j.is_empty() and not _growing.is_empty() and _meshes_left > 0:
			j = _growing.pop_front()
		if j.is_empty():
			break
		if j.run != _run:
			_running -= 1
			for c: Node in j.get("kids", []):
				c.free()
			if j.node:
				j.node.free()
			continue
		if j.kind == "far" and index.far.thinking():
			later.append(j)
			continue
		if j.has("kids"):
			if _grow(j, t0 + int(limit_ms * 1000.0)):
				_growing.push_front(j)
				if _meshes_left > 0:
					break
				continue
		_running -= 1
		_jobs.erase(j.key)
		if j.node == null:
			push_error("could not load " + j.key)
			j.node = Node3D.new()          # an empty place: it is not asked for again
		var t1 := Time.get_ticks_usec()
		var n: Node3D = j.node
		j.erase("node")
		n.position = _place(j)
		n.set_meta("job", j)
		j.erase("kids")
		if j.kind == "far":
			if not index.far.add(j, n, loaded):
				n.free()
				continue
			_far_cast(j.key, n)
			for key: String in j.frees:
				if loaded.has(key) and not _want_now.has(key):
					_drop(key)
			add_child(n)
			FarWood.later(n)
		else:
			if j.kind == "terrain":
				_terrain_level(n)
			if not n.is_inside_tree():
				add_child(n)
			loaded[j.key] = n
			if n.get_meta("detail", InstanceChunk.detail) != InstanceChunk.detail:      # it was made before the choice changed
				_shifting.append_array(n.get_children())
				_shift_round = maxi(_shift_round, 1) if InstanceChunk.detail != InstanceChunk.detail_was else 2
			if n.has_meta("trees") or j.kind == "plants":
				trees.changed()
			if j.kind == "plants" or j.kind == "terrain" and _tile_dist(j.at) < 200.0:
				grass.changed()
			if j.kind in ["cell", "ground", "plants"]:
				_near_loaded[j.key] = true
			if j.kind == "terrain" or j.kind == "objects":
				index.far.real_changed(j.kind, j.at, j.key, loaded)
				if not _want_now.has(j.key):        # the focus moved on while it was read: nobody else would let it go here
					_look_again = true
		var ms := (Time.get_ticks_usec() - t1) / 1000.0
		stats.added += 1
		if ms > stats.worst_add_ms:
			stats.worst_add_ms = ms
			stats.worst_kind = j.key
	if not later.is_empty():
		_lock.lock()
		_ready_list = later + _ready_list
		_lock.unlock()


## Adds nodes of a big tile until the time `until`. True if some are left.
func _grow(j: Dictionary, until: int) -> bool:
	var n: Node3D = j.node
	if not n.is_inside_tree():
		add_child(n)
	n.position = _place(j)
	var kids: Array[Node] = j.kids
	var solid: bool = j.kind == "cell" or j.kind == "ground"
	while not kids.is_empty() and Time.get_ticks_usec() < until and (solid or _meshes_left > 0):
		# Jolt makes a body's shape when the body enters the scene, about a millisecond for each of ours
		for i in 1 if solid else mini(mini(SLICE, kids.size()), _meshes_left):
			var c := kids[-1]
			if c.has_meta("mesh"):
				c.mesh = c.get_meta("mesh")
				c.remove_meta("mesh")
				_meshes_left -= 1
			elif c is InstanceChunk and c.made:
				_meshes_left -= 1
			n.add_child(kids.pop_back())
	return not kids.is_empty()


## Loads all that is wanted at `focus` within `dist`, over several frames: await it (a start or a jump). It must not
## block the main thread, which the workers need for what they make on the GPU.
func load_now(dist := 500.0) -> void:
	_last_focus = focus
	_last_cell = _cell_at(focus)
	_refresh()
	_update_tiles(true)
	if index.far.update(WorldOrigin.tile_at(focus), loaded, true):
		_refresh_tiles()
	budget_ms = 100.0
	_near_m = dist
	_near_all = _count_near()
	var there := loaded.size() + index.far.nodes.size()
	var began := Time.get_ticks_msec()
	var since := began
	var last := began
	_longest = 0
	var old := not _leaving.is_empty()
	if old:
		_tell_card("before the old map went")
	while not index.zones.is_empty() and (not _leaving.is_empty() or _near(_near_queue, dist) or _near(_queue, dist) or _near(index.far.queue, dist) or _near(_jobs.values(), dist)):
		await get_tree().process_frame
		_longest = maxi(_longest, Time.get_ticks_msec() - last)
		if old and _leaving.is_empty():
			old = false
			_tell_card("without the old map")
		last = Time.get_ticks_msec()
		if loaded.size() + index.far.nodes.size() != there:
			there = loaded.size() + index.far.nodes.size()
			since = Time.get_ticks_msec()
		elif Time.get_ticks_msec() - since > STUCK_MS:
			since = Time.get_ticks_msec()
			_tell_stuck()
	# the fine levels of what stands here come after their tiles
	levels.again()
	since = Time.get_ticks_msec()
	while not index.zones.is_empty() and (levels.missing if dist > Levels.WAIT_M else levels.missing_here) > 0 and Time.get_ticks_msec() - since < STUCK_MS:
		await get_tree().process_frame
	budget_ms = ADD_BUDGET_MS
	_tell_card("what is near is loaded")
	stats = {"added": 0, "worst_add_ms": 0.0, "worst_kind": ""}


## For the log: what a jump leaves on the card. The first number is what the engine's blocks take, holes included; the others are what is in them.
func _tell_card(when: String) -> void:
	var mb := func(what: int) -> float: return RenderingServer.get_rendering_info(what) / 1048576.0
	print("card: %s: %.0f MB (pictures %.0f, buffers %.0f), detail %.2f" % [when, mb.call(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED),
			mb.call(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED), mb.call(RenderingServer.RENDERING_INFO_BUFFER_MEM_USED), InstanceChunk.detail])


## Nothing came for a long time: what the loading waits for goes to the log (user://logs), to tell a slow disk from a lock.
func _tell_stuck() -> void:
	var files := {}
	for j: Dictionary in _reading:
		for f: String in j.files:
			if ResourceLoader.load_threaded_get_status(f) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
				files[f] = true
	# a long longest frame: the main thread or the graphics driver was busy, nothing is stuck
	push_warning("nothing loaded for %d s: %d there and %d far, waiting %d + %d + %d, %d running, %d reading, %d ready, %d growing, far %s, longest frame %d ms; jobs %s; files %s" % [
			STUCK_MS / 1000, loaded.size(), index.far.nodes.size(), _near_queue.size(), _queue.size(), index.far.queue.size(),
			_running, _reading.size(), _ready_list.size(), _growing.size(), index.far.thinking(), _longest,
			_jobs.keys().slice(0, 12), files.keys().slice(0, 30)])


func _count_near() -> int:
	var n := 0
	for jobs: Array in [_near_queue, _queue, index.far.queue, _jobs.values()]:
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
	_rest = REST_FRAMES
	_look_again = false
	if _tiles_task >= 0:
		Pool.wait(_tiles_task)
		_tiles_task = -1
	_tiles_for = Vector2i(1 << 30, 0)
	_want_now = {}
	_near_loaded.clear()
	_near_queue.clear()
	_queue.clear()
	_jobs.clear()
	_near_all = 0
	for k: String in loaded:                 # 47,000 nodes at once stood still for 2.7 s, and the card kept them all that time
		loaded[k].hide()
		_leaving.append(loaded[k])
	loaded.clear()
	if trees != null:
		trees.changed()
		grass.changed()
	_steps.clear()
	index.far.forget()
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
				node = Node3D.new()
				TerrainMesh.add_colliders(node, d)
				node.set_meta("terrain", d)
		"plants":
			node = Node3D.new()
			if j.res[0]:
				node.set_meta("terrain", j.res[0])
		"objects":
			var ps: PackedScene = j.res[0]
			if ps:
				node = ps.instantiate()
				if j.r == TREES_R:
					TreeLibrary.plant(node, j.at, j.res[1], j.woods)
					FarWood.shadows(node, node.get_meta("trees", {}), j.res[1])
				RoadPlants.hedges(node, j.at)
				if j.r == 1:                     # the packages' verge grass: the game grows its own (GrassField)
					for c in node.get_children():
						if c.is_in_group("g_cover"):
							node.remove_child(c)
							c.free()
				RoadRails.fit(node)
				node.set_meta("detail", InstanceChunk.detail)
				for c in node.get_children():
					if c is GeometryInstance3D:
						InstanceChunk.set_last(c, 384.0 * j.r)
					if c is InstanceChunk:
						if not RoadPlants.dress(c.mesh):
							PotPlants.dress(c.mesh)
					if c is GeometryInstance3D:
						InstanceChunk.apply(c)
				node.set_meta("chunks", ChunkRange.sort_out(node.get_children(), j.here))
				for c in node.get_children():
					if c is InstanceChunk:
						c.build(true)
				node.set_meta("casters", Casters.sort_out(node.get_children()))
				node.set_meta("levels", Levels.sort_out(node.get_children(), j.here))
				for c in node.get_children():
					if c is MeshInstance3D and c.mesh:      # it gets its mesh in _grow
						c.set_meta("mesh", c.mesh)
						c.mesh = null
		"far":
			if FarWood.singles and j.far == "trees" and j.level == 0:
				var place := "mesh/far.%%s.0.%d_%d_0.res" % [j.cell.x, j.cell.y]
				node = FarWood.tile(index.path(j.zone, place % "trees"), index.path(j.zone, place % "ground"),
						index.path(j.zone, "tiles/%d_%d_r%d.scn" % [j.cell.x, j.cell.y, TREES_R]), j.cell)
				if node == null:
					node = MeshInstance3D.new()      # a few bushes: nothing to draw
			elif j.zone == "":
				node = MeshInstance3D.new()
			elif j.res and j.res[0] or j.far == "ground" and j.level == 0:
				node = MeshInstance3D.new()
				if j.res and j.res[0]:
					node.mesh = j.res[0]
				else:
					var place := "mesh/far.%%s.0.%d_%d_0.res" % [j.cell.x, j.cell.y]
					node.mesh = FarWood.ground_mesh(index.path(j.zone, place % "ground"), index.path(j.zone, place % "trees"))
				node.material_override = _far_materials[j.far]
				node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				node.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		"cell":
			node = _cell_node(FileAccess.get_file_as_bytes(index.path(j.zone, "col/c_%d_%d.bin" % [j.at.x, j.at.y])))
	j.erase("res")
	j.node = node
	var near: bool = j.kind == "cell" or j.kind == "ground"
	if node and (node.get_child_count() > SLICE or near or j.kind == "objects"):
		j.kids = node.get_children()
		for c: Node in j.kids:
			c.owner = null
			node.remove_child(c)
	_lock.lock()
	if near:
		_ready_list.push_front(j)
	else:
		_ready_list.append(j)
	_lock.unlock()


func _far_cast(key: String, n: Node3D) -> void:
	if key.begins_with("far_ground") and n is GeometryInstance3D:
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if _far_casts else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _terrain_node(d: TerrainTileData, par: Dictionary) -> Node3D:
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/terrain.gdshader")
	for k: String in par:
		m.set_shader_parameter(k, par[k])
	m.set_shader_parameter("heights", ImageTexture.create_from_image(
			Image.create_from_data(257, 257, false, Image.FORMAT_RF, d.heights.to_byte_array())))
	m.set_shader_parameter("drops", ImageTexture.create_from_image(d.drops))
	if not d.normals.has_mipmaps():
		d.normals.generate_mipmaps()
	var normals := ImageTexture.create_from_image(d.normals)
	m.set_shader_parameter("normals", normals)
	m.set_shader_parameter("soft_normals", normals)
	m.set_shader_parameter("layers", ImageTexture.create_from_image(d.layers))
	var hills := d.high > 1300.0
	var crag: PackedFloat32Array = par.get("layer_crag", PackedFloat32Array())
	if not hills:
		var there := d.layers.get_data()
		for i in crag.size():
			hills = hills or crag[i] > 0.9 and there.has(i)
	m.set_shader_parameter("mountains", hills)
	var mi := MeshInstance3D.new()
	mi.material_override = m
	mi.custom_aabb = AABB(Vector3(0, d.low - 1, -384), Vector3(384, d.high - d.low + 2, 384))
	mi.set_meta("step", 0)
	return mi


func _cell_node(data: PackedByteArray) -> Node3D:
	var root := Node3D.new()
	var by := ColCell.read(data)
	for g: int in by:
		for faces: PackedVector3Array in ColCell.pieces(by[g]):
			var s := ConcavePolygonShape3D.new()
			s.set_faces(faces)
			var cs := CollisionShape3D.new()
			cs.shape = s
			var b := StaticBody3D.new()
			b.set_meta("ground", g)
			b.set_meta("box", Destruction.box_of(faces))      # it takes a while, and this is a worker
			b.add_child(cs)
			root.add_child(b)
	return root


# ---------------------------------------------------------------- terrain look
## The look of a zone's ground, which all its terrain waits for. Made in small steps: in one piece it was a picture of 100 ms and
## more at the border of a zone, and the list of files alone took 80 ms in Lugano for every tile that asked.
func _look_of(zone: String) -> void:
	if _looks.has(zone):
		return
	var l := {"files": PackedStringArray(), "asked": false, "res": [], "at": 0, "others": [], "albedo": null, "task": -1}
	_looks[zone] = l
	l.task = WorkerThreadPool.add_task(_list_look.bind(zone, l))


func _list_look(zone: String, l: Dictionary) -> void:
	var out := PackedStringArray([index.path(zone, "terrain/layers.res")])
	for y: Dictionary in index.zones[zone].layers:
		var m := index.path(zone, "materials/%s.res" % str(y.material).validate_filename())
		if not m in out:
			out.append(m)
	l.ground = out.size()
	out.append_array(Surfaces.files(index.path(zone, "").trim_suffix("/")))
	l.files = out


func _make_looks() -> void:
	var t0 := Time.get_ticks_usec()
	for zone: String in _looks.keys():
		var l: Dictionary = _looks[zone]
		if l.task >= 0:
			if not WorkerThreadPool.is_task_completed(l.task):
				continue
			Pool.wait(l.task)
			l.task = -1
		if not l.asked:
			for f: String in l.files:
				ResourceLoader.load_threaded_request(f)
			l.asked = true
			return
		if l.res.is_empty():
			if Array(l.files).any(func(f: String) -> bool:
					return ResourceLoader.load_threaded_get_status(f) == ResourceLoader.THREAD_LOAD_IN_PROGRESS):
				continue
			l.res = Array(l.files).map(func(f: String) -> Resource: return ResourceLoader.load_threaded_get(f))
			l.at = l.ground
			l.task = WorkerThreadPool.add_task(func() -> void:
				var arr := Texture2DArray.new()
				arr.create_from_images((l.res[0] as TerrainLayers).images)
				l.albedo = arr
				for i in range(l.ground, l.res.size()):       # the table of a zone like Lugano takes 28 ms
					if l.res[i] is ImageTexture:
						Surfaces.fill(l.res[i]))
			return
		# the other materials of the zone are the same objects that its houses and roads use: told here once, kept as long as the zone's look
		while l.at < l.files.size():
			if Time.get_ticks_usec() - t0 > LOOK_US:
				return
			_tell(l.files[l.at], l.res[l.at], l.others)
			l.at += 1
		_told[zone] = l.others
		_zone_shader(zone, l.files, l.res, l.albedo)
		_looks.erase(zone)
		return


func _tell(f: String, r: Resource, others: Array) -> void:
	if r is ShaderMaterial:
		r.set_shader_parameter("surface", Surfaces.kind_of(f.get_file().get_basename()))
		Surfaces.renew(r, f.get_file().get_basename())
	elif not r is ImageTexture:                # the table, filled by the worker
		return                             # its pictures are not installed: grey, but the map goes on loading
	others.append(r)


func _zone_shader(zone: String, files: PackedStringArray, res: Array, arr: Texture2DArray) -> void:
	var m: Dictionary = index.zones[zone]
	var tint := PackedColorArray()
	var rep := PackedFloat32Array()
	var rough := PackedFloat32Array()
	tint.resize(32)
	rep.resize(32)
	rough.resize(32)
	var verge := PackedFloat32Array()
	verge.resize(32)
	var dry := PackedFloat32Array()
	dry.resize(32)
	var crag := PackedFloat32Array()
	crag.resize(32)
	var alp := PackedFloat32Array()
	alp.resize(32)
	var kinds := PackedInt32Array()
	var shade := PackedFloat32Array()
	shade.resize(32)
	kinds.resize(32)
	kinds.fill(-1)
	for i in mini(m.layers.size(), 32):
		var mat: ShaderMaterial = res[files.find(
				index.path(zone, "materials/%s.res" % str(m.layers[i].material).validate_filename()))]
		if mat == null:
			rep[i] = 64.0
			continue
		Surfaces.renew(mat, str(m.layers[i].material))
		tint[i] = mat.get_shader_parameter("tint")
		verge[i] = float(Surfaces.VERGES.get(str(m.layers[i].material), 0.0))
		kinds[i] = Surfaces.kind_of(str(m.layers[i].material))
		shade[i] = Surfaces.under_trees(str(m.layers[i].name))
		dry[i] = 1.0 if str(m.layers[i].material).begins_with("ter_grass") else 0.0
		crag[i] = {"Rock": 1.0, "Gravel": 0.85}.get(str(m.layers[i].name), 0.0)
		alp[i] = 1.0 if Surfaces.is_alp(str(m.layers[i].name)) else 0.0
		rough[i] = mat.get_shader_parameter("roughness_k")
		# a whole number of repeats in a tile: no seam and no global coordinate
		rep[i] = roundf(384.0 / float(m.layers[i].get("world_m", 6.0)))
	_shaders[zone] = {"albedo": arr, "layer_tint": tint,
			"layer_repeat": rep, "layer_rough": rough, "layer_kind": kinds, "layer_verge": verge, "layer_dry": dry, "layer_wood": shade, "layer_crag": crag, "layer_alp": alp,
			"bed": m.layers.map(func(l: Dictionary) -> String: return str(l.name)).find("Mud")}


func _step_for(t: Vector2i) -> int:
	var d := _tile_dist(t)
	for i in LOD_M.size():
		if d < LOD_M[i]:
			return TerrainMesh.STEPS[i]
	return TerrainMesh.STEPS[-1]


## The coarsest of the four tiles that meet at a corner of `t`.
func _step_corner(t: Vector2i, x: int, y: int) -> int:
	return maxi(maxi(_step_of(t + Vector2i(x - 1, y - 1)), _step_of(t + Vector2i(x, y - 1))),
			maxi(_step_of(t + Vector2i(x - 1, y)), _step_of(t + Vector2i(x, y))))


## Sets the detail levels of the tiles whose own level or a neighbour's changed.
func _terrain_levels() -> void:
	var here := WorldOrigin.tile_at(focus)
	var steps := {}
	var changed := {}
	for y in range(-terrain_radius - 3, terrain_radius + 4):
		for x in range(-terrain_radius - 3, terrain_radius + 4):
			var t := here + Vector2i(x, y)
			steps[t] = _step_for(t)
			if _steps.get(t, 0) != steps[t]:
				changed[t] = true
	_steps = steps
	var todo := {}
	for t: Vector2i in changed:
		for y in [-1, 0, 1]:
			for x in [-1, 0, 1]:
				todo[t + Vector2i(x, y)] = true
	for t: Vector2i in todo:
		var n: Node3D = loaded.get("terrain_%d_%d_0" % [t.x, t.y])
		if n:
			_terrain_level(n)


## The detail level of a tile as it was at the last _refresh: all tiles must agree on their edges.
func _step_of(t: Vector2i) -> int:
	return _steps[t] if _steps.has(t) else _step_for(t)


func _terrain_level(n: Node3D) -> void:
	if not n.has_meta("step"):
		return
	var t: Vector2i = n.get_meta("job").at
	var s := _step_of(t)
	var edges := Vector4(_step_of(t + Vector2i.LEFT), _step_of(t + Vector2i.RIGHT),
			_step_of(t + Vector2i(0, -1)), _step_of(t + Vector2i(0, 1)))
	var corners := Vector4(_step_corner(t, 0, 0), _step_corner(t, 1, 0), _step_corner(t, 0, 1), _step_corner(t, 1, 1))
	if n.get_meta("step") == s and n.get_meta("edges") == edges and n.get_meta("corners") == corners:
		return
	n.set_meta("step", s)
	n.set_meta("edges", edges)
	n.set_meta("corners", corners)
	(n as MeshInstance3D).mesh = TerrainMesh.grid(s)
	var m: ShaderMaterial = n.material_override
	m.set_shader_parameter("step_here", float(s))
	m.set_shader_parameter("step_edges", edges)
	m.set_shader_parameter("step_corners", corners)


# ---------------------------------------------------------------- questions
## Name of the ground type a ray hit ("ASPHALT", "GRASS"...).
func ground_name(body: Object, point: Vector3) -> String:
	# what just broke may be out of the tree already: no parent
	if body == null or (body is Node and ((body as Node).get_parent() == null or not (body as Node).get_parent().has_meta("job"))):
		return "default"
	if body.has_meta("ground"):
		var m: Dictionary = index.zones[body.get_parent().get_meta("job").zone]
		return m.ground_types[body.get_meta("ground")]
	if body.has_meta("terrain"):
		var j: Dictionary = body.get_parent().get_meta("job")
		var p := point - WorldOrigin.to_scene(j.at)
		var l: int = body.get_meta("terrain").layer_at(p.x, -p.z)
		var layers: Array = index.zones[j.zone].layers
		return str(layers[l].get("ground", "default")) if l < layers.size() else "default"
	return "default"


func ready_at(p: Vector3) -> bool:
	var t := WorldOrigin.tile_at(p)
	return not index.tiles.has(t) or loaded.has("ground_%d_%d_0" % [t.x, t.y])


## The terrain's height at `p` (scene), NAN while it is not loaded. Bridges and roofs are not in it.
func height_at(p: Vector3) -> float:
	var t := WorldOrigin.tile_at(p)
	var n: Node = loaded.get("ground_%d_%d_0" % [t.x, t.y])
	if n == null or not n.has_meta("terrain"):
		return NAN
	var l := p - WorldOrigin.to_scene(t)
	return (n.get_meta("terrain") as TerrainTileData).height_at(l.x, -l.z)


## Whether something at `p` has fallen out of the map: `deep` metres under the lowest ground of its tile and nothing to land on below it. The
## second question is for tunnels: under a mountain their road lies 100 m and more below the lowest ground of a tile.
func fell_out(p: Vector3, deep: float, without: Array[RID]) -> bool:
	if p.y >= lowest_at(p) - deep:
		return false
	return get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(
			p + Vector3(0, 1, 0), p - Vector3(0, 100, 0), Car.GROUND | Car.FIXED, without)).is_empty()


## The lowest ground of the tile at `p`; far below the map while it is not loaded.
func lowest_at(p: Vector3) -> float:
	var t := WorldOrigin.tile_at(p)
	var n: Node = loaded.get("ground_%d_%d_0" % [t.x, t.y])
	return (n.get_meta("terrain") as TerrainTileData).low if n and n.has_meta("terrain") else -1000.0
