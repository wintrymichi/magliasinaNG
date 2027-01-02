class_name TrafficBodies
extends Node3D
## The cars of the traffic that can be touched. The near ones have a body that goes along with them. Just before something would
## touch one, its body is let go: from then on the physics moves it, with its own mass and the speed it had, and it is no
## longer in the simulation; the others stop behind it. After a light push it drives on, else it stays there as a wreck.

const WRECKS := 24
const AWAY_M := 130.0
const WRECKS_FLYING := 44
const AWAY_FLYING_M := 1500.0
const UP_MOST := 9.0                       ## m/s: no explosion throws a car higher than some 4 m
const SETTLED_S := 1.0                     ## s without moving after which a wreck is put to sleep
const GENTLE := 1.6                        ## m/s of push after which a car just drives on

var traffic: Traffic
var taken := {}                            ## agents that are still in the simulation but must not be: agent -> true
var wrecks: Array = []                     ## of Wreck
var _near := {}                            ## agent -> body that goes along
var _back: Array = []                      ## wrecks that drive on


class Wreck:
	var agent: TrafficAgent
	var body: RigidBody3D
	var skin: MultiMeshInstance3D
	var pushed := 0.0                      ## m/s, all pushes together
	var still := 0.0                       ## s it has been standing
	var age := 0.0
	var before := Transform3D.IDENTITY     ## one physics step ago, to draw it between two
	var now := Transform3D.IDENTITY
	var dents: Array = []                  ## [place, direction x depth]
	var bending := false
	var hurt := 0.0                        ## by explosions; over tough() it goes up
	var fuse := -1.0                       ## s until then
	var burnt := false
	var crushed := false                   ## a tank is or was on it (TankCrush): it lies fixed
	var flat := Vector2(INF, -INF)         ## from and to, along the car (m): what is flat
	var hangs: Array = []                  ## its speeds, while the ground under it is not loaded


func _init(t: Traffic) -> void:
	traffic = t


func _ready() -> void:
	process_physics_priority = -4
	WorldOrigin.shifted.connect(_on_shifted)
	traffic.game.car.struck.connect(_on_struck)


## Everything within `m` of `at` goes.
func clear(at: Vector3, m: float) -> void:
	for w: Wreck in wrecks.duplicate():
		if w.body.global_position.distance_to(at) < m:
			_scrap(w)
	for a: TrafficAgent in _near.keys():
		if _near[a].global_position.distance_to(at) < m:
			_near[a].queue_free()
			_near.erase(a)
			if m != INF:
				taken[a] = true
				for q: Array in traffic.near:
					if q[0] == a:
						traffic.hide_one(q)
	if m == INF:
		taken.clear()
		_back.clear()
	traffic.near = traffic.near.filter(func(q: Array) -> bool: return not taken.has(q[0]))


func _on_shifted(delta: Vector3) -> void:
	for w: Wreck in wrecks:
		var t := w.body.global_transform
		t.origin += delta
		w.body.global_transform = t
		PhysicsServer3D.body_set_state(w.body.get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM, t)
		w.before.origin += delta
		w.now.origin += delta


## The simulation stands still: what was taken out of it is told, and who drives on comes back.
func between_steps(sim: TrafficSim) -> void:
	for a: TrafficAgent in taken:
		if not a.gone:
			sim.take_out(a)
	taken.clear()
	for w: Wreck in _back:
		if sim.put_back(w.agent, traffic.to_map(w.now.origin)):
			_scrap(w)
		else:
			w.still = 0.0
	_back.clear()


## Places of the wrecks, so that the others see them.
func tell(to: Array) -> void:
	for w: Wreck in wrecks:
		to.append([traffic.to_map(w.body.global_position), w.body.linear_velocity, w.agent.long])


