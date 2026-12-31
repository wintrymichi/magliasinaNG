class_name JetFlight
extends RefCounted
## How the jet flies and rolls on its wheels. It drives the game's one RigidBody3D (Car.wings), so that all that follows the car
## follows the jet too. Fly-by-wire: the stick asks for a pull or a turn, never for a rudder angle, so it cannot spin.
## With `assist` the stick asks for a bank and a climb, and the jet comes back to level flight by itself.
##
## Axes as the car's: it looks along -Z. Real units; drag is larger than a real one's, so that it stays under 950 km/h.

const MASS := 11000.0
const WING := 38.0                     ## m2
const LIFT := 4.0                      ## of the wing's lift coefficient, for each rad of angle of attack
const MOST_ALPHA := 0.38
const DRAG := 0.083
const INDUCED := 0.10
const DRY := 80000.0                   ## N
const BURNER := 125000.0
const PULL := 7.5                      ## g
const PUSH := -2.5
const ROLL := 3.4                      ## rad/s
const CEILING := 6000.0                ## m, where the engine has little air left
const SLOW := 74.0                     ## m/s: with the assist the engine never lets it be slower in the air
const G := 9.81
const MOST_KMH := 900                  ## for the menu
## Wheels: hub at rest above the ground's plane of the model, springs in N/m, dampers in Ns/m.
const HUBS := [Vector3(0, 0.29, -3.62), Vector3(1.56, 0.37, 1.32), Vector3(-1.56, 0.37, 1.32)]
const RADII := [0.29, 0.37, 0.37]
const SPRINGS := [160000.0, 420000.0, 420000.0]
const DAMPERS := [22000.0, 52000.0, 52000.0]
const TRAVEL := 0.32
const HARD := 7.5                      ## m/s of sinking that breaks the gear

## The pilot's hands, set by Jet every picture (or by a test).
var stick := Vector2.ZERO              ## x: right, y: back (nose up)
var rudder := 0.0                      ## right
var throttle := 0.0                    ## 0...1
var burner := false
var brake := false                     ## air brake, and the wheels' brakes
var gear_down := true
var assist := true

var height := 0.0                      ## m over the ground, INF when it is not known
var no_ground := false                 ## beyond the map: nothing there that a ray could find
var ahead := INF                       ## s until the ground if it goes on like this
var engine := 0.12                     ## what the engine gives, it follows the throttle slowly
var heat := 0.0                        ## of the afterburner, 0...1
var gear := 1.0                        ## 1 down, 0 up
var plate := 0.0                       ## the air brake
var flaps := 0.0
var alpha := 0.0
var beta := 0.0
var load := 1.0                        ## g
var speed := 0.0
var stall := false
var saves := false                     ## the assist pulls up now
var pull_up := false                   ## the ground comes
var on_wheels := 0
var pitch_now := 0.0                   ## what the surfaces show, -1...1
var roll_now := 0.0
var yaw_now := 0.0
var squat := PackedFloat32Array([0, 0, 0])      ## how far each leg is pressed in (m)
var spin := PackedFloat32Array([0, 0, 0])       ## of the wheels, rad/s
var steer := 0.0
var broken := ""                       ## why it crashed
var _q := 0.0
var _p := 0.0
var _r := 0.0
var _ray := PhysicsRayQueryParameters3D.new()
var _look_in := 0


func reset(air_speed: float) -> void:
	stick = Vector2.ZERO
	rudder = 0.0
	burner = false
	brake = false
	broken = ""
	gear = 0.0 if air_speed > 0.0 else 1.0
	gear_down = air_speed <= 0.0
	throttle = 0.55 if air_speed > 0.0 else 0.0
	engine = 0.5 if air_speed > 0.0 else 0.12
	heat = 0.0
	plate = 0.0
	flaps = 0.0 if air_speed > 0.0 else 1.0
	_q = 0.0
	_p = 0.0
	_r = 0.0
	ahead = INF
	pull_up = false
	saves = false


func airborne() -> bool:
	return on_wheels == 0


