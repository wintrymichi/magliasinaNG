class_name Car
extends RigidBody3D
## A car with the numbers of a CarSpec: ray suspension, brush tyres (tyre.gd), engine and gearbox (engine.gd).
## The car looks along -Z. Inputs come from the game through the variables below.

## What the car touched in the last physics step, once for each body: `impulse` in Ns on the car, `at` in the scene.
## A handler may call give_back(), when the thing breaks and does not hold the car.
signal struck(on: Object, impulse: Vector3, at: Vector3)
## After that, all together: the ends of what touched and the change of speed there (m/s), in the car's axes.
signal struck_all(a: Vector3, b: Vector3, change: Vector3)
## The car was put down somewhere.
signal placed

const SUBSTEPS := 4
## Collision layers: wheels and camera see only the ground (the map's cells and terrain).
const GROUND := 1
const LOOSE := 2               ## things the car can throw about (world/near_solids.gd)
const FIXED := 4               ## trees, lamps
const RAILS := 8               ## guard rails: the car does not see them, world/rails.gd pushes it back
const LONG := 3.95             ## of what collides; these are the compact car's, the one in use has its own in `spec`
const WHEELBASE := 2.60
## Where the rays of a wheel stand, along its rolling direction: the wheel rests on the highest ground under its
## round shape, so it climbs a kerb over several steps and does not see a crack narrower than itself.
const FAN: Array[float] = [0.0, 0.11, -0.11, 0.21, -0.21, 0.28]
const MAX_STEER := 0.61
const DRIFT_STEER := 0.87       ## with the drift mode

var gas := 0.0
var brake := 0.0
var steer := 0.0               ## -1 left ... 1 right
var handbrake := 0.0
var clutch := 0.0
## The aids, each on its own; the drift mode does without traction and stability control.
var abs_aid := true
var traction_aid := true
var stability_aid := true
var steer_aid := true          ## the front wheels help with the counter-steering
var assists: bool:             ## all of them together
	get: return abs_aid and traction_aid and stability_aid and steer_aid
	set(on):
		abs_aid = on
		traction_aid = on
		stability_aid = on
		steer_aid = on
var drift := false:            ## more lock, stronger handbrake, a looser tail
	set(on):
		drift = on
		_tune()
var ground_of := Callable()    ## (body, point) -> ground type

var wings: Mover = null        ## what moves it in place of wheels and engine: the jet's wings, a boat's hull (Ride)
var half := Vector3(0.84, 0.25, 1.975)         ## of what collides: width, height, length
var spec := CarSpec.compact()
var engine := CarEngine.new(spec)
var wheels: Array[Tyre] = []   ## front left, front right, rear left, rear right
var speed := 0.0               ## m/s, forwards positive
var abs_on := false            ## the brakes are let go now, so that the wheels keep turning
var tc_on := false             ## the gas is taken back now
var esc := 0.0                 ## torque (Nm) with which the stability control brakes one wheel, + the right one
var acc := Vector3.ZERO        ## m/s2 in the car's axes, smooth: for the camera
## What the body touched in the last step, for sounds and vibration.
var hit := 0.0                 ## change of speed that the contacts gave the car (m/s)
var hit_on: Object = null
var hit_at := Vector3.ZERO     ## relative to the car's origin
var scrape := 0.0              ## m/s along what it touches
var angle := 0.0                ## between where the car points and where the rear axle goes (rad), + to the right
var _angle_rate := 0.0
var _shaft_give := 0.0
var _front_drive := 1.0        ## what the drift mode changes of the spec
var _lock_rear := 0.0
var _lock_max := 0.0
var _handbrake_nm := 0.0
var shove := 0.0                        ## -1..1: how hard tracks push, forwards +. Destruction lets walls give way to it at rest too
var _last_v := Vector3.ZERO
var _last_w := Vector3.ZERO
var _touch := {}               ## body -> [sum of the impulses, points relative to the origin]
var _given := 0.0
var _hull: CollisionShape3D
var _shapes: Array[CollisionShape3D] = []        ## of the car
var _cab: CollisionShape3D
var _ride_shapes: Array[CollisionShape3D] = []   ## of what is in its place
var _steer_now := 0.0
var _rays: Array[PhysicsRayQueryParameters3D] = []


