class_name Car
extends RigidBody3D
## A front-wheel-drive hatchback: ray suspension, brush tyres (tyre.gd), engine and gearbox (engine.gd).
## The car looks along -Z. Inputs come from the game through the variables below.

const SUBSTEPS := 4
const TRAVEL := 0.20
const WHEELBASE := 2.60
const TRACK := 1.54
## Where the rays of a wheel stand, along its rolling direction: the wheel rests on the highest ground under its
## round shape, so it climbs a kerb over several steps and does not see a crack narrower than itself.
const FAN: Array[float] = [0.0, 0.11, -0.11, 0.21, -0.21, 0.28]
const MAX_STEER := 0.61
const BRAKE_FRONT := 2300.0
const BRAKE_REAR := 1050.0
const HANDBRAKE := 2600.0

var gas := 0.0
var brake := 0.0
var steer := 0.0               ## -1 left ... 1 right
var handbrake := 0.0
var assists := true            ## ABS and traction control
var ground_of := Callable()    ## (body, point) -> ground type

var engine := CarEngine.new()
var wheels: Array[Tyre] = []   ## front left, front right, rear left, rear right
var speed := 0.0               ## m/s, forwards positive
var _steer_now := 0.0
var _rays: Array[PhysicsRayQueryParameters3D] = []


func _ready() -> void:
	mass = 1290.0
	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	center_of_mass = Vector3(0, 0.50, -0.14)
	inertia = Vector3(1850, 2050, 460)
	can_sleep = false
	continuous_cd = true
	linear_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	angular_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	linear_damp = 0.0
	angular_damp = 0.02
	var mat := PhysicsMaterial.new()
	mat.friction = 0.35
	mat.bounce = 0.05
	physics_material_override = mat
	_box(Vector3(1.68, 0.50, 3.95), Vector3(0, 0.55, 0))
	_box(Vector3(1.35, 0.55, 2.1), Vector3(0, 1.08, 0.35))
	for i in 4:
		var w := Tyre.new()
		var front := i < 2
		w.hub = Vector3(TRACK / 2 * (-1 if i % 2 == 0 else 1), 0.42, -WHEELBASE / 2 if front else WHEELBASE / 2)
		w.steers = front
		w.driven = front
		w.length = TRAVEL * 0.5
		if not front:
			w.spring = 27000.0
			w.bump = 1900.0
			w.rebound = 2900.0
		wheels.append(w)
		var q := PhysicsRayQueryParameters3D.new()
		q.exclude = [get_rid()]
		q.collision_mask = 1
		_rays.append(q)


func _box(size: Vector3, at: Vector3) -> void:
	var cs := CollisionShape3D.new()
	var s := BoxShape3D.new()
	s.size = size
	cs.shape = s
	cs.position = at
	add_child(cs)


## Puts the car down at rest.
func place(at: Vector3, yaw: float) -> void:
	var t := Transform3D(Basis(Vector3.UP, yaw), at)
	global_transform = t
	PhysicsServer3D.body_set_state(get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM, t)
	linear_velocity = Vector3.ZERO
	angular_velocity = Vector3.ZERO
	for w in wheels:
		w.spin = 0.0
		w.stretch = Vector2.ZERO
	engine.gear = 1
	engine.shifting = 0.0
	engine.rpm = CarEngine.IDLE


## The world's origin moved: the same car somewhere else, with its speed.
func shift(delta: Vector3) -> void:
	var t := global_transform
	t.origin += delta
	global_transform = t
	PhysicsServer3D.body_set_state(get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM, t)


func _physics_process(dt: float) -> void:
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
	for n in SUBSTEPS:
		var spin := (wheels[0].spin + wheels[1].spin) / 2
		var slipping := maxf(wheels[0].slip, wheels[1].slip)
		engine.throttle = pedal.x
		if assists and slipping > 1.1 and absf(spin) * wheels[0].radius > absf(speed) + 0.5:
			engine.throttle *= clampf(1.0 - (slipping - 1.1) * 1.5, 0.0, 1.0)
		var t := engine.step(h, spin, wheels[0].inertia)
		# a mild limited-slip differential
		var lock := clampf((wheels[0].spin - wheels[1].spin) * 40.0, -250.0, 250.0)
		for i in 4:
			var w := wheels[i]
			var b := pedal.y * (BRAKE_FRONT if i < 2 else BRAKE_REAR)
			if assists and w.slip > 1.0 and absf(speed) > 2.0:
				b *= clampf(1.0 - (w.slip - 1.0) * 1.6, 0.0, 1.0)
			if i >= 2:
				b += handbrake * HANDBRAKE
			var drive := (t + (-lock if i == 0 else lock)) if w.driven else 0.0
			total[i] += w.step(h, vel[i], drive, b)
	for i in 4:
		var w := wheels[i]
		w.angle = fposmod(w.angle + w.spin * dt, TAU)
		if w.contact:
			var f := total[i] / SUBSTEPS
			apply_force(w.normal * w.load + along[i] * f.x + across[i] * f.y, w.point)
	engine.update(dt, (wheels[0].spin + wheels[1].spin) / 2, maxf(wheels[0].slip, wheels[1].slip) < 1.3)

	var v := linear_velocity
	apply_central_force(-v * v.length() * 0.40)
	apply_force(-xf.basis.y * v.length_squared() * 0.18, xf.basis * Vector3(0, 0.5, 0.1))


