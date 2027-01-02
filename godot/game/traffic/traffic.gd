class_name Traffic
extends Node3D
## The traffic in the game: hundreds of cars, simulated in a thread of their own (traffic_sim.gd) ten times a second, drawn with one draw
## for each kind and level of detail, and smooth at any frame rate because the graphics card moves them between two steps
## (shaders/traffic.gdshader). The nearest ones have a body and can be hit: traffic_bodies.gd.
##
## The thread and the main thread take turns: while a step runs nobody else touches `sim`; when it is done (`_done`) the main thread
## takes over what it made, tells it what it needs to know, and lets the next one go.

const STEP := TrafficSim.DT
const FLOATS := 20                         ## of an instance: 12 place, 4 colour, 4 of its own
const NEAR_M := 60.0
const NEAR_CARS := 24
const UPTO: Array[float] = [36.0, 130.0, 950.0]        ## metres up to which each level of detail is drawn
const WARM_UP := 50                        ## steps under the loading screen: gaps close, queues form
const SIGNALS_M := 450.0                   ## metres up to which the traffic lights stand
const LIGHTS := 6                          ## cars whose headlights light the road
const SOUNDS := 5                          ## cars that are heard
const RUSH := 17.5
const TILE := 384.0

var _known: Array = []                  ## the list that _by_agent was made from
var _by_agent := {}
var game: Game
var sim: TrafficSim
var bodies: TrafficBodies
var on := true                             ## tests that want an empty road switch it off
var near: Array = []                       ## copies for this step: [agent, p0, d0, p1, d1, key of its draw, row]
var everyone := false                      ## somebody shoots: all that are drawn are wanted, not only the near ones
var all: Array = []                        ## then: the same copies of all of them
var base := Vector2i.ZERO                  ## tile the places of this step are measured from
var t := 0.0                               ## 0..1 between the last two steps
var stats := {"cars": 0, "step_ms": 0.0, "worst_ms": 0.0, "late": 0, "frame_ms": 0.0, "tick_ms": 0.0, "worst_frame_ms": 0.0}
var glow: TrafficGlow
var _thread := Thread.new()
var _go := Semaphore.new()
var _done := false
var _stop := false
var _running := false
var _from: Variant = null                  ## place where to begin, asked for while the thread was not ready
var _again := false                        ## start anew, round `sim.here`
var _made := {}                            ## what the thread made: key -> [buffer, how many]
var _nodes := {}                           ## key -> MultiMeshInstance3D
var _buffers := {}                         ## key -> buffer on the card
var _poles := [[], [], [], []]             ## for each kind of pole the places in TrafficNet.poles
var _next_near: Array = []
var _next_all: Array = []
var _next_honk: Array[Vector3] = []
var _next_base := Vector2i.ZERO
var _next_ms := 0.0
var _lamps := false
var _lights: Array[SpotLight3D] = []
var _voices: Array = []                    ## [player, agent or null]
var _horns: Array[AudioStreamPlayer3D] = []
var _horn_time: Array[float] = []


func _init(g: Game) -> void:
	game = g


func _ready() -> void:
	process_physics_priority = -4          # after the origin has moved, before the physics
	WorldOrigin.shifted.connect(_place.unbind(1))
	bodies = TrafficBodies.new(self)
	add_child(bodies)
	glow = TrafficGlow.new(self)
	add_child(glow)
	for i in LIGHTS:
		var l := SpotLight3D.new()
		l.spot_range = 32.0
		l.spot_angle = 32.0
		l.spot_angle_attenuation = 0.8
		l.spot_attenuation = 1.2
		l.light_energy = 7.0
		l.light_color = Color(1.0, 0.95, 0.86)
		l.visible = false
		add_child(l)
		_lights.append(l)
	for i in SOUNDS:
		var p := _player("roll_asphalt")
		_voices.append([p, null])
	for i in 3:
		_horns.append(_player("horn"))
		_horn_time.append(0.0)


func _player(file: String) -> AudioStreamPlayer3D:
	var p := AudioStreamPlayer3D.new()
	p.stream = Sound.stream(file, true)
	p.bus = "Strada"
	p.unit_size = 5.0
	p.max_distance = 220.0
	p.volume_db = -80.0
	add_child(p)
	return p


