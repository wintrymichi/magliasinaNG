class_name People
extends Node3D
## The people on the street: they stand and walk beside the roads near the player, talk to each other, take fright when a car passes too close, answer the
## horn, and have a word for who stops or comes on foot. What they say is in lines.json (godot/people/script.py writes it); a line without a recording
## (Voices) is a subtitle only. They are never hurt: who is run over gets up and complains.

const FILE := "res://people/lines.json"
const AMOUNT := [0, 6, 12, 22]
const NEAR_M := 16.0                      ## nobody appears nearer
const SEEN_M := 62.0                      ## nor nearer than this where the player looks
const FAR_M := 105.0                      ## nobody appears farther
const GONE_M := 135.0
const LAYER := 16                         ## their bodies: only who walks runs into them
const EARSHOT := 26.0
## Who is how likely where: everywhere, then near places with such a name.
const USUAL := {"ermes": 1.0, "marisa": 1.2, "kevin": 1.0, "fiduciario": 0.7, "urs": 0.8, "salvatore": 1.0, "bernasconi": 0.5, "cantoniere": 0.7, "giulia": 1.2,
		"contessa": 0.25, "ornella": 0.7, "nello": 0.7}
const LOCAL := {
	"lugano": {"fiduciario": 3.0, "giulia": 1.6, "contessa": 0.8, "ermes": 0.4}, "ponte_tresa": {"salvatore": 5.0, "bernasconi": 1.2}, "chiasso": {"salvatore": 4.0, "fiduciario": 1.5},
	"stabio": {"salvatore": 3.0}, "mendrisio": {"salvatore": 2.0, "nello": 2.0}, "ascona": {"contessa": 4.0, "urs": 3.0}, "locarno": {"urs": 2.5, "contessa": 1.0},
	"brissago": {"urs": 2.0, "contessa": 1.5}, "airolo": {"cantoniere": 3.0, "urs": 2.0}, "verzasca": {"urs": 3.5, "ermes": 2.0}, "sonogno": {"urs": 3.0, "ermes": 2.5},
	"gurin": {"urs": 3.0, "ermes": 2.5}, "foroglio": {"urs": 3.0, "ornella": 2.5}, "bellinzona": {"giulia": 1.8, "cantoniere": 1.3}, "gandria": {"urs": 2.5}, "morcote": {"urs": 2.5, "contessa": 1.5}}
## "@valle" in lines.json: these are valleys.
const VALLEYS := ["verzasca", "sonogno", "gurin", "foroglio", "maggia", "onsernone", "blenio", "leventina", "mogno", "corippo", "aranno", "arosio", "breno", "miglieglia"]
## What one does while standing there.
const HABITS := {"ermes": ["hips", "drink", "", "crossed"], "marisa": ["hips", "", "think"], "kevin": ["phone", "call", "phone", ""], "fiduciario": ["call", "", "think"],
		"urs": ["", "think", "point", "hips"], "salvatore": ["", "crossed", ""], "bernasconi": ["radar", "radar", "hips"], "cantoniere": ["drink", "hips", "crossed"],
		"giulia": ["phone", "phone", "crossed", ""], "contessa": ["", "hips", "think"], "ornella": ["hips", "crossed", ""], "nello": ["hips", "think", ""]}

const NO_PAVEMENT := ["GRASS", "LEAVES_STRONG", "LEAVES_THIN", "WATER", "ROCK", "METAL", "GLASS", "DIRT"]
enum { PASS, GREET, TALK, HORN, NEAR, HIT }

class One:
	var person: Person
	var at := Vector3.ZERO                # feet, scene
	var link := -1
	var s := 0.0
	var off := 0.0
	var edge := 0.0                       # where the pavement begins
	var spot := Vector3.INF               # where who does not walk belongs, INF: here
	var way := 1.0                        # along the lane or against it
	var walks := false
	var pace := 1.3
	var pause := 0.0
	var home_yaw := 0.0
	var with_: One                        # the other one of a scene
	var scene := {}
	var scene_at := 0
	var scene_in := 0.0
	var away := Vector3.ZERO              # jumps aside, m/s
	var away_s := 0.0
	var fly := Vector3.ZERO
	var spin := 0.0
	var tilt := 0.0
	var down := -1.0                      # s on the ground after a hit, -1: on the feet
	var in_air := false
	var ground := 0.0
	var probe := 0.0
	var mind := 0.0                       # s left of what it does now because of the player
	var habit_in := 0.0
	var habit := ""
	var angry := 0.0
	var cool := {}                        # kind of event -> clock when it may answer again
	var greeted := false
	var said := []                        # of the chat, what was said already
	var wait := 0.0                       # s since the last update of the figure
	var body: StaticBody3D
	var bark := ""                        # said as soon as it can speak


var game: Game
var on := true
var all: Array[One] = []
var names := {}
var horn := false                         ## tests press it here
var region := ""                          ## name of the nearest place
var ui := Said.new()
var speaking: One
var line := {}
var stats := {"spawned": 0, "tried": 0, "frame_ms": 0.0}
var _by := {}                             # who -> when -> lines
var _scenes: Array = []
var _net: TrafficNet
var _models := {}                         # name -> PackedScene
var _pool := {}                           # name -> figures that nobody is; making one takes as long as many pictures of it
var _made := {}                           # name -> how many there are
var _showing: Person                      # one of them, tiny before the camera: its memory on the card is made now
var _shown := 0
var _looking := false                     # _spawn_some() is at it, over several pictures
var _slice := 0                           # us, when its part in this picture began
var _slices := 0                          # us of it since the last entry in stats.log
var _epoch := 0                           # counts what makes a place found meanwhile wrong
var _misses := 0
var _here := Vector2i(1 << 30, 0)
var _asked := false
var _try_in := 0.0
var _fresh := 0.0                         # s in which people may appear in sight: the loading screen is there
var _rank := -1
var _left := 0.0                          # s of the line
var _long := 1.0
var _parts := PackedStringArray()
var _voice := AudioStreamPlayer3D.new()
var _ducked := false
var _clock := 0.0
var _stood := 0.0                         # s since the car stopped
var _pass_in := 0.0
var _quiet := 0.0                         # s until somebody speaks to himself again
var _region_in := 0.0
var _horn_was := false
var _own: TrafficNet
var _task := -1


