class_name WorldSound
extends Node3D
## What is heard round the listener: leaves, birds or crickets, water, a town, the mountains, tunnels. It looks at
## what the map has loaded nearby; nothing is placed by hand.

const EAR := 1.0
const WOOD_BIRDS := ["blackbird", "blackcap", "robin", "blackcap", "robin", "crow"]
const TOWN_BIRDS := ["blackbird", "robin", "blackbird"]

var world: TicinoWorld
var solids: NearSolids
var forest := 0.0              ## 0...1, how much of each is near
var town := 0.0
var water := 0.0
var wild := 0.0                ## a river and not a lake
var tunnel := 0.0
var height := 0.0
var _now := {"forest": 0.0, "town": 0.0, "water": 0.0, "wild": 0.0, "tunnel": 0.0}
var _water_at := Vector3.ZERO  # relative to the listener
var _wait := 0.0
var _turn := 0
var _bird_in := 3.0
var _cows_in := 12.0
var _loops := {}
var _shots: Array[AudioStreamPlayer3D] = []
var _next := 0
var _rivers := {}              # mesh -> some of its points
var _rung := -1
var _toll := 0
var _toll_in := 0.0
var _bell_at := Vector3(0, 30, -170).rotated(Vector3.UP, 0.7)


func _init(w: TicinoWorld, s: NearSolids) -> void:
	world = w
	solids = s


func _ready() -> void:
	for k in ["leaves", "mountain_wind", "crickets", "town", "tunnel", "day_birds"]:
		var p := AudioStreamPlayer.new()
		p.stream = Sound.stream(k, true)
		p.bus = "Ambiente"
		add_child(p)
		_loops[k] = p
	for k in ["lake", "stream"]:
		var p := AudioStreamPlayer3D.new()
		p.stream = Sound.stream(k, true)
		p.bus = "Ambiente"
		p.unit_size = 14.0
		p.panning_strength = 0.8
		add_child(p)
		_loops[k] = p
	for i in 8:
		var p := AudioStreamPlayer3D.new()
		p.bus = "Ambiente"
		p.unit_size = 16.0
		p.panning_strength = 1.0
		add_child(p)
		_shots.append(p)


## `ear`: the camera's place. Returns how much of a tunnel is round it.
func update(ear: Vector3, speed: float, dt: float) -> float:
	global_position = ear       # its players stand relative to the listener, so no origin shift is heard
	height = ear.y
	_wait -= dt
	if _wait <= 0.0:
		_wait = 0.12
		_turn = (_turn + 1) % 3
		match _turn:
			0: _now.tunnel = _roof(ear)
			1: _look_round(ear)
			2: _look_water(ear)
	for k: String in _now:
		set(k, lerpf(get(k), _now[k], 1.0 - exp(-dt * (4.0 if k == "tunnel" else 0.8))))
	var open := 1.0 - tunnel
	var night := _night()
	# at speed the wind and the tyres cover it all, and the birds of a wood would fly past the ear
	var calm := (1.0 - smoothstep(8.0, 32.0, speed)) * (1.0 - 0.92 * smoothstep(0.0, 0.5, Daylight.rain))      # birds are silent in the rain
	voice(_loops.leaves, 0.42 * pow(forest, 0.7) * open * (0.35 + 0.65 * calm))
	voice(_loops.day_birds, 0.6 * forest * open * (1.0 - night) * calm)
	voice(_loops.mountain_wind, 0.55 * smoothstep(700.0, 2000.0, height) * open * (1.0 - 0.5 * forest))
	voice(_loops.town, 0.30 * town * open * (1.0 - 0.6 * night))
	voice(_loops.crickets, 0.22 * night * (1.0 - smoothstep(900.0, 1500.0, height)) * (1.0 - 0.6 * town) * open * calm)
	voice(_loops.tunnel, 0.55 * tunnel)
	_loops.lake.position = _water_at
	_loops.stream.position = _water_at
	voice(_loops.lake, 0.8 * water * (1.0 - wild) * open)
	voice(_loops.stream, 0.9 * water * wild * open)
	if open > 0.6:
		_birds(dt, night, calm)
		_bells(dt)
	return tunnel


func _night() -> float:
	var h := Sound.hour
	return clampf(maxf(1.0 - (h - 5.0) / 1.2, (h - 20.5) / 1.2), 0.0, 1.0)


static func voice(p: Node, volume: float) -> void:
	if volume < 0.003:
		if p.playing:
			p.stop()
		return
	Sound.loud(p, linear_to_db(volume))
	if not p.playing:
		p.play(randf() * 5.0)


func _shot(file: String, at: Vector3, volume: float) -> void:
	var p := _shots[_next]
	_next = (_next + 1) % _shots.size()
	p.stream = Sound.stream(file)
	p.position = at
	p.volume_db = linear_to_db(maxf(volume, 0.001))
	p.pitch_scale = randf_range(0.95, 1.06)
	p.play()


