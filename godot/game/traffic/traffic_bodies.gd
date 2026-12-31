class_name TrafficBodies
extends Node3D
## The cars of the traffic that can be touched. The near ones have a body that goes along with them. Just before something would
## touch one, its body is let go: from then on the physics moves it, with its own mass and the speed it had, and it is no
## longer in the simulation; the others stop behind it. After a light push it drives on, else it stays there as a wreck.

const WRECKS := 24
const AWAY_M := 130.0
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
	if k.high < 2.0:
		_box(b, Vector3(k.wide - 0.06, tall * 0.62 - low, k.long - 0.05), Vector3(0, (tall * 0.62 + low) / 2.0, 0))
		_box(b, Vector3(k.wide - 0.4, tall * 0.38, k.long * 0.5), Vector3(0, tall * 0.81, k.long * 0.07))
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
	var movers := [[car.global_position, -car.global_basis.z, Car.LONG / 2.0, 0.84, car.linear_velocity]]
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
			if touch(o + rel * dt * 2.0, m[1], m[2] + 0.03, m[3] + 0.03, -at.basis.z, k.long / 2.0, k.wide / 2.0):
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
	traffic.stats.tick_ms = lerpf(traffic.stats.tick_ms, (Time.get_ticks_usec() - t0) / 1000.0, 0.02)


## Do two rectangles on the ground overlap? `o`: middle of the first from the middle of the second; directions, half lengths and widths.
static func touch(o: Vector3, da: Vector3, la: float, wa: float, db: Vector3, lb: float, wb: float) -> bool:
	var p := Vector2(o.x, o.z)
	var a := Vector2(da.x, da.z).normalized()
	var b := Vector2(db.x, db.z).normalized()
	var c := absf(a.dot(b))
	var s := absf(a.cross(b))
	return absf(p.dot(a)) < la + lb * c + wb * s and absf(p.cross(a)) < wa + lb * s + wb * c \
			and absf(p.dot(b)) < lb + la * c + wa * s and absf(p.cross(b)) < wb + la * s + wa * c


## From now on the physics moves it.
func _let_loose(q: Array, b: RigidBody3D, v: Vector3) -> void:
	var a: TrafficAgent = q[0]
	taken[a] = true
	b.freeze = false
	b.linear_velocity = v
	var w := Wreck.new()
	w.agent = a
	w.body = b
	w.now = b.global_transform
	w.before = w.now
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_colors = true
	m.use_custom_data = true
	m.mesh = TrafficModels.meshes[a.kind][0]
	m.instance_count = 1
	m.buffer = PackedFloat32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, a.paint, 7, a.roll, 0, 0, 0, 0, 0])
	w.skin = MultiMeshInstance3D.new()
	w.skin.multimesh = m
	add_child(w.skin)
	w.skin.global_transform = w.now
	wrecks.append(w)
	traffic.hide_one(q)
	if wrecks.size() > WRECKS:
		_scrap(wrecks[0])


func _process(_dt: float) -> void:
	var f := Engine.get_physics_interpolation_fraction()
	for w: Wreck in wrecks:
		w.skin.global_transform = w.before.interpolate_with(w.now, f)


func _age(w: Wreck, dt: float) -> void:
	w.age += dt
	w.still = w.still + dt if w.body.linear_velocity.length_squared() < 0.02 else 0.0
	if w.still > 2.5 and w.pushed < GENTLE and w.now.basis.y.y > 0.97 and not w in _back:
		_back.append(w)
	var cam := traffic.game.camera
	var d := w.now.origin - cam.global_position
	if d.length() > AWAY_M or w.age > 60.0 and d.length() > 35.0 and d.dot(-cam.global_basis.z) < 0.0:
		_scrap.call_deferred(w)


func _scrap(w: Wreck) -> void:
	if w in wrecks:
		wrecks.erase(w)
		_back.erase(w)
		w.body.queue_free()
		w.skin.queue_free()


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


func _bend(w: Wreck) -> void:
	if w.bending:
		return
	w.bending = true
	var d := w.dents.duplicate()
	WorkerThreadPool.add_task(func() -> void:
		var m := TrafficModels.dented(w.agent.kind, d)
		(func() -> void:
			w.bending = false
			if is_instance_valid(w.skin):
				w.skin.multimesh.mesh = m
				if w.dents.size() > d.size():
					_bend(w)).call_deferred())