func _init(g: Game) -> void:
	game = g


func _ready() -> void:
	var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(FILE))
	names = d.names
	for l: Dictionary in d.lines:
		_by.get_or_add(l.who, {}).get_or_add(l.when, []).append(l)
	_scenes = d.scenes
	_voice.bus = "Gente"
	_voice.unit_size = 7.0
	_voice.max_distance = 60.0
	_voice.finished.connect(func() -> void: _left = minf(_left, 0.3))
	add_child(_voice)
	add_child(ui)
	# the letters of the subtitles are drawn now, not at the first word
	for f: Array in [[500, 23], [800, 16], [800, 18], [500, 18]]:
		ui.warm(f[0], f[1])
	WorldOrigin.shifted.connect(func(by: Vector3) -> void:
		_epoch += 1
		for o in all:
			o.at += by
			if o.spot != Vector3.INF:
				o.spot += by
			o.ground += by.y
			o.person.global_position += by
			if o.body:
				o.body.global_position += by)


func _exit_tree() -> void:
	if _task >= 0:
		WorkerThreadPool.wait_for_task_completion(_task)
	_duck(false)


func amount() -> int:
	if not on or game.trial.active():
		return 0
	var n: int = AMOUNT[Driving.get_option("people")]
	var h: float = game.daylight.hour
	return n if h > 6.5 and h < 21.5 else ceili(n * 0.35)


## The player is put somewhere. `anew`: the map is another one.
func restart(anew: bool) -> void:
	_fresh = 5.0
	_stood = -3.0
	_epoch += 1
	_misses = 0
	_here = Vector2i(1 << 30, 0)
	if anew:
		for o in all.duplicate():
			_remove(o)


func _remove(o: One) -> void:
	if o not in all:
		return
	if speaking == o:
		_hush()
	if o.with_:
		o.with_.with_ = null
		o.with_.scene = {}
	all.erase(o)
	o.person.visible = false
	_pool[o.person.who].append(o.person)
	if o.body:
		o.body.queue_free()


# ---------------------------------------------------------------- files
## True when the figures and the roads are there. Everything is read beside the game: load() on the main thread could wait for the map's threads for ever.
func _have() -> bool:
	if not _asked:
		_asked = true
		for n: String in Person.NAMES:
			ResourceLoader.load_threaded_request(Person.file(n))
		ResourceLoader.load_threaded_request("res://shaders/person.gdshader")
		if game.traffic.sim == null:
			_own = TrafficNet.new()
			_task = WorkerThreadPool.add_task(_own.load_file)
		return false
	if _net == null:
		if game.traffic.sim:
			_net = game.traffic.sim.net
		elif _own == null:                    # the traffic is about to have it
			return false
		elif _task >= 0 and WorkerThreadPool.is_task_completed(_task):
			WorkerThreadPool.wait_for_task_completion(_task)
			_task = -1
			_net = _own
		if _net == null or _net.count == 0:
			return false
	if Person.shader == null:
		if ResourceLoader.load_threaded_get_status("res://shaders/person.gdshader") == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			return false
		Person.shader = ResourceLoader.load_threaded_get("res://shaders/person.gdshader")
	for n: String in Person.NAMES:
		if not _models.has(n):
			if ResourceLoader.load_threaded_get_status(Person.file(n)) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
				return false
			_models[n] = ResourceLoader.load_threaded_get(Person.file(n))
			if _models.size() == Person.NAMES.size():
				# the card's programs for them are made now, not when the first one comes round a corner
				add_child(DrawAhead.new(func() -> Array: return [Person.new("ermes", _models.ermes)]))
			return false                         # one a picture
	_stock()
	return true


## The figures are made ahead, one at a time: behind the loading screen, later with long pauses.
func _stock() -> void:
	if _showing:
		_shown += 1
		var cam := get_viewport().get_camera_3d()
		if cam:
			_showing.global_position = cam.global_position - cam.global_basis.z * 3.0
		if _shown < 3:
			return
		_showing.visible = false
		_showing.scale = Vector3.ONE * _showing.tall
		_pool[_showing.who].append(_showing)
		_showing = null
	if not game.loading.visible and (Engine.get_process_frames() % 20 or _fresh > 0.0):
		return
	var each := ceili(amount() / float(Person.NAMES.size()))
	for n: String in Person.NAMES:
		if _made.get(n, 0) < each:
			_showing = _make(n)
			_showing.visible = true
			_showing.scale = Vector3.ONE * 0.001
			_shown = 0
			return


func _make(who: String) -> Person:
	var p := Person.new(who, _models[who])
	p.visible = false
	p.mesh.visibility_range_end = GONE_M + 15.0
	_made[who] = _made.get(who, 0) + 1
	_pool.get_or_add(who, [])
	add_child(p)
	return p


func _free(who: String) -> bool:
	return not _pool.get(who, []).is_empty()


## To be awaited between two looks into the world: goes on in the next picture when this one has given enough. False: start again, all has moved.
func _breath() -> bool:
	if Time.get_ticks_usec() - _slice < (2000 if _fresh > 0.0 or game.loading.visible else 110):
		return true
	var was := _epoch
	_slices += Time.get_ticks_usec() - _slice
	await get_tree().process_frame
	_slice = Time.get_ticks_usec()
	return was == _epoch and on and all.size() < amount()


# ---------------------------------------------------------------- where they stand
func _space() -> PhysicsDirectSpaceState3D:
	return get_world_3d().direct_space_state