## One physics step.
func step(car: Car, dt: float) -> void:
	var b := car.global_basis
	var v := car.linear_velocity
	speed = v.length()
	car.speed = v.dot(-b.z)
	_machinery(dt)
	var vl := v * b
	alpha = atan2(-vl.y, -vl.z) if speed > 8.0 else 0.0
	beta = atan2(vl.x, -vl.z) if speed > 8.0 else 0.0
	var thin := clampf(exp(-car.global_position.y / 9500.0), 0.3, 1.0)       # the origin's height is the sea's
	var press := 0.6 * thin * speed * speed * WING
	var along := v / speed if speed > 1.0 else -b.z
	var up := b.x.cross(along).normalized()

	# engine and drag
	var share := engine
	if assist and on_wheels == 0 and height > 8.0:
		share = maxf(share, clampf((SLOW - speed) * 0.12, 0.0, 1.0))
	var push := (DRY * share + (BURNER - DRY) * heat) * lerpf(0.6, 1.0, thin) * clampf((CEILING - car.global_position.y) / 700.0, 0.12, 1.0)
	var parked := on_wheels > 0 and speed < 2.0 and throttle < 0.05 and engine < 0.2
	if parked:
		push = 0.0
	car.apply_central_force(-b.z * push)
	var cl := clampf(alpha * LIFT, -1.1, MOST_ALPHA * LIFT) * smoothstep(1.2, 0.5, absf(alpha)) + 0.3 * flaps
	stall = on_wheels == 0 and alpha > 0.35
	var cd := DRAG + INDUCED * cl * cl + 0.03 * gear + 0.02 * flaps + 0.11 * plate
	var lift := press * cl
	car.apply_central_force(up * lift - along * press * cd - b.x * press * beta * 1.1)
	load = lift / (MASS * G)

	_wheels(car, dt)
	if on_wheels > 0:
		load = 1.0
		_on_ground(car, press)
	else:
		_in_air(car, dt, lift, press)
	_look(car, v)


func _machinery(dt: float) -> void:
	var want := maxf(throttle, 0.12)
	if burner:
		want = 1.0
	engine = move_toward(engine, want, dt * (0.45 if want > engine else 0.6))
	heat = move_toward(heat, 1.0 if burner and engine > 0.9 else 0.0, dt * 2.5)
	gear = move_toward(gear, 1.0 if gear_down else 0.0, dt / 2.6)
	plate = move_toward(plate, 1.0 if brake else 0.0, dt * 2.0)
	flaps = move_toward(flaps, 1.0 if gear_down and speed < 135.0 else 0.0, dt * 0.5)


## Turns the jet so that it gets the pull and the bank that the stick asks for.
func _in_air(car: Car, dt: float, lift: float, press: float) -> void:
	var b := car.global_basis
	var up := b.y.y
	var bank := atan2(-b.x.y, up)                          # right wing low: +
	var climb := asin(clampf(car.linear_velocity.y / maxf(speed, 1.0), -1.0, 1.0))
	var hold := cos(climb) * clampf(up, -1.0, 1.0)         # the pull that keeps the path straight
	var n := 0.0
	var p := 0.0
	saves = assist and ahead < 3.6 and height > 3.0 and not gear_down
	if assist:
		var lean := stick.x * lerpf(0.6, 1.3, clampf((speed - 70.0) / 45.0, 0.0, 1.0))
		if saves:
			lean *= 0.3
		p = clampf(angle_difference(bank, lean) * 2.6, -ROLL * 0.7, ROLL * 0.7)
		var path := 0.0                                      # how fast the path should bend up (rad/s)
		if absf(stick.y) > 0.04:
			path = stick.y * (0.42 if stick.y > 0.0 else 0.30)
			# at +-60 degrees it goes on straight
			path *= clampf((1.05 - climb * signf(stick.y)) * 2.0, 0.0, 1.0)
		else:
			path = clampf((_own_climb(car) - climb) * 1.6, -0.15, 0.3)
		if saves:
			path = maxf(path, 0.7)
		n = cos(climb) / maxf(cos(clampf(bank, -1.3, 1.3)), 0.3) if up > 0.0 else -0.3
		n += path * speed / G * (1.0 if up > 0.3 else 0.0)
	else:
		p = stick.x * ROLL * clampf(speed / 110.0, 0.35, 1.0)
		n = hold + stick.y * ((PULL - 1.0) if stick.y > 0.0 else (1.0 - PUSH))
	n = clampf(n, PUSH, PULL)
	var want := clampf((n * MASS * G / maxf(press, 1.0) - 0.3 * flaps) / LIFT, -0.16, MOST_ALPHA)
	# the path itself turns: by the lift, and by the weight across it
	var bend := (lift / MASS - G * up) / maxf(speed, 25.0)
	var q := clampf(bend + (want - alpha) * 3.6, -1.6, 1.9)
	var r := beta * 2.6 - G * b.x.y / maxf(speed, 25.0) + rudder * 0.28
	_q += (q - _q) * minf(dt * 9.0, 1.0)
	_p += (p - _p) * minf(dt * 8.0, 1.0)
	_r += (r - _r) * minf(dt * 6.0, 1.0)
	car.angular_velocity = b.x * _q - b.z * _p - b.y * _r
	pitch_now = clampf((q - bend) * 1.2 + stick.y * 0.3, -1.0, 1.0)
	roll_now = clampf(p / ROLL + (p - _p) * 0.4, -1.0, 1.0)
	yaw_now = clampf(rudder + beta * 3.0, -1.0, 1.0)


## The path (rad, up) that the assist holds when nobody pulls.
func _own_climb(car: Car) -> float:
	if not gear_down:
		return 0.0
	if throttle > 0.55 or burner:
		return 0.09                                         # after the take-off it goes on climbing
	if height < 12.0:
		return -maxf(0.9, height * 0.42) / maxf(speed, 40.0)       # the last metres: always softer
	return -0.065