func _ready() -> void:
	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	can_sleep = false
	collision_mask = GROUND | LOOSE | FIXED
	continuous_cd = true
	contact_monitor = true
	max_contacts_reported = 6
	linear_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	angular_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	linear_damp = 0.0
	angular_damp = 0.02
	var mat := PhysicsMaterial.new()
	mat.friction = 0.35
	mat.bounce = 0.05
	physics_material_override = mat
	_hull = _box(spec.hull[0], spec.hull[1])
	_cab = _box(spec.cab[0], spec.cab[1])
	_shapes = [_hull, _cab]
	for i in 4:
		var w := Tyre.new()
		w.steers = i < 2
		w.length = spec.travel * 0.5
		wheels.append(w)
		var q := PhysicsRayQueryParameters3D.new()
		q.exclude = [get_rid()]
		q.collision_mask = 1
		_rays.append(q)
	fit(spec)


## `w` in place of wheels and engine, with its own `boxes` ([size or Shape3D, place] each), or (null) the car again; then fit() is next.
func fly(w: Mover, s: CarSpec = null, boxes := []) -> void:
	wings = w
	for c in _ride_shapes:
		remove_child(c)
		c.queue_free()
	_ride_shapes.clear()
	for b: Array in boxes if w else []:
		_ride_shapes.append(_box(b[0], b[1]))
	for c in _shapes:
		c.set_deferred("disabled", w != null)
	if w == null:
		axis_lock_angular_x = false            # a person on foot is held upright
		axis_lock_angular_y = false
		axis_lock_angular_z = false
		return
	spec = s
	half = s.hull[0] / 2.0
	mass = s.mass
	center_of_mass = s.com
	inertia = s.inertia
	for i in 4:                                      # for sounds, dust and vibration
		wheels[i].contact = false
		wheels[i].load = 0.0
		wheels[i].slip = 0.0
		wheels[i].slide = Vector2.ZERO


## Makes this the car of `s`; it keeps its place and its speed.
func fit(s: CarSpec) -> void:
	spec = s
	var auto := engine.automatic
	var pedal := engine.own_clutch
	engine = CarEngine.new(s)
	engine.automatic = auto
	engine.own_clutch = pedal
	engine.gear = 0 if pedal else 1
	mass = s.mass
	center_of_mass = s.com
	inertia = s.inertia
	half = s.hull[0] / 2.0
	_hull.shape.size = s.hull[0]
	_hull.position = s.hull[1]
	_cab.shape.size = s.cab[0]
	_cab.position = s.cab[1]
	for i in 4:
		var w := wheels[i]
		w.hub = Vector3(s.track / 2 * (-1 if i % 2 == 0 else 1), s.hub, -s.wheelbase / 2 if i < 2 else s.wheelbase / 2)
		w.radius = s.radius
		w.inertia = s.wheel_inertia
		w.length = minf(w.length, s.travel)
	_tune()


## The tyres, springs and drive of this car, in the mode it is driven in now.
func _tune() -> void:
	var s := spec
	engine.eager = drift
	_front_drive = s.front_drive
	_lock_rear = s.lock_rear
	_lock_max = s.lock_max
	_handbrake_nm = s.handbrake
	var grip := Vector2(s.grip, s.grip * s.rear_grip)
	if drift:
		if s.front_drive < 1.0:
			_front_drive = s.front_drive * 0.25
			_lock_rear = maxf(s.lock_rear, 150.0)
			_lock_max = maxf(s.lock_max, 900.0)
		_handbrake_nm = maxf(s.handbrake * 1.4, 4200.0)
		grip *= Vector2(1.04, 0.93)
	_shaft_give = 0.0
	for i in wheels.size():
		var w := wheels[i]
		var a := 0 if i < 2 else 1
		w.share = (_front_drive if i < 2 else 1.0 - _front_drive) / 2.0
		w.spring = s.spring[a]
		w.bump = s.bump[a]
		w.rebound = s.rebound[a]
		w.grip = grip.x if i < 2 else grip.y
		w.loose = s.loose
		_shaft_give += w.share * w.share / w.inertia