## The ground under `p`, looked for from 1.6 m above to 3 m below.
func _ground(p: Vector3) -> Dictionary:
	return _space().intersect_ray(PhysicsRayQueryParameters3D.create(p + Vector3(0, 1.6, 0), p - Vector3(0, 3.0, 0), Car.GROUND))


func _room(p: Vector3, mask := Car.GROUND | Car.LOOSE | Car.FIXED) -> bool:
	var q := PhysicsShapeQueryParameters3D.new()
	var c := CapsuleShape3D.new()
	c.radius = 0.3
	c.height = 1.35
	q.shape = c
	q.transform.origin = p + Vector3(0, 1.1, 0)
	q.collision_mask = mask
	q.exclude = [game.car.get_rid()]
	return _space().intersect_shape(q, 1).is_empty()


func _lane_point(l: int, s: float) -> Vector3:
	return _net.place(l, s, WorldOrigin.tile.x * 38400, -WorldOrigin.tile.y * 38400)


func _lane_way(l: int, s: float) -> Vector3:
	var e := minf(s + 1.0, _net.length(l))
	var d := _lane_point(l, e) - _lane_point(l, e - 1.0)
	return Vector3(d.x, 0, d.z).normalized()


## Metres from `p` to the middle of the nearest lane, up to 6.
func _off_road(p: Vector3) -> float:
	var c := _cell(p)
	var best := 6.0
	for i in range(-1, 2):
		for k in range(-1, 2):
			best = _off_cell(c + Vector2i(i, k), p, best)
	return best


func _cell(p: Vector3) -> Vector2i:
	return Vector2i(floori((p.x + WorldOrigin.tile.x * 384.0) / TrafficNet.CELL), floori((p.z - WorldOrigin.tile.y * 384.0) / TrafficNet.CELL))


func _off_cell(c: Vector2i, p: Vector3, best: float) -> float:
	var ox := WorldOrigin.tile.x * 38400
	var oz := -WorldOrigin.tile.y * 38400
	var m := Vector2(p.x, p.z)
	var pt := _net.pt
	for l: int in _net.cells.get(c, []):
		var a := _net.first_pt[l]
		var b := _net.first_pt[l + 1] - 1
		var near := Vector2((pt[a * 3] - ox) * 0.01, (pt[a * 3 + 2] - oz) * 0.01)
		if near.distance_to(m) > _net.pt_s[b] + 8.0 or absf(pt[a * 3 + 1] * 0.01 - p.y) > 60.0:
			continue
		for n in range(a + 1, b + 1):
			var to := Vector2((pt[n * 3] - ox) * 0.01, (pt[n * 3 + 2] - oz) * 0.01)
			best = minf(best, Geometry2D.get_closest_point_to_segment(m, near, to).distance_to(m))
			near = to
	return best


## Somewhere beside a road with houses, {}: this time nothing.
func _find() -> Dictionary:
	var here := game.car.global_position
	var far := randf_range(NEAR_M, FAR_M) if randf() < 0.7 else randf_range(NEAR_M, 45.0)
	var a := randf() * TAU
	var v := game.car.linear_velocity
	if v.length() > 6.0:                       # rather where the player goes
		a = atan2(v.z, v.x) + randfn(0.0, 0.6)
	var around := here + Vector3(cos(a), 0, sin(a)) * far
	var cell := Vector2i(floori((around.x + WorldOrigin.tile.x * 384.0) / TrafficNet.CELL), floori((around.z - WorldOrigin.tile.y * 384.0) / TrafficNet.CELL))
	var some: PackedInt32Array = _net.cells.get(cell, PackedInt32Array())
	if some.is_empty():
		return {}
	var best := -1
	var best_s := 0.0
	var best_m := 30.0
	for i in 14:
		var l := some[randi() % some.size()]
		if _net.flags[l] & (TrafficNet.FAST | TrafficNet.TUNNEL | TrafficNet.ACROSS | TrafficNet.RING | TrafficNet.OUTSIDE) or _net.limit[l] > 45 or _net.right[l] >= 0:
			continue
		var m := _net.length(l)
		if m < 14.0:
			continue
		var s := randf_range(4.0, m - 4.0)
		var d := _lane_point(l, s).distance_to(around)
		if d < best_m:
			best = l
			best_s = s
			best_m = d
	if best < 0:
		return {}
	var p := _lane_point(best, best_s)
	if p.distance_to(here) > FAR_M:
		return {}
	var way := _lane_way(best, best_s)
	var right := Vector3(-way.z, 0, way.x)
	_misses += 1
	var edge := await _kerb(p, right)
	if edge < 0.0:
		return {}
	for more: float in [0.75, 1.15, 1.6]:
		if not await _breath():
			return {}
		var off := edge + more
		if not _on_pavement(best, best_s, off, edge, p.y):
			return {}
		var at := _stand(p + right * off, p.y)
		if at == Vector3.INF:
			continue
		var free := 6.0
		for i in 9:
			if free > 1.8:
				if not await _breath():
					return {}
				free = _off_cell(_cell(at) + Vector2i(i % 3 - 1, i / 3 - 1), at, free)
		if free > 1.8:
			return {"at": at, "link": best, "s": best_s, "off": off, "edge": edge, "street": -right, "way": way}
	return {}


## Metres from the lane's middle to where the pavement begins behind its kerb, -1: there is none. The pavements are of asphalt as the road or of stone: what
## tells them apart is the kerb, a strip of CONCRETE or a small step up.
func _kerb(p: Vector3, right: Vector3) -> float:
	var road := ""
	var was := 0.0
	for i in 24:
		if not await _breath():
			return -1.0
		var off := 0.75 + i * 0.25
		var g := _ground(p + right * off)
		if g.is_empty():
			return -1.0
		var h: float = g.position.y
		var on_ := game.world.ground_name(g.collider, g.position)
		if road == "":
			road = on_
			was = h
			if road not in ["ASPHALT", "ASPHALT_OLD", "COBBLESTONE", "CONCRETE"]:
				return -1.0
			continue
		if h - was > 0.3 or h - was < -0.15 or on_ in NO_PAVEMENT:
			return -1.0
		if on_ == "CONCRETE" and road != "CONCRETE" or on_ == "COBBLESTONE" and road != "COBBLESTONE" or h - was > 0.05:
			return off
		was = h
	return -1.0