func _on_ground(car: Car, press: float) -> void:
	var b := car.global_basis
	_q = car.angular_velocity.dot(b.x)
	_p = 0.0
	_r = 0.0
	# the nose comes up only as far as the tail allows
	var nose := asin(clampf(-b.z.y, -1.0, 1.0))
	var want := maxf(stick.y, 0.0) * 0.19
	if stick.y > 0.05:
		car.apply_torque(b.x * clampf((want - nose) * 6.0 - _q * 5.0, -1.0, 1.0) * press * 1.6)
	elif nose > 0.02:
		car.apply_torque(b.x * clampf((0.0 - nose) * 3.0 - _q * 4.0, -1.0, 1.0) * press * 0.5)
	# the fins keep it straight
	car.apply_torque(-b.y * (beta * 1.4 + car.angular_velocity.dot(b.y) * 0.9) * press * 1.2)
	car.apply_torque(b.z * car.angular_velocity.dot(b.z) * -60000.0)
	pitch_now = stick.y
	roll_now = stick.x
	yaw_now = clampf(rudder + stick.x, -1.0, 1.0)


func _wheels(car: Car, dt: float) -> void:
	on_wheels = 0
	var b := car.global_basis
	var com := b * car.center_of_mass
	var space := car.get_world_3d().direct_space_state
	var turn := clampf(rudder + stick.x, -1.0, 1.0) * lerpf(0.75, 0.03, smoothstep(3.0, 55.0, speed))
	steer = move_toward(steer, turn, dt * 1.2)
	var near := height < 60.0 or height == INF
	for i in 3:
		var was := squat[i]
		squat[i] = 0.0
		if gear < 0.98 or not near:
			spin[i] = move_toward(spin[i], 0.0, dt * 40.0)
			continue
		var hub: Vector3 = b * HUBS[i]
		_ray.from = car.global_position + hub + b.y * 0.9
		_ray.to = car.global_position + hub - b.y * RADII[i]
		_ray.collision_mask = Car.GROUND
		_ray.exclude = [car.get_rid()]
		var hit := space.intersect_ray(_ray)
		if hit.is_empty() or hit.normal.y < 0.5:
			spin[i] = move_toward(spin[i], 0.0, dt * 10.0)
			continue
		on_wheels += 1
		var deep := clampf(RADII[i] + 0.9 - _ray.from.distance_to(hit.position), 0.0, 0.9)
		squat[i] = deep
		var at: Vector3 = hit.position - car.global_position
		var v := car.linear_velocity + car.angular_velocity.cross(at - com)
		var sink := -v.dot(hit.normal)
		if was == 0.0 and sink > HARD:
			broken = "Atterraggio troppo duro: %d m/s verso terra." % roundi(sink)
		var f: float = SPRINGS[i] * deep + DAMPERS[i] * clampf(sink, -6.0, 6.0)
		if deep > TRAVEL:
			f += (deep - TRAVEL) * 2500000.0
		f = clampf(f, 0.0, 700000.0)
		var forth := (-b.z).slide(hit.normal).normalized()
		if i == 0:
			forth = forth.rotated(hit.normal, -steer)
		var side := forth.cross(hit.normal)
		var va := v.dot(forth)
		var vs := v.dot(side)
		spin[i] = move_toward(spin[i], va / RADII[i], dt * 900.0)
		var grip := 0.75 * f
		var stop := 0.0
		if brake and i > 0:
			stop = 0.55 * f
		elif speed < 2.0 and engine < 0.2 and throttle < 0.05:
			stop = 0.4 * f                                   # parked
		var fa := -clampf(va * (9000.0 if stop == 0.0 else 200000.0), -stop - 0.018 * f, stop + 0.018 * f)
		var fs := -clampf(vs * 26000.0, -grip, grip)
		car.apply_force(hit.normal * f + forth * fa + side * fs, at)


## Looks for the ground where the jet is going, ten times a second.
func _look(car: Car, v: Vector3) -> void:
	_look_in -= 1
	if _look_in > 0:
		return
	_look_in = 12
	ahead = INF
	if on_wheels == 0 and speed > 30.0:
		_ray.from = car.global_position + car.global_basis * car.center_of_mass
		_ray.to = _ray.from + v * 4.2
		_ray.collision_mask = Car.GROUND
		_ray.exclude = [car.get_rid()]
		var hit := car.get_world_3d().direct_space_state.intersect_ray(_ray)
		if no_ground and v.y < -1.0:
			ahead = maxf(height - 120.0, 0.0) / -v.y
		if hit:
			ahead = _ray.from.distance_to(hit.position) / speed
	pull_up = ahead < 3.0 and not (gear_down and v.y > -9.0 and speed < 110.0)