## The nose and the tail are shorter now by so much (m).
func crush(front: float, rear: float) -> void:
	var z := spec.hull[0].z - front - rear
	if not is_equal_approx(z, _hull.shape.size.z):
		_hull.shape.size.z = z
		_hull.position.z = spec.hull[1].z + (front - rear) / 2.0


## What collides now: [size or shape, place].
func boxes() -> Array:
	var out := []
	for c: CollisionShape3D in _ride_shapes if wings else _shapes:
		out.append([c.shape.size if c.shape is BoxShape3D else c.shape.duplicate(), c.position])
	return out


## `size`: of a box, or any other Shape3D.
func _box(size: Variant, at: Vector3) -> CollisionShape3D:
	var cs := CollisionShape3D.new()
	if size is Shape3D:
		cs.shape = size
	else:
		cs.shape = BoxShape3D.new()
		cs.shape.size = size
	cs.position = at
	add_child(cs)
	return cs


## Would it touch nothing there?
func fits(t: Transform3D) -> bool:
	for c in get_children():
		if c is CollisionShape3D and c.shape and not c.disabled:
			var q := PhysicsShapeQueryParameters3D.new()
			q.shape = c.shape
			q.transform = t * c.transform
			q.collision_mask = collision_mask
			q.exclude = [get_rid()]
			if get_world_3d().direct_space_state.intersect_shape(q, 1):
				return false
	return true


## Puts the car down at rest. `up`: of the ground there, so that a held car does not float on a slope.
func place(at: Vector3, yaw: float, up := Vector3.UP) -> void:
	var t := Transform3D(Basis(Quaternion(Vector3.UP, up)) * Basis(Vector3.UP, yaw), at)
	global_transform = t
	PhysicsServer3D.body_set_state(get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM, t)
	linear_velocity = Vector3.ZERO
	angular_velocity = Vector3.ZERO
	for w in wheels:
		w.spin = 0.0
		w.stretch = Vector2.ZERO
	engine.gear = 0 if engine.own_clutch else 1    # in gear with the clutch up it would stall
	engine.shifting = 0.0
	engine.boost = 0.0
	engine.rpm = spec.idle
	engine.stalled = false
	engine.starting = 0.0
	_last_v = Vector3.ZERO
	acc = Vector3.ZERO
	hit = 0.0
	scrape = 0.0
	_steer_now = 0.0
	_last_w = Vector3.ZERO
	_touch.clear()
	placed.emit()


## The world's origin moved: the same car somewhere else, with its speed.
func shift(delta: Vector3) -> void:
	var t := global_transform
	t.origin += delta
	global_transform = t
	PhysicsServer3D.body_set_state(get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM, t)