## Is `off` still on the pavement at this place of the lane? It lies higher than the road just before the kerb.
func _on_pavement(link: int, s: float, off: float, edge: float, y: float) -> bool:
	var p := _lane_point(link, s)
	var w := _lane_way(link, s)
	var right := Vector3(-w.z, 0, w.x)
	var road := _ground(Vector3(p.x, y, p.z) + right * (edge - 0.4))
	var walk := _ground(Vector3(p.x, y, p.z) + right * off)
	if road.is_empty() or walk.is_empty():
		return false
	var up: float = walk.position.y - road.position.y
	return up > 0.025 and up < 0.45 and game.world.ground_name(walk.collider, walk.position) not in NO_PAVEMENT


## Can one stand there? Returns the place on the ground, or INF.
func _stand(p: Vector3, near_y: float) -> Vector3:
	var hit := _ground(p)
	if hit.is_empty() or hit.normal.y < 0.94 or absf(hit.position.y - near_y) > 1.1:
		return Vector3.INF
	var ground: String = game.world.ground_name(hit.collider, hit.position)
	if ground in NO_PAVEMENT:
		return Vector3.INF
	return hit.position if _room(hit.position) else Vector3.INF


## Metres of free way beside the road, both ways together.
func _stretch(f: Dictionary) -> float:
	var out := 0.0
	for way: float in [-1.0, 1.0]:
		var y: float = f.at.y
		for i in range(1, 9):
			if not await _breath():
				return 0.0
			var s: float = f.s + way * i * 1.5
			if s < 2.0 or s > _net.length(f.link) - 2.0:
				break
			var w := _lane_way(f.link, s)
			var at := _ahead(_lane_point(f.link, s) + Vector3(-w.z, 0, w.x) * f.off, y)
			if at == Vector3.INF or not _on_pavement(f.link, s, f.off, f.edge, at.y):
				break
			y = at.y
			out += 1.5
	return out


## Can one go on to there from the height `y`? INF: no.
func _ahead(p: Vector3, y: float) -> Vector3:
	var g := _ground(Vector3(p.x, y, p.z))
	if g.is_empty() or absf(g.position.y - y) > 0.42 or g.normal.y < 0.82 or not _room(g.position) or game.world.ground_name(g.collider, g.position) == "WATER":
		return Vector3.INF
	return g.position


func _hidden(p: Vector3) -> bool:
	if _fresh > 0.0:
		return true
	var d := p.distance_to(game.car.global_position)
	if d < NEAR_M:
		return false
	var cam := game.camera
	return d > SEEN_M or not cam.is_position_in_frustum(p + Vector3(0, 1, 0)) and not cam.is_position_in_frustum(p + Vector3(0, 1, 0) + cam.global_basis.x * 2.0) \
			and not cam.is_position_in_frustum(p + Vector3(0, 1, 0) - cam.global_basis.x * 2.0)


func _pick(not_ := "") -> String:
	var w := USUAL.duplicate()
	for k: String in LOCAL:
		if k in region:
			for n: String in LOCAL[k]:
				w[n] = LOCAL[k][n]
	for o in all:
		if w.has(o.person.who):
			w[o.person.who] *= 0.22               # not twice the same in sight
	w.erase(not_)
	var sum := 0.0
	for n: String in w:
		if not _free(n):
			w[n] = 0.0
		sum += w[n]
	if sum <= 0.0:
		return ""
	var r := randf() * sum
	for n: String in w:
		r -= w[n]
		if r <= 0.0 and w[n] > 0.0:
			return n
	return ""


func _spawn_some() -> void:
	_looking = true
	_slice = Time.get_ticks_usec()
	stats.tried += 1
	var was := _misses
	await _spawn_at(await _find())
	if _misses == was:
		_try_in = 0.0                          # only the map of the roads was asked, that costs next to nothing
	_slices += Time.get_ticks_usec() - _slice
	_looking = false


func _spawn_at(f: Dictionary) -> void:
	if f.is_empty() or not _hidden(f.at):
		return
	for o in all:
		if o.at.distance_to(f.at) < 7.0:
			return
	var room := amount() - all.size()
	var pairs := all.filter(func(o: One) -> bool: return o.with_ != null).size() / 2
	if room >= 2 and pairs < ceili(amount() / 6.0) and randf() < 0.5:
		# two who stand together and have something to say to each other
		var some := _scenes.filter(func(s: Dictionary) -> bool:
			return not all.any(func(o: One) -> bool: return o.scene == s or o.person.who in s.who) and s.who.all(_free))
		if some:
			var sc: Dictionary = some.pick_random()
			var b: Vector3 = _stand(f.at + f.way * 1.15, f.at.y)
			if b != Vector3.INF and _on_pavement(f.link, minf(f.s + 1.15, _net.length(f.link)), f.off, f.edge, f.at.y):
				_misses = 0
				var one := _new(sc.who[0], f.at, f)
				var two := _new(sc.who[1], b, f)
				for o: One in [one, two]:
					o.scene = sc
					o.scene_in = randf_range(0.3, 2.0)
				one.with_ = two
				two.with_ = one
				one.home_yaw = _yaw_to(one.at, two.at) + 0.35
				two.home_yaw = _yaw_to(two.at, one.at) - 0.35
				one.person.rotation.y = one.home_yaw
				two.person.rotation.y = two.home_yaw
				return
	var walks := randf() < 0.75 and await _stretch(f) > 9.0
	if not await _breath() or not _hidden(f.at):
		return
	var who := _pick()
	if who:
		_misses = 0
		add(who, f, walks)