func _exit_tree() -> void:
	_stop = true
	_go.post()
	if _thread.is_started():
		_thread.wait_to_finish()


## How much traffic now; nobody else is on the road of a race.
func amount() -> int:
	return 0 if not on or game.trial.active() else Driving.get_option("traffic")


## The player is about to appear at `at` (scene). What drives there is made while the map loads; a place near by keeps its cars, only
## those too close go.
func restart(at: Vector3, anew: bool) -> void:
	if not _thread.is_started():
		if amount() == 0:
			return
		TrafficModels.load_all()
		add_child(DrawAhead.new(DrawAhead.traffic))
		_thread.start(_run)
	bodies.clear(at, INF if anew else 14.0)
	if anew:
		_hide_all()
		_from = to_map(at)


func _hide_all() -> void:
	near = []
	all = []
	for k: Variant in _nodes:
		_nodes[k].multimesh.visible_instance_count = 0


func _kick() -> void:
	_done = false
	_running = true
	_go.post()


# ---------------------------------------------------------------- the thread
func _run() -> void:
	var n := TrafficNet.new()
	if not n.load_file():
		push_error("traffic: no road network")
		return
	for i in range(0, n.poles.size(), TrafficNet.POLE):
		_poles[int(n.poles[i + 6])].append(i)
	sim = TrafficSim.new(n)
	while true:
		_go.wait()
		if _stop:
			return
		var t0 := Time.get_ticks_usec()
		if _again:
			_again = false
			sim.clear()
			for i in WARM_UP:
				sim.step()
				if _stop:
					return
		else:
			sim.step()
		_draw_lists()
		_next_ms = (Time.get_ticks_usec() - t0) / 1000.0
		_done = true


## Thread: the buffers of all draws, and copies of the near cars.
func _draw_lists() -> void:
	var rows := {}
	var close := []
	var seen := []
	for c in sim.cars:
		var kind: Dictionary = TrafficKinds.ALL[c.kind]
		c.roll = fposmod(c.roll + c.v * STEP / kind.hub, TAU)
		var far := sqrt(c.far2)
		var level := 0 if far < UPTO[0] else (1 if far < UPTO[1] else 2)
		if far > UPTO[2]:
			continue
		var key := c.kind * 4 + level
		if not rows.has(key):
			rows[key] = []
		rows[key].append(c)
		if everyone:
			seen.append([c, c.p0, c.d0, c.p1, c.d1, key, rows[key].size() - 1])
		if far < NEAR_M:
			close.append([far, c, key, rows[key].size() - 1])
		if _lamps and far < UPTO[2]:
			if not rows.has(-1):
				rows[-1] = []
			rows[-1].append(c)
	var made := {}
	for key: int in rows:
		made[key] = [_buffer(rows[key], key < 0), rows[key].size()]
	for kind in _poles.size():
		made[-2 - kind] = _signals(kind)
	close.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	_next_all = seen
	_next_near = []
	for q: Array in close.slice(0, NEAR_CARS):
		var c: TrafficAgent = q[1]
		_next_near.append([c, c.p0, c.d0, c.p1, c.d1, q[2], q[3]])
	_next_honk = []
	for c in sim.honk:
		_next_honk.append(c.p1)
	_next_base = sim.base
	_made = made


static func _room(n: int) -> int:
	return maxi(16, nearest_po2(n))