func _physics_process(dt: float) -> void:
	_tell_blows()
	if wings:
		wings.step(self, dt)
		_last_v = linear_velocity
		_last_w = angular_velocity
		return
	var xf := global_transform
	var fwd := -xf.basis.z
	speed = linear_velocity.dot(fwd)
	_drive_mode(dt)
	_suspension(xf, dt)
	_steering(dt)

	var com := xf.basis * center_of_mass
	var along: Array[Vector3] = []
	var across: Array[Vector3] = []
	var vel: Array[Vector2] = []
	var total: Array[Vector2] = []
	for w in wheels:
		var f := (fwd.rotated(xf.basis.y, -w.steer)).slide(w.normal).normalized()
		var s := f.cross(w.normal)
		var v := linear_velocity + angular_velocity.cross(w.point - com)
		along.append(f)
		across.append(s)
		vel.append(Vector2(v.dot(f), v.dot(s)))
		total.append(Vector2.ZERO)

	var pedal := _pedals()
	var h := dt / SUBSTEPS
	abs_on = false
	tc_on = false
	esc = _stability(xf) if stability_aid and not drift else 0.0
	var hand := handbrake > 0.3
	engine.open = hand and _front_drive < 1.0
	engine.keep = drift and (hand or absf(angle) > 0.2)
	# a foot, and more so a key, does not let the clutch go in no time
	engine.clutch = move_toward(engine.clutch, clutch, dt * (12.0 if clutch > engine.clutch else 3.5))
	# with some gas the driver lets it slip until the car is fast enough for the gear
	engine.slipping = gas > 0.1 and absf(engine.rpm_in(engine.gear, speed / wheels[2].radius)) < spec.idle * 1.3
	for n in SUBSTEPS:
		var turn := shaft()
		engine.throttle = pedal.x
		if traction_aid and not drift:
			var slipping := 0.0
			for w in wheels:
				if w.share > 0.0 and absf(w.spin) * w.radius > absf(speed) + 0.5:
					slipping = maxf(slipping, w.slip)
			if slipping > 1.1:
				engine.throttle *= clampf(1.0 - (slipping - 1.1) * 1.2, 0.2, 1.0)
				tc_on = pedal.x > 0.1
		engine.throttle *= clampf(1.0 - absf(esc) / 1500.0, 0.3, 1.0)
		var t := engine.step(h, turn, _shaft_give)
		var front := (wheels[0].spin + wheels[1].spin) / 2.0
		var rear := (wheels[2].spin + wheels[3].spin) / 2.0
		var centre := 0.0 if hand else _lock(front - rear, spec.lock_centre)
		for i in 4:
			var w := wheels[i]
			var b := pedal.y * (spec.brakes.x if i < 2 else spec.brakes.y)
			if abs_aid and w.slip > 1.0 and absf(speed) > 2.0:
				b *= clampf(1.0 - (w.slip - 1.0) * 1.6, 0.0, 1.0)
				abs_on = abs_on or pedal.y > 0.2 and w.slip > 1.1 and w.contact
			if i < 2 and (esc > 0.0) == (i == 1):
				b += absf(esc)
			if i >= 2:
				b += handbrake * _handbrake_nm
			var other := wheels[i + 1 if i % 2 == 0 else i - 1]
			var drive := t * w.share - _lock(w.spin - other.spin, spec.lock_front if i < 2 else _lock_rear) \
					+ (-centre if i < 2 else centre) / 2.0
			total[i] += w.step(h, vel[i], drive, b)
	for i in 4:
		var w := wheels[i]
		w.angle = fposmod(w.angle + w.spin * dt, TAU)
		if w.contact:
			var f := total[i] / SUBSTEPS
			apply_force(w.normal * w.load + along[i] * f.x + across[i] * f.y, w.point)
	var spinning := false
	for w in wheels:
		spinning = spinning or w.share > 0.0 and w.slip > 1.3
	# in a drift the gear follows the car's speed, not the spinning wheels: no shift up in the middle of it
	var turn := speed / wheels[2].radius if drift and spinning else shaft()
	engine.update(dt, turn, not spinning, pedal.y if engine.gear > 0 else 0.0)

	var v := linear_velocity
	apply_central_force(-v * v.length() * spec.drag)
	apply_force(-xf.basis.y * v.length_squared() * spec.downforce, xf.basis * Vector3(0, 0.5, 0.1))
	_last_w = angular_velocity
	acc = acc.lerp((v - _last_v) / dt * xf.basis, 1.0 - exp(-dt * 12.0))
	_last_v = v


## Speed of the engine's side of the differentials.
func shaft() -> float:
	var s := 0.0
	for w in wheels:
		s += w.spin * w.share
	return s


func _lock(difference: float, stiff: float) -> float:
	return clampf(difference * stiff, -_lock_max, _lock_max)


## Brakes one front wheel when the car turns much more than the front wheels ask for: the beginning of a spin.
func _stability(xf: Transform3D) -> float:
	if speed < 12.0 or handbrake > 0.1:
		return 0.0
	var yaw := -angular_velocity.dot(xf.basis.y)          # + to the right
	var most := 9.5 * spec.grip / speed
	var want := clampf(speed * tan(_steer_now) / (spec.wheelbase + 0.004 * speed * speed), -most, most)
	var over := yaw - want
	if signf(over) != signf(yaw) or absf(over) < 0.16:
		return 0.0
	# turning right too much: the left wheel holds it back
	return -signf(over) * minf((absf(over) - 0.16) * 7000.0, 1900.0)