## One more at a place of _find(); tests call it too.
func add(who: String, f: Dictionary, walks: bool) -> One:
	var o := _new(who, f.at, f)
	o.walks = walks and who != "bernasconi" and who != "cantoniere"
	o.way = -1.0 if randf() < 0.5 else 1.0
	o.pace = {"ermes": 0.95, "marisa": 1.1, "contessa": 1.0, "urs": 1.25, "kevin": 1.35, "salvatore": 1.55, "giulia": 1.5}.get(who, 1.3) * randf_range(0.93, 1.07)
	var street: Vector3 = f.get("street", Vector3.FORWARD)
	o.home_yaw = atan2(-street.x, -street.z) + randf_range(-0.7, 0.7)
	if who == "bernasconi":
		var w: Vector3 = f.get("way", Vector3.FORWARD)
		o.home_yaw = atan2(w.x, w.z)             # the radar looks at who comes
	o.person.rotation.y = o.home_yaw
	return o


func _new(who: String, at: Vector3, f: Dictionary) -> One:
	var o := One.new()
	o.person = _pool[who].pop_back() if _free(who) else _make(who)
	o.person.fresh()
	o.person.visible = true
	o.at = at
	o.ground = at.y
	o.link = f.get("link", -1)
	o.s = f.get("s", 0.0)
	o.off = f.get("off", 0.0)
	o.edge = f.get("edge", 0.0)
	o.spot = at
	o.probe = randf() * 0.1
	o.wait = randf() * 0.05
	o.habit = HABITS[who].pick_random()
	o.habit_in = randf_range(6.0, 18.0)
	o.person.heat = 1.0 if who == "nello" else 0.0
	o.person.global_position = at
	o.person.update(0.02)
	all.append(o)
	stats.spawned += 1
	return o


static func _yaw_to(a: Vector3, b: Vector3) -> float:
	return atan2(a.x - b.x, a.z - b.z)


# ---------------------------------------------------------------- what happens
func _process(dt: float) -> void:
	_clock += dt
	if game._moving or game.menu.visible or game.loading.visible:
		ui.visible = false
		if _voice.playing:
			_voice.stream_paused = true
		if game.loading.visible and not game._moving and amount() > 0 and _have():
			_fill(dt)
		return
	ui.visible = true
	_voice.stream_paused = false
	var t0 := Time.get_ticks_usec()
	_fresh = maxf(_fresh - dt, 0.0)
	if amount() > 0 and _have():
		_fill(dt)
	if stats.has("fills"):
		stats.fills.append((Time.get_ticks_usec() - t0 + _slices) / 1000.0)
	_region_in -= dt
	if _region_in < 0.0:
		_region_in = 3.0
		_look_where()
	var foot := on_foot()
	var me := game.car.global_position
	_events(dt, foot, me)
	var cam := game.camera
	for o: One in all.duplicate():
		var far := o.at.distance_to(me)
		if far > GONE_M or far > 75.0 and not cam.is_position_in_frustum(o.at) and all.size() > amount() or amount() == 0 and far > 30.0:
			if speaking != o:
				_remove(o)
				continue
		# who is far or behind the player's back thinks and moves in fewer, longer steps, and glides on between them
		o.wait += dt
		var every := 0.0 if far < 12.0 or o.in_air or o.down >= 0.0 or o.away_s > 0.0 else (0.03 if far < 28.0 else 0.062)
		if far > 6.0 and o.wait < 0.2 and o.wait >= every and not cam.is_position_in_frustum(o.at + Vector3(0, 1, 0)):
			every = 0.2
		if o.wait >= every:
			_live(o, o.wait, foot, me, far)
			_draw(o, o.wait, far < 22.0)
			o.wait = 0.0
			o.person.mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if far < 38.0 else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif o.person.velocity != Vector3.ZERO:
			o.person.position += o.person.velocity * dt
	_speak(dt, me)
	_hint(foot, me)
	if stats.has("log"):
		stats.log.append((Time.get_ticks_usec() - t0 + _slices) / 1000.0)
	_slices = 0
	stats.frame_ms = lerpf(stats.frame_ms, (Time.get_ticks_usec() - t0) / 1000.0, 0.05)


func on_foot() -> bool:
	return game.ride != null and game.ride.spec.kind == "foot"


func _fill(dt: float) -> void:
	_try_in -= dt
	if _looking or all.size() >= amount() or _try_in > 0.0:
		return
	_try_in = 0.02 if _fresh > 0.0 else 0.02 + minf(_misses, 60) * 0.001      # where there is no place for them it need not hurry
	_spawn_some()


func _look_where() -> void:
	var me := WorldOrigin.tile_at(game.car.global_position)
	if me == _here:
		return
	_here = me
	var best := 1e9
	region = ""
	for s: Dictionary in game.world.index.spawns:
		var d := Vector2(s.tile - me).length()
		if d < best and d < 9.0:
			best = d
			region = str(s.name).to_lower()


func _is_here(place: String) -> bool:
	return VALLEYS.any(func(v: String) -> bool: return v in region) if place == "valle" else place in region