func _buffer(cars: Array, halo: bool) -> PackedFloat32Array:
	var b := PackedFloat32Array()
	b.resize(_room(cars.size()) * FLOATS)
	var i := 0
	for c: TrafficAgent in cars:
		var d := c.d1
		var x := d.cross(Vector3.UP).normalized()
		var y := x.cross(d)
		var p := c.p1
		b[i] = x.x
		b[i + 1] = y.x
		b[i + 2] = -d.x
		b[i + 3] = p.x
		b[i + 4] = x.y
		b[i + 5] = y.y
		b[i + 6] = -d.y
		b[i + 7] = p.y
		b[i + 8] = x.z
		b[i + 9] = y.z
		b[i + 10] = -d.z
		b[i + 11] = p.z
		var kind: Dictionary = TrafficKinds.ALL[c.kind]
		if halo:
			b[i + 12] = kind.wide * 0.35
			b[i + 13] = kind.head
			b[i + 14] = kind.long * 0.5 - 0.15            # the corners are round
			b[i + 15] = kind.tail
		else:
			b[i + 12] = c.paint
			b[i + 13] = c.signs((1 if c.lamp > 0.5 else 0) + (2 if c.turn < 0 else 0) + (4 if c.turn > 0 else 0))
			b[i + 14] = c.roll
			b[i + 15] = c.v * STEP / kind.hub
		b[i + 16] = p.x - c.p0.x
		b[i + 17] = p.y - c.p0.y
		b[i + 18] = p.z - c.p0.z
		b[i + 19] = atan2(c.d0.z * d.x - c.d0.x * d.z, c.d0.x * d.x + c.d0.z * d.z)
		i += FLOATS
	return b


## Thread: the traffic lights near by, for the map's own ones are not in the packs.
func _signals(kind: int) -> Array:
	var at := sim.net.poles
	var all := []
	for i: int in _poles[kind]:
		if Vector2(at[i + 1] - sim.here.x, at[i + 3] - sim.here.z).length_squared() < SIGNALS_M * SIGNALS_M:
			all.append(i)
	var b := PackedFloat32Array()
	b.resize(_room(all.size()) * FLOATS)
	var corner := Vector3(sim.base.x * TILE, 0, -sim.base.y * TILE)
	var i := 0
	for g: int in all:
		var p := Vector3(at[g + 1], at[g + 2], at[g + 3]) - corner
		var d := Vector3(at[g + 4], 0.0, at[g + 5]).normalized()
		var x := d.cross(Vector3.UP)
		b[i] = x.x
		b[i + 2] = -d.x
		b[i + 3] = p.x
		b[i + 5] = 1.0
		b[i + 7] = p.y
		b[i + 8] = x.z
		b[i + 10] = -d.z
		b[i + 11] = p.z
		b[i + 13] = sim.net.lamp(int(at[g]), sim.time)
		b[i + 14] = at[g + 7]
		i += FLOATS
	return [b, all.size()]


# ---------------------------------------------------------------- the main thread
func _process(dt: float) -> void:
	if not _thread.is_started():
		if on and amount() > 0 and not game.is_moving():
			restart(game.car.global_position, true)
		return
	if sim == null:
		return
	if _from != null:
		if _running and not _done:
			return
		var at: Vector3 = _from - to_map(Vector3.ZERO)
		_from = null
		_again = true
		_tell(at, Vector3.ZERO, Vector3.FORWARD)
		_kick()
		return
	var t0 := Time.get_ticks_usec()
	var halt := game.is_moving() or game.menu.visible and not game.menu.at_start or game.free.still
	if not halt:
		t += dt / STEP
	RenderingServer.global_shader_parameter_set("traffic_t", clampf(t, 0.0, 1.0))
	if _running and _done and (t >= 1.0 or game.is_moving()):
		_take_over()
	elif not _running and not halt:
		_next()
	elif t > 1.0 and not halt:
		stats.late += 1
	_show_near(dt, halt)
	var ms := (Time.get_ticks_usec() - t0) / 1000.0
	stats.frame_ms = lerpf(stats.frame_ms, ms, 0.02)
	stats.worst_frame_ms = maxf(stats.worst_frame_ms, ms)


