class_name TankGun
extends Node3D
## The tank's gun: turret and barrel go where the player looks, one shell at a time, which flies, falls a little and goes off at the first
## thing it meets. What it does there is Explosions.shell().
##
## As with the jet's cannon (air/jet_gun.gd), far off neither houses nor cars have a body: the world loads the collision round the place aimed at,
## Destruction gets its meshes ready there, and the cars of the traffic are looked for among those that are drawn.

const SPEED := 850.0                     ## m/s
const FALLS := 9.81
const LIFE := 4.0                        ## s
const LOADS_S := 2.6                     ## until the next shell
const JOULES := 8.0e6
const KICK := 46000.0                    ## Ns
const SLIDES := 0.42                     ## m that the barrel goes back
const TURNS := 0.95                      ## rad/s of the turret
const LIFTS := 0.55
const UP := 0.36                         ## rad, highest and lowest
const LOW := -0.15
const LOW_BEHIND := -0.01                ## over the engine deck
const AIM_M := 2500.0
const LOAD_M := 1500.0
const MEETS := Car.GROUND | Car.LOOSE | Car.FIXED | Car.RAILS

class Shell:
	var at := Vector3.ZERO
	var v := Vector3.ZERO
	var age := 0.0
	var cars: Array = []                 ## of the traffic that it may meet: [m from where it was fired, TrafficAgent]

var tank: Tank
var yaw := 0.0                           ## of the turret on the hull, + to the left
var rise := 0.0
var want := Vector3.FORWARD              ## the way the player looks, in the scene
var eye := Vector3.ZERO                  ## and from where
var target := Vector3.ZERO               ## what is there
var goes_to := Vector3.INF               ## where a shell would go off now, INF: nowhere near
var ready_in := 0.0                      ## s until it is loaded
var slid := 0.0                          ## m that the barrel is back
var fired := 0
var hits := {"ground": 0, "car": 0, "other": 0}
var hit_s := 9.0                         ## s since the last hit on something, for the sight
var turning := 0.0                       ## rad/s now, for the sound
var shells: Array[Shell] = []
var _yaw_v := 0.0
var _rise_v := 0.0
var _look_in := 0.0
var _ray := PhysicsRayQueryParameters3D.new()
var _trail := MeshInstance3D.new()
var _flash := MeshInstance3D.new()
var _light := OmniLight3D.new()
var _flash_s := 0.0
var _puffs: Array[TankSmoke] = []
var _puff := 0


func _init(t: Tank) -> void:
	tank = t
	name = "Gun"


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void:
		for s in shells:
			s.at += d
		eye += d
		target += d
		if goes_to.is_finite():
			goes_to += d)
	_ray.collision_mask = MEETS
	_ray.exclude = [tank.game.car.get_rid()]
	_trail.mesh = JetGun.tracer()
	_trail.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_trail.extra_cull_margin = 200.0
	_trail.visible = false
	add_child(_trail)
	_flash.mesh = JetGun.flash()
	_flash.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_flash.visible = false
	add_child(_flash)
	_light.light_color = Color(1.0, 0.70, 0.38)
	_light.omni_range = 38.0
	_light.visible = false
	add_child(_light)
	for i in 2:
		var p := TankSmoke.new()
		add_child(p)
		_puffs.append(p)


func take(on: bool) -> void:
	shells.clear()
	ready_in = 0.0
	slid = 0.0
	goes_to = Vector3.INF
	tank.game.world.aim = Vector3.INF
	tank.game.destruction.watch(Vector3.INF)
	tank.game.traffic.everyone = on
	_trail.visible = false
	_flash.visible = false
	_light.visible = false
	if on:
		tank.game.explosions.arm()


func clear() -> void:
	shells.clear()
	for p in _puffs:
		p.stop()


## Every physics step.
func tick(dt: float) -> void:
	hit_s += dt
	var was := ready_in
	ready_in = maxf(ready_in - dt, 0.0)
	if was > 0.0 and ready_in == 0.0:
		tank.sound.loaded()
	slid = move_toward(slid, 0.0, dt * 0.55)
	_look_in -= dt
	if _look_in <= 0.0:
		_look_in = 0.05
		_look()
	_turn(dt)
	for i in range(shells.size() - 1, -1, -1):
		if _fly(shells[i], dt):
			shells.remove_at(i)