## What the player does: horn, a car too close, a car that stops.
func _events(dt: float, foot: bool, me: Vector3) -> void:
	var v := game.car.linear_velocity
	var speed := v.length()
	_quiet -= dt
	_stood = _stood + dt if speed < 0.5 and not foot else minf(_stood, 0.0)
	if speed > 3.0:
		_stood = 0.0
	var honks := horn or not game.testing and not foot and Input.is_action_pressed("horn")
	if honks and not _horn_was:
		var some := all.filter(func(o: One) -> bool: return o.at.distance_to(me) < 24.0 and o.down < 0.0 and not o.in_air)
		some.sort_custom(func(a: One, b: One) -> bool: return a.at.distance_squared_to(me) < b.at.distance_squared_to(me))
		for i in mini(some.size(), 4):
			var o: One = some[i]
			o.mind = 2.5
			if o.at.distance_to(me) < 9.0:
				o.person.fright = maxf(o.person.fright, 0.6)
			if i == 0:
				_answer(o, "horn", HORN, 4.0)
	_horn_was = honks
	if foot or game.ride and game.ride.airborne():
		return
	var flat := Vector3(v.x, 0, v.z)
	for o in all:
		if o.down >= 0.0 or o.in_air or absf(o.at.y - me.y) > 3.0:
			continue
		var d := Vector3(o.at.x - me.x, 0, o.at.z - me.z)
		var far := d.length()
		if far > 45.0:
			continue
		if speed > 3.0:
			var t := d.dot(flat) / flat.length_squared()
			var side := d - flat * t
			var miss := side.length()
			var wide := game.car.half.x
			if t > -0.05 and t < 1.15 and miss < wide + 1.0 and o.away_s <= 0.0:
				# out of the way
				var to := side.normalized() if miss > 0.05 else Vector3(-flat.z, 0, flat.x).normalized()
				o.away = to * clampf((wide + 1.7 - miss) / maxf(t, 0.35), 2.0, 5.2)
				o.away_s = 0.75
				o.person.fright = 1.0
				o.mind = 4.0
				o.angry = 4.5
				o.bark = "near"
				if o.with_:
					o.with_.person.fright = 0.8
			elif far < 5.5 and speed > 10.0 and miss < 3.4:
				if o.person.gust.length() < 1.0:
					o.person.gust = flat * clampf(1.4 - miss * 0.3, 0.2, 0.9)
				if speed > 14.0 and o.angry <= 0.0:
					o.person.fright = 0.8
					o.mind = 3.0
					o.angry = 3.5
					o.bark = "near"
			elif far < 15.0 and speed < 14.0 and far > 4.0 and _quiet < 0.0 and randf() < dt * 0.35:
				_quiet = 22.0
				_answer(o, "pass", PASS, 60.0)
			_touch(o, me, v, speed)
		elif _stood > 1.4 and far < 6.5 and o.with_ == null:
			o.mind = maxf(o.mind, 0.5)
			if _answer(o, "stop", GREET, 75.0):
				_stood = -14.0


## The car runs into somebody: a flight as in a cartoon.
func _touch(o: One, me: Vector3, v: Vector3, speed: float) -> void:
	var l := game.car.global_transform.affine_inverse() * o.at
	var h := game.car.half
	if absf(l.x) > h.x + 0.22 or absf(l.z) > h.z + 0.25 or l.y < -1.9 or l.y > h.y * 2.0 + 0.8:
		return
	o.in_air = true
	o.fly = Vector3(v.x, 0, v.z) * 0.62 + (o.at - me).normalized() * 1.5
	o.fly.y = clampf(2.2 + speed * 0.13, 2.4, 6.0)
	o.spin = clampf(speed * 0.45, 2.0, 8.0) * (1.0 if randf() < 0.7 else -1.0)
	o.away_s = 0.0
	o.bark = ""
	o.person.fright = 1.0
	if speaking == o:
		_hush()