## What the thread made is shown from now on, and it goes on with the next step.
func _take_over() -> void:
	_running = false
	_done = false
	t = clampf(t - 1.0, 0.0, 0.9)
	base = _next_base
	near = _next_near
	all = _next_all
	stats.cars = sim.cars.size()
	stats.step_ms = lerpf(stats.step_ms, _next_ms, 0.05) if stats.step_ms > 0.0 else _next_ms
	stats.worst_ms = maxf(stats.worst_ms, _next_ms) if _next_ms < 200.0 else stats.worst_ms
	_place()
	for q: Array in (all if all else near):
		if bodies.taken.has(q[0]):
			_blank(_made[q[5]][0], q[6])
	near = near.filter(func(q: Array) -> bool: return not bodies.taken.has(q[0]))
	all = all.filter(func(q: Array) -> bool: return not bodies.taken.has(q[0]))
	for key: int in _made:
		_show(key, _made[key][0], _made[key][1])
	for key: int in _nodes:
		if not _made.has(key):
			_nodes[key].multimesh.visible_instance_count = 0
	RenderingServer.global_shader_parameter_set("traffic_t", t)
	for p in _next_honk if not game.menu.visible else []:
		_honk(p + WorldOrigin.to_scene(base))
	bodies.between_steps(sim)
	_heights()
	if not game.is_moving():
		_next()


func _next() -> void:
	var a := amount()
	if a != sim.amount:
		_again = true
		bodies.clear(Vector3.ZERO, INF)
	_tell(game.around(), game.pace(), -game.camera.global_basis.z)
	_kick()


func _tell(at: Vector3, velocity: Vector3, look: Vector3) -> void:
	sim.amount = amount()
	sim.hour = RUSH if sim.amount == 4 else game.daylight.hour
	_lamps = game.daylight.lamps_on
	sim.rebase(WorldOrigin.tile)
	sim.here = to_map(at)
	sim.heading = Vector3(look.x, 0, look.z).normalized()
	sim.body_places = [[to_map(game.car.global_position), Vector3.ZERO if game.free.on else velocity, game.car.half.z * 2.0]]
	for p: Node3D in get_tree().get_nodes_in_group("enterable"):
		if p is Parked and p.global_position.distance_squared_to(at) < 90000.0:
			sim.body_places.append([to_map(p.global_position), Vector3.ZERO, p.spec.hull[0].z])
	bodies.tell(sim.body_places)


## From the scene to metres from the corner of tile 0_0.
func to_map(p: Vector3) -> Vector3:
	return p + Vector3(WorldOrigin.tile.x * TILE, 0, -WorldOrigin.tile.y * TILE)


func _show(key: int, b: PackedFloat32Array, count: int) -> void:
	var n: MultiMeshInstance3D = _nodes.get(key)
	if n == null:
		n = MultiMeshInstance3D.new()
		var m := MultiMesh.new()
		m.transform_format = MultiMesh.TRANSFORM_3D
		m.use_colors = true
		m.use_custom_data = true
		m.mesh = TrafficModels.halo if key == -1 else (TrafficModels.signals[-2 - key] if key < 0 else TrafficModels.meshes[key / 4][key % 4])
		m.custom_aabb = AABB(Vector3(-2500, -2000, -2500), Vector3(5000, 6000, 5000))
		n.multimesh = m
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if key < -1 or key >= 0 and key % 4 < 2 else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(n)
		n.position = WorldOrigin.to_scene(base)
		_nodes[key] = n
	if n.multimesh.instance_count != b.size() / FLOATS:
		n.multimesh.instance_count = b.size() / FLOATS
	n.multimesh.buffer = b
	n.multimesh.visible_instance_count = count
	_buffers[key] = b


## A car is not drawn any more, for it is a body of its own now.
func hide_one(q: Array) -> void:
	_blank(_buffers[q[5]], q[6])
	_nodes[q[5]].multimesh.buffer = _buffers[q[5]]


static func _blank(b: PackedFloat32Array, row: int) -> void:
	for i in 12:
		if i % 4 != 3:
			b[row * FLOATS + i] = 0.0


func _place() -> void:
	for k: Variant in _nodes:
		_nodes[k].position = WorldOrigin.to_scene(base)


## The cars that something flying from `a` to `b` in `seconds` may meet: [m along the way, agent], the nearest first.
func along(a: Vector3, b: Vector3, seconds: float) -> Array:
	var out := []
	var o := WorldOrigin.to_scene(base)
	var slack := reach(seconds)
	var way := b - a
	var long2 := maxf(way.length_squared(), 1.0)
	var long := sqrt(long2)
	for q: Array in all:
		var p: Vector3 = q[3] + o - a
		var part := clampf(p.dot(way) / long2, 0.0, 1.0)
		if (p - way * part).length_squared() < slack * slack:
			out.append([part * long, q[0]])
	out.sort_custom(func(x: Array, y: Array) -> bool: return x[0] < y[0])
	return out