# ---------------------------------------------------------------- what sings and rings
func _birds(dt: float, night: float, calm: float) -> void:
	_bird_in -= dt
	if _bird_in <= 0.0:
		var many := clampf(forest * 1.2 + town * 0.45 + 0.12, 0.0, 1.0)
		_bird_in = randf_range(0.7, 3.2) / maxf(many * calm, 0.06)
		var kind := ""
		if night > 0.5:
			if forest > 0.3 and randf() < 0.12 * calm:
				kind = "owl"
		elif water > 0.35 and wild < 0.5 and randf() < 0.35:
			kind = "crow"
		elif height > 1900.0:
			kind = "crow" if randf() < 0.3 else ""
		elif calm > 0.1:
			kind = (TOWN_BIRDS if town > forest else WOOD_BIRDS).pick_random()
		if kind != "":
			var a := randf() * TAU
			var d := randf_range(14.0, 55.0) * (2.0 if kind in ["crow", "owl"] else 1.0)
			_shot("bird_%s_%d" % [kind, randi() % Sound.count("bird_" + kind)], Vector3(cos(a) * d, randf_range(3, 14), sin(a) * d),
					randf_range(0.35, 0.8) * calm)
	_cows_in -= dt
	if _cows_in <= 0.0:
		_cows_in = randf_range(8.0, 20.0)
		# alpine pastures: open ground, high up, by day
		if height > 750.0 and height < 2300.0 and forest < 0.35 and town < 0.5 and night < 0.5 and calm > 0.2:
			var a := randf() * TAU
			var d := randf_range(60.0, 150.0)
			_shot("bell_cows_%d" % (randi() % Sound.count("bell_cows")), Vector3(cos(a) * d, 0, sin(a) * d), 0.9 * calm)


## A church strikes the hours, and once at the half, by the player's clock.
func _bells(dt: float) -> void:
	var t := Time.get_time_dict_from_system()
	var mark: int = t.hour * 2 + (1 if t.minute >= 30 else 0)
	if _rung < 0:
		_rung = mark
	if mark != _rung:
		_rung = mark
		if town > 0.3:
			_toll = 1 if mark % 2 else (t.hour + 11) % 12 + 1
	_toll_in -= dt
	if _toll > 0 and _toll_in <= 0.0:
		_toll -= 1
		_toll_in = 2.3
		_shot("bell_church", _bell_at, 1.6)


# ---------------------------------------------------------------- what is near
func _roof(ear: Vector3) -> float:
	var space := get_world_3d().direct_space_state
	var n := 0.0
	for d: Vector3 in [Vector3.UP, Vector3(0.45, 1, 0), Vector3(-0.45, 1, 0), Vector3(0, 1, 0.8), Vector3(0, 1, -0.8)]:
		var q := PhysicsRayQueryParameters3D.create(ear + Vector3(0, 0.3, 0), ear + d.normalized() * 22.0, 1)
		q.hit_back_faces = true
		if space.intersect_ray(q):
			n += 0.2
	return smoothstep(0.5, 1.0, n)


func _look_round(ear: Vector3) -> void:
	var trees := 0.0
	var things := 0.0
	for t: Variant in solids._tiles:
		if not is_instance_valid(t):
			continue
		for e: Dictionary in solids._tiles[t]:
			if not is_instance_valid(e.chunk):
				continue                    # a tile leaves in slices
			var c: Vector3 = t.position + e.chunk.position - ear
			var d := Vector2(c.x, c.z).length()
			if d > 130.0:
				continue
			var k: float = e.chunk.xf.size() / 12.0 * (1.0 - d / 130.0)
			if e.rule.kind == "post" and e.rule.stuff == "wood":
				trees += k
			elif e.rule.has("kg") or e.rule.kind == "post":
				things += k
	_now.forest = clampf(trees / 55.0, 0.0, 1.0)
	_now.town = clampf(things / 14.0, 0.0, 1.0)


func _look_water(ear: Vector3) -> void:
	var best := 90.0
	var at := Vector3.ZERO
	var river := false
	for k: String in world.loaded:
		if not k.begins_with("objects"):
			continue
		var tile: Node3D = world.loaded[k]
		var far := tile.position + Vector3(192, 0, -192) - ear
		if maxf(absf(far.x), absf(far.z)) > 192.0 + best:
			continue
		if not tile.has_meta("water"):
			tile.set_meta("water", tile.get_children().filter(func(c: Node) -> bool:
				return c is MeshInstance3D and c.mesh and c.visibility_range_begin == 0.0 and ".water" in c.mesh.resource_path))
		for c: Variant in tile.get_meta("water"):
			if not is_instance_valid(c):
				continue
			var from: Vector3 = tile.position + c.position
			if "gen.water" in c.mesh.resource_path:
				# a lake is a level sheet that runs on under the land: look where the ground is below it
				var box: AABB = c.mesh.get_aabb()
				for r: float in [8.0, 22.0, 45.0, 75.0]:
					if r >= best:
						break
					for i in 8:
						var a := TAU * i / 8.0
						var p := ear + Vector3(cos(a) * r, 0, sin(a) * r)
						var q := p - from
						if q.x < box.position.x or q.x > box.end.x or q.z < box.position.z or q.z > box.end.z:
							continue
						if _ground(p) < from.y - 0.1 and r < best:
							best = r
							at = Vector3(p.x, from.y, p.z) - ear
							river = false
			else:
				for v: Vector3 in _points(c.mesh):
					var d: float = (c.basis * v + from - ear).length()
					if d < best:
						best = d
						at = c.basis * v + from - ear
						river = true
	_now.water = clampf(1.15 - best / 75.0, 0.0, 1.0) if best < 90.0 else 0.0
	if best < 90.0:
		_now.wild = 1.0 if river else 0.0
		_water_at = at


func _ground(p: Vector3) -> float:
	var t := WorldOrigin.tile_at(p)
	var n: Node = world.loaded.get("ground_%d_%d_0" % [t.x, t.y])
	if n == null or not n.has_meta("terrain"):
		return INF
	var l := WorldOrigin.local_at(p)
	return (n.get_meta("terrain") as TerrainTileData).height_at(l.x, -l.z)


func _points(mesh: Mesh) -> PackedVector3Array:
	if not _rivers.has(mesh):
		var all: PackedVector3Array = mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
		var some := PackedVector3Array()
		for i in range(0, all.size(), maxi(all.size() / 250, 1)):
			some.append(all[i])
		_rivers[mesh] = some
	return _rivers[mesh]