func _integrate_forces(st: PhysicsDirectBodyState3D) -> void:
	hit = 0.0
	scrape = 0.0
	_touch.clear()
	var hardest := -1.0
	for i in st.get_contact_count():
		var j := st.get_contact_impulse(i).length() / mass
		hit += j                   # one wall touches in several points
		if j > hardest:
			hardest = j
			hit_on = st.get_contact_collider_object(i)
			hit_at = st.get_contact_local_position(i) - st.transform.origin
		var o := st.get_contact_collider_object(i)
		if j > 0.0 and o:
			if not _touch.has(o):
				_touch[o] = [0.0, []]
			_touch[o][0] += j
			_touch[o][1].append(st.get_contact_local_position(i) - st.transform.origin)
		var v := st.get_contact_local_velocity_at_position(i) - st.get_contact_collider_velocity_at_position(i)
		scrape = maxf(scrape, v.slide(st.get_contact_local_normal(i)).length())


## Says what was hit, with the car's own change of speed in the last step as the measure.
func _tell_blows() -> void:
	if _touch.is_empty():
		return
	var dv := linear_velocity - _last_v
	var dw := angular_velocity - _last_w
	var touch := _touch
	_touch = {}
	if dv.length() < 0.2 and dw.length() < 0.2 or _last_v == Vector3.ZERO:
		return
	var all := 0.0
	for o: Variant in touch:                      # may be freed meanwhile
		all += touch[o][0]
	var points: Array[Vector3] = []
	_given = 0.0
	for o: Variant in touch:
		var mid := Vector3.ZERO
		for p: Vector3 in touch[o][1]:
			mid += p / touch[o][1].size()
			points.append(p)
		if is_instance_valid(o):
			struck.emit(o, dv * mass * touch[o][0] / all, global_position + mid)
	dv *= 1.0 - _given
	dw *= 1.0 - _given
	# the two that lie farthest apart are the ends of what touched
	var a := points[0]
	var b := points[0]
	for p in points:
		for q in points:
			if p.distance_squared_to(q) > a.distance_squared_to(b):
				a = p
				b = q
	var here := dv + dw.cross((a + b) / 2.0 - global_basis * center_of_mass)
	struck_all.emit(a * global_basis, b * global_basis, here * global_basis)


## For a handler of `struck`: the thing broke. 1: the car goes on as if nothing had been there, 0.7: it loses 30 % of
## the change of speed.
func give_back(share: float) -> void:
	share = clampf(share, 0.0, 1.0) * (1.0 - _given)
	linear_velocity += (_last_v - linear_velocity) * share
	angular_velocity += (_last_w - angular_velocity) * share
	_given += share


## Gas and brake as the wheels see them: with the automatic gearbox the brake pedal reverses once the car stands.
func _pedals() -> Vector2:
	if engine.automatic and engine.gear == -1:
		return Vector2(brake, gas)
	var hold := 0.0
	if not engine.own_clutch and absf(speed) < 0.4 and gas < 0.05 and brake < 0.05:
		hold = 0.25            # stands still without a foot on the brake
	return Vector2(gas, maxf(brake, hold))


func _drive_mode(_dt: float) -> void:
	if not engine.automatic or engine.shifting > 0.0:
		return
	if engine.gear == 0 and gas > 0.05 and speed > -0.6:
		engine.shift_to(1)
	elif engine.gear >= 0 and brake > 0.1 and gas < 0.05 and speed < 0.3:
		engine.shift_to(-1)
	elif engine.gear == -1 and gas > 0.05 and speed > -0.6:
		engine.shift_to(1)