func _make(a: TrafficAgent) -> RigidBody3D:
	var k: Dictionary = TrafficKinds.ALL[a.kind]
	var b := RigidBody3D.new()
	b.freeze_mode = RigidBody3D.FREEZE_MODE_KINEMATIC
	b.freeze = true
	b.mass = k.kg
	b.collision_layer = Car.LOOSE
	b.collision_mask = Car.GROUND | Car.LOOSE | Car.FIXED | Car.RAILS
	b.center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	b.center_of_mass = Vector3(0, k.high * 0.36, 0)
	b.continuous_cd = true
	var m := PhysicsMaterial.new()
	m.friction = 0.7
	b.physics_material_override = m
	b.set_meta("stuff", "metal")
	b.set_meta("traffic", a)
	var low := 0.28
	var tall: float = k.high
	if k.has("cabin"):
		var belt := tall * (0.62 if tall < 2.0 else 0.5)
		_box(b, Vector3(k.wide - 0.06, belt - low, k.long - 0.05), Vector3(0, (belt + low) / 2.0, 0))
		_box(b, Vector3(k.wide - (0.4 if tall < 2.0 else 0.2), tall - belt, k.cabin[1] - k.cabin[0]), Vector3(0, (tall + belt) / 2.0, (k.cabin[0] + k.cabin[1]) / 2.0))
	else:
		_box(b, Vector3(k.wide - 0.06, tall - low, k.long - 0.05), Vector3(0, (tall + low) / 2.0, 0))
	for x in [-1, 1]:
		for z in [-1, 1]:
			var c := CollisionShape3D.new()
			var s := SphereShape3D.new()
			s.radius = k.hub
			c.shape = s
			c.position = Vector3(x * (k.wide / 2.0 - k.hub), k.hub, z * k.long * 0.31)
			b.add_child(c)
	add_child(b)
	return b


func _box(b: RigidBody3D, size: Vector3, at: Vector3) -> void:
	var c := CollisionShape3D.new()
	var s := BoxShape3D.new()
	s.size = size
	c.shape = s
	c.position = at
	b.add_child(c)


func _physics_process(dt: float) -> void:
	var t0 := Time.get_ticks_usec()
	var seen := {}
	var car := traffic.game.car
	# what moves: [place, direction, half length, half width, velocity, height]
	var movers := [[car.global_position, -car.global_basis.z, car.half.z, car.half.x, car.linear_velocity]]
	for w: Wreck in wrecks:
		w.before = w.now
		w.now = w.body.global_transform
		_age(w, dt)
		if w.body.linear_velocity.length_squared() > 0.5:
			var k: Dictionary = TrafficKinds.ALL[w.agent.kind]
			movers.append([w.now.origin, -w.now.basis.z, k.long / 2.0, k.wide / 2.0, w.body.linear_velocity])
	for q: Array in traffic.near:
		var a: TrafficAgent = q[0]
		seen[a] = true
		var at := traffic.pose(q)
		if not _near.has(a):
			var n := _make(a)
			n.global_transform = at
			_near[a] = n
		var b: RigidBody3D = _near[a]
		b.global_transform = at
		var k: Dictionary = TrafficKinds.ALL[a.kind]
		var v: Vector3 = (q[3] - q[1]) / Traffic.STEP if traffic.t < 1.0 else Vector3.ZERO
		for m: Array in movers:
			var rel: Vector3 = m[4] - v
			var o: Vector3 = m[0] - at.origin
			var reach: float = m[2] + k.long / 2.0 + 2.5
			if absf(o.y) > 2.0 or o.x * o.x + o.z * o.z > reach * reach:
				continue
			if TrafficSim.touch(o + rel * dt * 2.0, m[1], m[2] + 0.03, m[3] + 0.03, -at.basis.z, k.long / 2.0, k.wide / 2.0):
				_let_loose(q, b, v)
				break
	for a: TrafficAgent in _near.keys():
		if not seen.has(a) and not taken.has(a):
			_near[a].queue_free()
			_near.erase(a)
		elif taken.has(a):
			_near.erase(a)
	if taken:
		traffic.near = traffic.near.filter(func(q: Array) -> bool: return not taken.has(q[0]))
		traffic.all = traffic.all.filter(func(q: Array) -> bool: return not taken.has(q[0]))
	traffic.stats.tick_ms = lerpf(traffic.stats.tick_ms, (Time.get_ticks_usec() - t0) / 1000.0, 0.02)


## One car drawn by itself, with the shader of all.
static func one_of(mesh: Mesh, paint: float, signs: float, roll: float) -> MultiMesh:
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_colors = true
	m.use_custom_data = true
	m.mesh = mesh
	m.instance_count = 1
	m.buffer = PackedFloat32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, paint, signs, roll, 0, 0, 0, 0, 0])
	return m