## Gas and brake as the wheels see them: with the automatic gearbox the brake pedal reverses once the car stands.
func _pedals() -> Vector2:
	if engine.automatic and engine.gear == -1:
		return Vector2(brake, gas)
	var hold := 0.0
	if engine.automatic and absf(speed) < 0.4 and gas < 0.05 and brake < 0.05:
		hold = 0.25            # stands still without a foot on the brake
	return Vector2(gas, maxf(brake, hold))


func _drive_mode(_dt: float) -> void:
	if not engine.automatic or engine.shifting > 0.0:
		return
	if engine.gear >= 0 and brake > 0.1 and gas < 0.05 and speed < 0.3:
		engine.shift_to(-1)
	elif engine.gear == -1 and gas > 0.05 and speed > -0.6:
		engine.shift_to(1)


func _steering(dt: float) -> void:
	# at speed only as much lock as the front tyres can use
	var v := maxf(absf(speed), 1.0)
	var limit := minf(MAX_STEER, atan(WHEELBASE * 11.0 / (v * v)) + 0.10)
	var target := steer * limit
	_steer_now = move_toward(_steer_now, target, dt * lerpf(2.6, 1.1, clampf(v / 40.0, 0.0, 1.0)))
	for w in wheels:
		if w.steers:
			w.steer = _steer_now


func _suspension(xf: Transform3D, dt: float) -> void:
	var space := get_world_3d().direct_space_state
	var down := -xf.basis.y
	for i in 4:
		var w := wheels[i]
		var top := xf.basis * w.hub
		var reach := TRAVEL + w.radius
		var q := _rays[i]
		var ahead := -xf.basis.z.rotated(xf.basis.y, -w.steer)
		var before := w.length
		var best := INF
		var hit := {}
		for d in FAN:
			if speed < 0.0:
				d = -d
			# from a little above, so that a wheel pressed into the ground still finds it
			q.from = xf.origin + top + ahead * d - down * 0.25
			q.to = q.from + down * (reach + 0.25)
			var h := space.intersect_ray(q)
			if h:
				var l: float = (h.position - xf.origin - top).dot(down) - sqrt(w.radius * w.radius - d * d)
				if l < best - (0.0 if d == 0.0 else 0.0005):
					best = l
					hit = h
		w.contact = best <= TRAVEL
		if not w.contact:
			w.length = minf(before + 2.0 * dt, TRAVEL)
			w.compression = TRAVEL - w.length
			w.load = 0.0
			w.normal = xf.basis.y
			w.point = top + down * (w.length + w.radius)
			continue
		w.point = hit.position - xf.origin
		# the side of a kerb is not ground to roll on
		w.normal = hit.normal if hit.normal.dot(xf.basis.y) > 0.6 else xf.basis.y
		w.length = clampf(best, -0.25, TRAVEL)
		w.compression = TRAVEL - w.length
		var rate := clampf((before - w.length) / dt, -4.0, 4.0)
		var f := w.spring * w.compression + (w.bump if rate > 0.0 else w.rebound) * rate
		if w.length < 0.03:
			f += (0.03 - w.length) * 160000.0
		w.load = f
		if ground_of.is_valid():
			w.ground = ground_of.call(hit.collider, hit.position)
	for a in [0, 2]:
		var bar := (wheels[a].compression - wheels[a + 1].compression) * (14000.0 if a == 0 else 9000.0)
		wheels[a].load += bar
		wheels[a + 1].load -= bar
	for w in wheels:
		# the force stays along the ground's normal and never pulls
		w.load = clampf(w.load * maxf(w.normal.dot(xf.basis.y), 0.0), 0.0, 30000.0) if w.contact else 0.0