## The turret's motors follow the sight, and the barrel allows for the shell's fall.
func _turn(dt: float) -> void:
	var t := tank.game.car.global_transform
	var from := t * TankBody.TRUNNION
	var way := target - t * (TankBody.RING + Basis(Vector3.UP, yaw) * (TankBody.TRUNNION - TankBody.RING))
	if way.length() < 4.0:
		way = want * 100.0
	var time := way.length() / SPEED
	way.y += 0.5 * FALLS * time * time
	var l := (way * t.basis).normalized()
	var to_yaw := atan2(-l.x, -l.z)
	var behind := absf(wrapf(yaw, -PI, PI)) > 2.1
	var to_rise := clampf(asin(clampf(l.y, -1.0, 1.0)), LOW_BEHIND if behind else LOW, UP)
	var e := wrapf(to_yaw - yaw, -PI, PI)
	_yaw_v = move_toward(_yaw_v, clampf(e * 9.0, -TURNS, TURNS), dt * 4.5)
	_rise_v = move_toward(_rise_v, clampf((to_rise - rise) * 10.0, -LIFTS, LIFTS), dt * 5.0)
	yaw = wrapf(yaw + _yaw_v * dt, -PI, PI)
	rise = clampf(rise + _rise_v * dt, LOW, UP)
	turning = absf(_yaw_v) + 0.5 * absf(_rise_v)


## The muzzle in the hull's axes, and in the scene.
func muzzle(t: Transform3D) -> Transform3D:
	var b := Basis(Vector3.UP, yaw)
	var g := b * Basis(Vector3.RIGHT, rise)
	return t * Transform3D(g, TankBody.RING + b * (TankBody.TRUNNION - TankBody.RING) + g * Vector3(0, 0, TankBody.MUZZLE_Z - TankBody.TRUNNION.z))


func fire() -> bool:
	if ready_in > 0.0:
		return false
	var game := tank.game
	var m := muzzle(game.car.global_transform)
	var way := -m.basis.z
	# the barrel may already be inside a house: the shell starts at the turret, so it cannot jump over the wall
	var root := m * Vector3(0, 0, TankBody.TRUNNION.z - TankBody.MUZZLE_Z - 1.0)
	var s := Shell.new()
	s.at = root
	s.v = way * SPEED + game.car.linear_velocity
	s.cars = game.traffic.along(s.at, s.at + s.v * LIFE, LIFE)
	shells.append(s)
	fired += 1
	ready_in = LOADS_S
	slid = SLIDES
	_flash_s = 0.07
	tank.mover.kick(way, m.origin, KICK)
	tank.sound.shot()
	var p := _puffs[_puff]
	_puff = (_puff + 1) % _puffs.size()
	p.start(m, game.car.linear_velocity, game.world.height_at(m.origin))
	return true