## The movement of one.
func _live(o: One, dt: float, foot: bool, me: Vector3, far: float) -> void:
	var p := o.person
	o.mind = maxf(o.mind - dt, 0.0)
	o.angry = maxf(o.angry - dt, 0.0)
	var v := Vector3.ZERO
	if o.in_air:
		o.fly.y -= 9.8 * dt
		o.at += o.fly * dt
		o.tilt += o.spin * dt
		var g := _ground(o.at)
		if g:
			o.ground = g.position.y
		if o.fly.y < 0.0 and o.at.y <= o.ground + 0.12:
			if o.fly.y < -2.5 and o.fly.length() > 4.0:      # once more, lower
				o.fly = Vector3(o.fly.x * 0.45, -o.fly.y * 0.3, o.fly.z * 0.45)
				o.spin *= 0.6
			else:
				o.in_air = false
				o.at.y = o.ground
				o.down = 1.5
		p.velocity = Vector3.ZERO
		return
	if o.down >= 0.0:
		o.down -= dt
		# lies on the back, then gets up
		var lies := -PI / 2.0
		o.tilt = lerp_angle(o.tilt, lies, 1.0 - exp(-dt * 10.0)) if o.down > 0.6 else lerp_angle(o.tilt, 0.0, 1.0 - exp(-dt * 7.0))
		if o.down < 0.0:
			o.tilt = 0.0
			o.link = -1                            # stays there
			o.walks = false
			o.mind = 6.0
			o.bark = "hit"
		return
	if o.away_s > 0.0:
		o.away_s -= dt
		v = o.away
		if not _room(o.at + v.normalized() * 0.55, Car.GROUND | Car.LOOSE | Car.FIXED):
			v = Vector3.ZERO
		o.at += v * dt
	elif o.mind > 0.0 or p.talking:
		pass
	elif not o.walks and o.link >= 0 and Vector2(o.at.x - o.spot.x, o.at.z - o.spot.z).length() > 0.3:
		v = Vector3(o.spot.x - o.at.x, 0, o.spot.z - o.at.z).normalized() * 1.2      # back from the road, where the fright has taken it
		if _room(o.at + v * 0.45, Car.GROUND | Car.LOOSE | Car.FIXED):
			o.at += v * dt
		else:
			v = Vector3.ZERO
			o.spot = o.at
	elif o.scene:
		pass
	elif o.pause > 0.0:
		o.pause -= dt
	elif o.walks and o.link >= 0:
		v = _walk(o, dt)
	o.probe -= dt
	if o.probe < 0.0:
		o.probe = 0.1 if v != Vector3.ZERO else 0.9
		var g := _ground(o.at)
		if g:
			o.ground = g.position.y
		# trees, poles and benches have a body only near the player
		if v == Vector3.ZERO and far < 40.0 and not _room(o.at, Car.LOOSE | Car.FIXED):
			for a in 8:
				var to := o.at + Vector3.FORWARD.rotated(Vector3.UP, a * TAU / 8.0) * 0.8
				var under := _ground(to)
				if under and absf(under.position.y - o.ground) < 0.05 and _room(to):      # and not down from the pavement
					o.at = to
					o.spot = to
					break
	o.at.y = lerpf(o.at.y, o.ground, 1.0 - exp(-dt * 14.0))
	p.velocity = v
	# what it looks at, and what it does with its arms
	var know := foot and far < 6.0 or o.mind > 0.0
	var me_up := me + Vector3(0, 1.6 if foot else 0.95, 0)
	if o.with_:
		var other := o.with_.person
		p.look_at_point = o.with_.at + Vector3(0, 1.55 * other.tall, 0)
		if know and not p.talking and speaking != o.with_:
			p.look_at_point = me_up
	else:
		p.look_at_point = me_up if know else Vector3.INF
	if v.length() > 0.3:
		p.yaw = atan2(-v.x, -v.z) if o.away_s <= 0.0 else _yaw_to(o.at, me)
	elif o.mind > 0.0 and far > 0.5 and o.with_ == null:
		p.yaw = _yaw_to(o.at, me)
	elif not o.walks or o.scene:
		p.yaw = o.home_yaw
	o.habit_in -= dt
	if o.habit_in < 0.0:
		o.habit_in = randf_range(7.0, 20.0)
		o.habit = HABITS[p.who].pick_random()
		if o.walks and randf() < 0.3:
			o.pause = randf_range(3.0, 9.0)
	if not p.talking:
		var busy := o.habit
		if v.length() > 0.3 and busy not in ["phone", "call"]:
			busy = ""
		if o.scene:
			busy = ["crossed", "hips", ""][absi(hash(p.who)) % 3]
		p.gesture = ("fist" if o.angry > 0.0 else "") if o.mind > 0.0 else busy
		p.mood = move_toward(p.mood, -0.8 if o.angry > 0.0 else 0.15, dt * 2.0)
	if o.bark and p.fright < 0.55:
		var b := o.bark
		o.bark = ""
		_answer(o, b, HIT if b == "hit" else NEAR, 3.0)
	# who walks runs into it
	if foot and far < 8.0:
		if o.body == null:
			o.body = StaticBody3D.new()
			o.body.collision_layer = LAYER
			o.body.collision_mask = 0
			var cs := CollisionShape3D.new()
			cs.shape = CylinderShape3D.new()
			cs.shape.radius = 0.24
			cs.shape.height = 1.7
			cs.position.y = 0.9
			o.body.add_child(cs)
			add_child(o.body)
		o.body.global_position = o.at
		if far < 0.72 and game.ride.get("legs") and game.ride.legs.walk.length() > 1.0 and game.ride.legs.walk.normalized().dot((o.at - me).normalized()) > 0.5:
			if _answer(o, "bump", HORN, 9.0):
				o.mind = 3.0
				p.fright = 0.45
				o.away = game.ride.legs.walk.normalized() * 1.4
				o.away_s = 0.25
	elif o.body:
		o.body.queue_free()
		o.body = null


func _walk(o: One, dt: float) -> Vector3:
	var step := o.pace * dt
	var s := o.s + o.way * step
	if s < 2.0 or s > _net.length(o.link) - 2.0:
		_turn_round(o)
		return Vector3.ZERO
	var way := _lane_way(o.link, s)
	var to := _lane_point(o.link, s) + Vector3(-way.z, 0, way.x) * o.off
	if o.probe - dt < 0.0:
		# a look ahead
		var ahead := to + way * o.way * 0.8
		if _ahead(ahead, o.at.y) == Vector3.INF or not _on_pavement(o.link, clampf(s + o.way * 0.8, 0.0, _net.length(o.link)), o.off, o.edge, o.at.y):
			_turn_round(o)
			return Vector3.ZERO
		for b in all:
			if b != o and b.at.distance_to(ahead) < 0.9:
				_turn_round(o)
				return Vector3.ZERO
	o.s = s
	var d := Vector3(to.x - o.at.x, 0, to.z - o.at.z)
	var v := (d / maxf(dt, 0.001)).limit_length(o.pace * 1.5)
	o.at += v * dt
	return v.lerp(way * o.way * o.pace, 0.85)


func _turn_round(o: One) -> void:
	o.way = -o.way
	o.pause = randf_range(1.0, 5.0)
	o.home_yaw = o.person.rotation.y


func _draw(o: One, dt: float, near: bool) -> void:
	var p := o.person
	p.still = 1.0
	p.update(dt, near)
	if o.in_air or o.down >= 0.0:
		# it turns about its middle
		p.rotation.x = o.tilt
		var low := clampf(absf(sin(o.tilt)), 0.0, 1.0)
		var mid := o.at + Vector3(0, lerpf(0.92, 0.18 if o.down >= 0.0 else 0.6, low), 0)
		p.global_position = mid - p.global_basis.orthonormalized().y * 0.92 * p.tall
	else:
		p.rotation.x = 0.0
		p.global_position = o.at