## From now on the physics moves it.
func _let_loose(q: Array, b: RigidBody3D, v: Vector3) -> Wreck:
	var a: TrafficAgent = q[0]
	taken[a] = true
	b.freeze = false
	b.linear_velocity = v
	var w := Wreck.new()
	w.agent = a
	w.body = b
	w.now = b.global_transform
	w.before = w.now
	w.skin = MultiMeshInstance3D.new()
	w.skin.multimesh = one_of(TrafficModels.meshes[a.kind][0], a.paint, a.signs(7), a.roll)
	add_child(w.skin)
	w.skin.global_transform = w.now
	wrecks.append(w)
	traffic.hide_one(q)
	if wrecks.size() > (WRECKS_FLYING if traffic.everyone else WRECKS):
		_scrap(wrecks[0])
	return w


func _process(_dt: float) -> void:
	var f := Engine.get_physics_interpolation_fraction()
	for w: Wreck in wrecks:
		w.skin.global_transform = w.before.interpolate_with(w.now, f)


func _age(w: Wreck, dt: float) -> void:
	w.age += dt
	_ground_under(w)
	if w.fuse >= 0.0:
		w.fuse -= dt
		if w.fuse < 0.0:
			_go_up(w)
	w.still = w.still + dt if w.body.linear_velocity.length_squared() < 0.02 else 0.0
	if w.still > SETTLED_S and not w.body.sleeping and not w.body.freeze:
		w.body.sleeping = true                 # leaning on each other they tremble a little and would never sleep
	if w.still > 2.5 and w.pushed < GENTLE and not w.burnt and w.now.basis.y.y > 0.97 and not w in _back:
		_back.append(w)
	var cam := traffic.game.camera
	var d := w.now.origin - cam.global_position
	if d.length() > (AWAY_FLYING_M if traffic.everyone else AWAY_M) or w.age > 60.0 and d.length() > 35.0 and d.dot(-cam.global_basis.z) < 0.0:
		_scrap.call_deferred(w)


func _scrap(w: Wreck) -> void:
	if w in wrecks:
		wrecks.erase(w)
		_back.erase(w)
		w.body.queue_free()
		w.skin.queue_free()


# ---------------------------------------------------------------- explosions
## An explosion at `at`: it throws what is within `radius`, and what gets enough of it goes up itself, a moment later.
func blow(at: Vector3, radius: float, force: float, from: Wreck = null) -> void:
	for q: Array in (traffic.all if traffic.all else traffic.near).duplicate():
		var a: TrafficAgent = q[0]
		if taken.has(a):
			continue
		var x := traffic.pose(q)
		var k: Dictionary = TrafficKinds.ALL[a.kind]
		if x.origin.distance_squared_to(at) > pow(radius + k.long, 2.0) or _from_it(x, k, at) > radius:
			continue
		var b: RigidBody3D = _near.get(a)
		if b == null:
			b = _make(a)
			x.origin.y += 0.15                       # far off the road's height is known to a hand only
			b.global_transform = x
		_near.erase(a)
		var v: Vector3 = (q[3] - q[1]) / Traffic.STEP if traffic.t < 1.0 else Vector3.ZERO
		_ground_under(_let_loose(q, b, v))
	for w: Wreck in wrecks:
		if w == from:
			continue
		var k: Dictionary = TrafficKinds.ALL[w.agent.kind]
		var x := w.body.global_transform
		var d := _from_it(x, k, at)
		if d > radius:
			continue
		var f := force * (1.0 - 0.75 * d / radius)
		var mid := x * Vector3(0, k.high * 0.5, 0)
		var out := (mid - at)
		out = (out / maxf(out.length(), 0.5) + Vector3(0, 0.6, 0)).normalized()
		_throw(w, out * f * 5.5 * clampf(1400.0 / k.kg, 0.1, 1.2), f * 2.2)
		w.hurt += f
		if not w.burnt:
			if d < 1.5:
				var to := x.affine_inverse()
				w.dents.append([to * at, (to.basis * out).normalized() * clampf(0.3 * f, 0.1, 0.5)])
				_bend(w)
			if w.fuse < 0.0 and w.hurt >= clampf(k.kg / 2600.0, 0.35, 3.0):
				w.fuse = randf_range(0.02, 0.35)