## One step of a shell. True when it is over.
func _fly(s: Shell, dt: float) -> bool:
	var a := s.at
	s.v.y -= FALLS * dt
	var b := a + s.v * dt
	s.age += dt
	var game := tank.game
	var best := 1.0
	var normal := Vector3.ZERO
	var what := ""
	_ray.from = a
	_ray.to = b
	var h := get_world_3d().direct_space_state.intersect_ray(_ray)
	if h:
		best = a.distance_to(h.position) / a.distance_to(b)
		normal = h.normal
		what = "car" if h.collider.has_meta("traffic") else ("ground" if normal.y > 0.7 else "other")
	else:
		var y := game.world.height_at(b)
		var y0 := game.world.height_at(a)
		if not is_nan(y) and b.y < y and (is_nan(y0) or a.y >= y0):       # not in a tunnel
			best = clampf(inverse_lerp(a.y - (y if is_nan(y0) else y0), b.y - y, 0.0), 0.0, 1.0)
			normal = Vector3.UP
			what = "ground"
	var gone := s.age * s.v.length()
	var slack := Traffic.reach(LIFE) + a.distance_to(b)
	for q: Array in s.cars:
		if absf(q[0] - gone) > slack:
			continue
		var c: TrafficAgent = q[1]
		var copy := game.traffic.copy_of(c)
		if copy.is_empty() or game.traffic.bodies.taken.has(c):
			continue
		var x := game.traffic.pose(copy)
		if x.origin.distance_squared_to(a) > 900.0:
			continue
		var k: Dictionary = TrafficKinds.ALL[c.kind]
		var box := AABB(Vector3(-k.wide / 2.0, 0, -k.long / 2.0), Vector3(k.wide, k.high, k.long)).grow(0.15)
		var inv := x.affine_inverse()
		var p: Variant = box.intersects_segment(inv * a, inv * b)
		if p != null:
			var f := a.distance_to(x * (p as Vector3)) / a.distance_to(b)
			if f < best:
				best = f
				normal = Vector3.ZERO
				what = "car"
	if what == "" and s.age < LIFE:
		s.at = b
		return false
	if what != "":
		hits[what] += 1
		if what != "ground":
			hit_s = 0.0
		var at := a.lerp(b, best)
		if game.explosions.has_method("shell"):
			game.explosions.call("shell", at, s.v.normalized(), JOULES, normal)
		else:
			game.explosions.blow(at, 6.0, 3.0, normal)
	return true


## What a line meets: [place, found]. Beyond what has a body the ground counts as far as its height is known.
func _meet(from: Vector3, way: Vector3) -> Array:
	_ray.from = from
	_ray.to = from + way * AIM_M
	var h := get_world_3d().direct_space_state.intersect_ray(_ray)
	if h:
		return [h.position, true]
	var world := tank.game.world
	var m := 60.0
	while m < AIM_M:
		var p := from + way * m
		var y := world.height_at(p)
		if not is_nan(y) and p.y < y:
			return [from + way * (m - 15.0), true]
		m += 30.0
	return [from + way * 900.0, false]


## Where the player looks, and where the gun would hit; then the world gets ready there.
func _look() -> void:
	# nothing that is beside or behind the tank but still before the camera
	var t := tank.game.car.global_transform
	var start := eye + want * maxf((t.origin - eye).dot(want) + 1.0, 0.0)
	target = _meet(start, want)[0]
	var m := muzzle(t)
	var hit := _meet(m * Vector3(0, 0, 3.0), -m.basis.z)
	goes_to = hit[0] if hit[1] else Vector3.INF
	var near := goes_to if hit[1] and goes_to.distance_to(t.origin) < LOAD_M else Vector3.INF
	# beside the tank everything is loaded anyway
	tank.game.world.aim = near if near.is_finite() and near.distance_to(t.origin) > 120.0 else Vector3.INF
	tank.game.destruction.watch(near)


## Every picture.
func show_at(t: Transform3D, dt: float, playing: bool) -> void:
	tank.body.aim(yaw, rise, slid * smoothstep(0.0, SLIDES, slid))
	var m := muzzle(t)
	_flash_s -= dt
	_flash.visible = playing and _flash_s > 0.0
	_light.visible = playing and _flash_s > -0.06
	if _light.visible:
		_light.global_position = m * Vector3(0, 0.3, -1.5)
		_light.light_energy = 26.0 * clampf((_flash_s + 0.06) / 0.13, 0.0, 1.0)
	if _flash.visible:
		_flash.global_transform = m * Transform3D(Basis(Vector3.FORWARD, randf() * TAU).scaled(Vector3(2.2, 2.2, 1.7) * randf_range(0.85, 1.25)), Vector3.ZERO)
	_trail.visible = playing and not shells.is_empty()
	if _trail.visible:
		var s: Shell = shells[-1]
		var z := -s.v.normalized()
		var x := z.cross(Vector3.UP).normalized()
		var late := (Engine.get_physics_interpolation_fraction() - 1.0) / Engine.physics_ticks_per_second
		var wide := clampf(s.at.distance_to(tank.game.camera.global_position) * 0.006, 0.10, 2.0)
		_trail.global_transform = Transform3D(Basis(x * wide, z.cross(x) * wide, z * minf(s.age * SPEED * 0.6 + 0.1, 30.0)), s.at + s.v * late)