# ---------------------------------------------------------------- what they say
## `o` says something of this kind, if it is its turn. `again`: not within so many seconds.
func _answer(o: One, when: String, rank: int, again: float) -> bool:
	if o.cool.get(when, -1e9) > _clock or o.person.fright > 0.9 and when != "near" and when != "hit":
		return false
	if speaking and (rank <= _rank or speaking == o and rank < HORN):
		return false
	var some: Array = _by[o.person.who].get(when, [])
	some = some.filter(func(l: Dictionary) -> bool: return not l.has("place") or _is_here(l.place))
	if some.is_empty():
		return false
	# all once before one comes again
	var left := some.filter(func(l: Dictionary) -> bool: return l.id not in o.said)
	if left.is_empty():
		for l: Dictionary in some:
			o.said.erase(l.id)
		left = some
	var l: Dictionary = left.pick_random()
	o.said.append(l.id)
	o.cool[when] = _clock + again
	_say(o, l, rank)
	o.person.mood = {"near": -1.0, "hit": -0.5, "horn": -0.6, "bump": -0.7, "greet": 0.8, "talk": 0.5, "stop": 0.3}.get(when, 0.0)
	o.person.gesture = {"near": ["fist", "cosa_due", "cosa"], "horn": ["cosa", "shrug", "cosa_due"], "bump": ["cosa", "shrug"], "stop": ["talk", "point"], "pass": [""],
			"greet": ["wave", "talk"], "hit": ["shrug", "hips"]}.get(when, ["talk", "talk", "cosa", "shrug", "point", "think"]).pick_random()
	return true


func _say(o: One, l: Dictionary, rank: int) -> void:
	_hush()
	speaking = o
	line = l
	_rank = rank
	_parts = Voices.in_pieces(l.text)
	_long = Voices.say_seconds(l.text) * 1.15
	_left = _long
	o.person.talking = true
	o.mind = maxf(o.mind, _long + 0.8) if rank != PASS and o.with_ == null else o.mind
	if Voices.has(l.id):
		Voices.fetch(l.id, func(s: AudioStream) -> void:
			if s and line.get("id", "") == l.id and speaking == o:
				_voice.stream = s
				_voice.play()
				_long = s.get_length() + 0.2
				_left = _long
				o.person.voice = _voice)


func _hush() -> void:
	if speaking and is_instance_valid(speaking.person):
		speaking.person.talking = false
		speaking.person.voice = null
	speaking = null
	line = {}
	_rank = -1
	_voice.stop()
	ui.say("", "")
	_duck(false)


func _duck(down: bool) -> void:
	if down != _ducked:
		_ducked = down
		Radio.duck(down)


func _speak(dt: float, me: Vector3) -> void:
	if speaking:
		_left -= dt
		_voice.global_position = speaking.at + Vector3(0, 1.6, 0)
		var far := speaking.at.distance_to(me)
		var near := far < EARSHOT
		_duck(near)
		if near:
			var all_ := 0
			for p in _parts:
				all_ += p.length()
			var at := (1.0 - _left / _long) * all_
			var text := _parts[-1]
			for p in _parts:
				if at < p.length():
					text = p
					break
				at -= p.length()
			ui.say(names[speaking.person.who], text)
		else:
			ui.say("", "")
		if _left <= 0.0 or far > EARSHOT * 1.6:
			_hush()
		return
	# the little scenes
	var speed := game.car.linear_velocity.length()
	for o in all:
		if o.scene.is_empty() or o.with_ == null or o.scene.who[0] != o.person.who or speed > 9.0 or o.at.distance_to(me) > 15.0 or o.angry > 0.0 or o.with_.angry > 0.0 \
				or o.in_air or o.with_.in_air or o.down >= 0.0 or o.with_.down >= 0.0:
			continue
		if o.scene_at >= o.scene.lines.size():
			if o.scene_in < -25.0:
				o.scene_at = 0                     # much later once more
			o.scene_in -= dt
			continue
		o.scene_in -= dt
		if o.scene_in < 0.0:
			var l: Dictionary = o.scene.lines[o.scene_at]
			var who := o if l.who == o.person.who else o.with_
			o.scene_at += 1
			o.scene_in = 0.35 if o.scene_at < o.scene.lines.size() else 0.0
			_say(who, l, TALK)
			who.person.gesture = ["talk", "talk", "cosa", "shrug", "point"].pick_random()
			who.person.mood = randf_range(-0.3, 0.6)
			return


## On foot: who is near greets, and the key gets a talk going.
func _hint(foot: bool, me: Vector3) -> void:
	if not foot:
		ui.hint("", "")
		return
	var o := nearest(me)
	if o and not o.greeted and o.with_ == null and o.at.distance_to(me) < 3.2 and speaking == null:
		o.greeted = true
		if randf() < 0.85:
			_answer(o, "greet", GREET, 120.0)
	var key := ""
	var what := ""
	if o:
		key = _key("foot_talk")
		what = "parla con %s" % names[o.person.who]
	elif game.nearest_to_enter():
		key = _key("enter")
		what = "sali"
	ui.hint(key, what)
	var figure: Person = game.ride.get("person")
	if figure:
		figure.look_at_point = o.at + Vector3(0, 1.55 * o.person.tall, 0) if o and (speaking == o or o.at.distance_to(me) < 2.5) else Vector3.INF


static func _key(action: String) -> String:
	var pad := not Input.get_connected_joypads().is_empty()
	for c: String in Controls.codes(action):
		if c.begins_with("k:") != pad:
			return Controls.label(c)
	return "Y" if pad else "?"


func nearest(me: Vector3, metres := 3.0) -> One:
	var best: One = null
	for o in all:
		var d := o.at.distance_to(me)
		if d < metres and not o.in_air and o.down < 0.0:
			metres = d
			best = o
	return best


## The key on foot. True if somebody was there.
func talk() -> bool:
	var o := nearest(game.car.global_position)
	if o == null:
		return false
	if speaking == o and _left > 0.6 and _rank == TALK and o.scene.is_empty():
		_left = 0.0                                # enough of this, the next
		_hush()
	o.mind = maxf(o.mind, 6.0)
	o.greeted = true
	_rank = mini(_rank, GREET)
	return _answer(o, "talk", TALK, 0.3)


func _unhandled_input(e: InputEvent) -> void:
	if on_foot() and not game.menu.visible and not game._moving and e.is_action_pressed("foot_talk"):
		if talk():
			get_viewport().set_input_as_handled()