## Metres from a place to the box of a car.
func _from_it(x: Transform3D, k: Dictionary, at: Vector3) -> float:
	var p := x.affine_inverse() * at
	var half := Vector3(k.wide, k.high, k.long) / 2.0
	return ((p - Vector3(0, half.y, 0)).abs() - half).max(Vector3.ZERO).length()


func _throw(w: Wreck, v: Vector3, spin: float) -> void:
	w.pushed += v.length()
	var turn := Vector3(randfn(0, 1), randfn(0, 0.5), randfn(0, 1)) * spin * clampf(1400.0 / w.body.mass, 0.1, 1.2)
	if w.hangs:
		w.hangs[0] += v
		w.hangs[1] += turn
		return
	w.body.sleeping = false
	var now := (w.body.linear_velocity + v).limit_length(38.0)
	now.y = minf(now.y, maxf(w.body.linear_velocity.y, UP_MOST))
	w.body.linear_velocity = now
	w.body.angular_velocity = (w.body.angular_velocity + turn).limit_length(9.0)


## The tank: it goes up, burns out, and takes those beside it along.
func _go_up(w: Wreck) -> void:
	if w.burnt:
		return
	w.burnt = true
	var k: Dictionary = TrafficKinds.ALL[w.agent.kind]
	_back.erase(w)
	w.dents.clear()
	for i in 7:
		var p := Vector3(randf_range(-0.5, 0.5) * k.wide, randf_range(0.35, 1.0) * k.high, randf_range(-0.5, 0.5) * k.long)
		var out := (p - Vector3(0, k.high * 0.45, 0)).normalized()
		w.dents.append([p, out * randf_range(0.10, 0.28) if i % 3 == 0 else -out * randf_range(0.12, 0.34)])
	_bend(w)
	w.body.linear_velocity *= Vector3(0.45, 1.0, 0.45)           # wheels and axles are gone
	_throw(w, Vector3(randfn(0, 1.2), randf_range(5.0, 8.0) * clampf(1500.0 / k.kg, 0.15, 1.1), randfn(0, 1.2)), 2.2)
	var all: Explosions = traffic.game.explosions
	all.stats.cars += 1
	all.burn(w.skin, k.high * 0.55)
	all.blow(w.body.global_position + Vector3(0, k.high * 0.5, 0), 6.5 + k.long * 0.15, 0.8, Vector3.ZERO, true, w)


## Far from the player a car may be thrown where no ground is loaded: it waits there instead of falling through the map.
func _ground_under(w: Wreck) -> void:
	if w.crushed:
		return
	var there := traffic.game.world.ready_at(w.body.global_position)
	if not there and w.hangs.is_empty():
		w.hangs = [w.body.linear_velocity, w.body.angular_velocity]
		w.body.freeze = true
	elif there and w.hangs:
		w.body.freeze = false
		w.body.linear_velocity = w.hangs[0]
		w.body.angular_velocity = w.hangs[1]
		w.hangs = []


# ---------------------------------------------------------------- dents
func _on_struck(what: Object, impulse: Vector3, at: Vector3) -> void:
	if not what.has_meta("traffic"):
		return
	for w: Wreck in wrecks:
		if w.body == what:
			var dv := impulse.length() / w.body.mass
			w.pushed += dv
			var hard := impulse.length() / minf(w.body.mass, traffic.game.car.mass)
			if hard > 1.5:
				var to := w.body.global_transform.affine_inverse()
				w.dents.append([to * at, (to.basis * -impulse).normalized() * clampf(hard * 0.035, 0.05, 0.42)])
				_bend(w)


## Draws its dents, and what is flat of it, anew.
func bend(w: Wreck) -> void:
	_bend(w)


func _bend(w: Wreck) -> void:
	if w.bending:
		return
	w.bending = true
	var d := w.dents.duplicate()
	var flat := w.flat
	WorkerThreadPool.add_task(func() -> void:
		var m := TrafficModels.wrecked(w.agent.kind, d, flat) if w.burnt else TrafficModels.dented(w.agent.kind, d, flat)
		(func() -> void:
			w.bending = false
			if is_instance_valid(w.skin):
				w.skin.multimesh.mesh = m
				if w.dents.size() != d.size() or w.flat != flat:
					_bend(w)).call_deferred())