func _steering(dt: float) -> void:
	var v := maxf(absf(speed), 1.0)
	# where the car goes, seen from the car: measured at the rear axle, which does not move sideways in a clean bend
	# however tight
	var back_axle := global_basis * (Vector3(0, 0, spec.wheelbase / 2) - center_of_mass)
	var side := ((linear_velocity + angular_velocity.cross(back_axle)) * global_basis).x
	var before := angle
	angle = atan2(side, speed) if speed > 2.0 else 0.0
	_angle_rate = lerpf(_angle_rate, clampf((angle - before) / dt, -4.0, 4.0), minf(dt * 20.0, 1.0))
	# at speed only as much lock as the front tyres can use; in a slide that is much more
	var most := DRIFT_STEER if drift else MAX_STEER
	var limit := atan(spec.wheelbase * 11.0 / (v * v)) + 0.10
	if drift:
		limit += 0.08 + absf(angle) * 0.35
	elif not steer_aid:
		limit += absf(angle)
	var target := steer * minf(limit, most)
	if steer_aid and speed > 5.0:
		# in a slide the front wheels turn by themselves towards where the car goes, as the caster of a real one does
		target += signf(angle) * maxf(absf(angle) - 0.07, 0.0) * (0.80 if drift else 0.75)
		if drift:
			# and against a tail that comes round fast, as a driver who feels it does
			target += _angle_rate * 0.28 * smoothstep(0.07, 0.25, absf(angle))
	target = clampf(target, -most, most)
	var back := signf(target - _steer_now) != signf(_steer_now)     # to the middle it goes faster
	var pace := lerpf(2.6, 1.1, clampf(v / 40.0, 0.0, 1.0)) * (1.6 if back else 1.0) * (1.6 if drift else 1.0)
	_steer_now = move_toward(_steer_now, target, dt * pace)
	# the inner wheel turns more, its circle is smaller
	var bend := tan(_steer_now) / spec.wheelbase
	for w in wheels:
		if w.steers:
			w.steer = atan(bend * spec.wheelbase / (1.0 - bend * w.hub.x * (0.25 if drift else 0.7))) + w.toe
		else:
			w.steer = w.toe


func _suspension(xf: Transform3D, dt: float) -> void:
	var space := get_world_3d().direct_space_state
	var down := -xf.basis.y
	for i in 4:
		var w := wheels[i]
		var top := xf.basis * w.hub
		var reach := spec.travel + w.radius
		var q := _rays[i]
		var ahead := -xf.basis.z.rotated(xf.basis.y, -w.steer)
		var before := w.length
		var best := INF
		var hit := {}
		for part in FAN:
			var d := part * (w.radius / 0.32) * (-1.0 if speed < 0.0 else 1.0)
			# from a little above, so that a wheel pressed into the ground still finds it
			q.from = xf.origin + top + ahead * d - down * 0.25
			q.to = q.from + down * (reach + 0.25)
			var h := space.intersect_ray(q)
			if h:
				var l: float = (h.position - xf.origin - top).dot(down) - sqrt(w.radius * w.radius - d * d)
				if l < best - (0.0 if d == 0.0 else 0.0005):
					best = l
					hit = h
		best -= w.bumps(dt, speed)
		w.contact = best <= spec.travel
		if not w.contact:
			w.length = minf(before + 2.0 * dt, spec.travel)
			w.compression = spec.travel - w.length
			w.load = 0.0
			w.normal = xf.basis.y
			w.point = top + down * (w.length + w.radius)
			continue
		w.point = hit.position - xf.origin
		# the side of a kerb is not ground to roll on
		w.normal = hit.normal if hit.normal.dot(xf.basis.y) > 0.6 else xf.basis.y
		w.length = clampf(best, -0.25, spec.travel)
		w.compression = spec.travel - w.length
		var rate := clampf((before - w.length) / dt, -4.0, 4.0)
		var f := w.spring * w.compression + (w.bump if rate > 0.0 else w.rebound) * rate
		var stop := spec.travel * 0.15           # the rubber at the end of the travel
		if w.length < stop:
			f += (stop - w.length) * 160000.0
		w.load = f
		if ground_of.is_valid():
			w.ground = ground_of.call(hit.collider, hit.position)
	for a in [0, 2]:
		var bar := (wheels[a].compression - wheels[a + 1].compression) * (spec.roll_bar.x if a == 0 else spec.roll_bar.y)
		wheels[a].load += bar
		wheels[a + 1].load -= bar
	for w in wheels:
		# the force stays along the ground's normal and never pulls
		w.load = clampf(w.load * maxf(w.normal.dot(xf.basis.y), 0.0), 0.0, maxf(30000.0, spec.mass * 28.0)) if w.contact else 0.0