## m: so far a car gets in that time, and its own length.
static func reach(seconds: float) -> float:
	return 6.0 + 30.0 * seconds


## The copy of a car in this step, [] when it is no longer drawn.
func copy_of(a: TrafficAgent) -> Array:
	# every round of the jet's cannon asks for every car along its way in every step
	if not is_same(_known, all):
		_known = all
		_by_agent.clear()
		for q: Array in all:
			_by_agent[q[0]] = q
	return _by_agent.get(a, [])


## Where a near car is now, in the scene.
func pose(q: Array) -> Transform3D:
	var u := clampf(t, 0.0, 1.0)
	var d: Vector3 = (q[2] as Vector3).lerp(q[4], u).normalized()
	var x := d.cross(Vector3.UP).normalized()
	return Transform3D(Basis(x, x.cross(d), -d), (q[1] as Vector3).lerp(q[3], u) + WorldOrigin.to_scene(base))


## The near cars stand on the ground that is really there; the file knows the road's height to a hand.
func _heights() -> void:
	var space := get_world_3d().direct_space_state
	var o := WorldOrigin.to_scene(base)
	for q: Array in near:
		var c: TrafficAgent = q[0]
		var p: Vector3 = q[3] + o
		var r := PhysicsRayQueryParameters3D.create(p + Vector3(0, 1.6, 0), p - Vector3(0, 2.5, 0), Car.GROUND)
		var h := space.intersect_ray(r)
		if h and h.normal.y > 0.8:
			c.lift = lerpf(c.lift, clampf(h.position.y - p.y + c.lift, -1.5, 1.5), 0.45)


# ---------------------------------------------------------------- lights and sounds of the near ones
func _show_near(dt: float, halt: bool) -> void:
	for i in LIGHTS:
		var l := _lights[i]
		l.visible = _lamps and i < near.size()
		if l.visible:
			var x := pose(near[i])
			var kind: Dictionary = TrafficKinds.ALL[near[i][0].kind]
			l.global_transform = x * Transform3D(Basis(Vector3.RIGHT, -0.09), Vector3(0, kind.head, -kind.long * 0.5 - 0.1))
	for v: Array in _voices:
		var q: Array = []
		for n: Array in near.slice(0, SOUNDS):
			if n[0] == v[1]:
				q = n
		if q.is_empty():
			v[1] = null
			for n: Array in near.slice(0, SOUNDS):
				if not _voices.any(func(o: Array) -> bool: return o[1] == n[0]):
					v[1] = n[0]
					q = n
					break
			v[0].volume_db = -80.0
		var p: AudioStreamPlayer3D = v[0]
		var loud := 0.0
		if q and not halt:
			p.global_position = pose(q).origin + Vector3(0, 0.4, 0)
			var fast: float = (q[3] - q[1]).length() / STEP
			loud = clampf(fast / 22.0, 0.0, 1.2) * (1.5 if q[0].long > 6.0 else 1.0)
			p.pitch_scale = clampf(0.6 + fast / 40.0, 0.6, 1.5)
		Sound.loud(p, move_toward(p.volume_db, linear_to_db(maxf(loud, 0.0001)), maxf(dt * 160.0, 0.2)))
		if loud > 0.01 and not p.playing:
			p.play(randf() * 2.0)
		elif loud <= 0.01 and p.playing and p.volume_db < -50.0:
			p.stop()
	for i in _horns.size():
		_horn_time[i] -= dt
		if _horn_time[i] <= 0.0 and _horns[i].playing:
			_horns[i].stop()


func _honk(p: Vector3) -> void:
	for i in _horns.size():
		if _horn_time[i] <= 0.0:
			_horns[i].global_position = p + Vector3.UP
			_horns[i].volume_db = -4.0
			_horns[i].pitch_scale = randf_range(0.82, 1.18)
			_horns[i].play()
			_horn_time[i] = randf_range(0.25, 0.9)
			return
