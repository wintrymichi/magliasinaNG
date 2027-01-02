extends SceneTree
## Measures the car on a flat asphalt plane, without a map: rest, 0-100, braking, grip in a bend, a slope, a slide,
## gravel, a hit.
##   godot --headless --fixed-fps 120 --path godot/game --script res://tests/flat_test.gd -- [--car=0|1|2|fuoristrada]

var car: Car
var fails := 0
var which := 0
var want_2 := []
var file := "0"
var ground := "ASPHALT"
## Cars of the garage, by file (--car=fuoristrada): what WANT and WANT_2 have for the first three, and the most roll.
const MORE := {"fuoristrada": [[4.3, 7.0, 36.0, 50.0, 165.0, 205.0, 6.8, 9.5], [3, 5, 1.5, 6.5, 4.5, 9.5], 9.0]}
## The gear at 80 km/h, 80-120 km/h (s) and the braking on gravel: least and most.
const WANT_2 := [[4, 6, 2.0, 7.0, 4.0, 7.5], [3, 6, 0.9, 3.0, 4.0, 8.2], [4, 6, 2.0, 7.0, 4.0, 7.5]]
## By car: 0-100 km/h, 100-0 km/h, top speed, sideways grip: least and most.
const WANT := [[6.5, 9.0, 33.0, 42.0, 190.0, 250.0, 8.5, 11.0], [2.8, 4.3, 29.0, 38.0, 370.0, 430.0, 10.0, 13.5],
		[4.0, 6.0, 32.0, 41.0, 200.0, 260.0, 8.5, 11.5]]


func _initialize() -> void:
	_run.call_deferred()


func _ground(angle: float) -> void:
	var b := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = WorldBoundaryShape3D.new()
	b.add_child(cs)
	b.rotation.z = angle
	b.name = "Ground"
	root.add_child(b)


func _check(what: String, value: float, low: float, high: float) -> void:
	var ok := value >= low and value <= high
	fails += 0 if ok else 1
	print("%s %-34s %8.3f   (%.3f to %.3f)" % ["ok  " if ok else "FAIL", what, value, low, high])


func _steps(n: int) -> void:
	for i in n:
		await physics_frame


func _new_car() -> void:
	if car:
		car.free()
	car = Car.new()
	car.ground_of = func(_b: Object, _p: Vector3) -> String: return ground
	car.spec = _spec()
	root.add_child(car)
	car.place(Vector3(0, 0.1, 0), 0.0)
	await _steps(240)


## Not through Garage: it knows the whole game, and that needs the autoloads, which a --script test has not.
func _spec() -> CarSpec:
	return CarSpec.all()[which] if which < 3 else load("res://garage/%s.gd" % file).spec()


func _run() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--car="):
			file = a.get_slice("=", 1)
			which = int(file) if file.is_valid_int() else 3
	var more: Array = MORE.get(file, [])
	var want: Array = more[0] if more else WANT[which]
	want_2 = more[1] if more else WANT_2[which]
	print("== ", _spec().name)
	_ground(0.0)
	await _new_car()
	_check("height at rest (m)", car.position.y, -0.04, 0.04)
	_check("speed at rest (m/s)", car.linear_velocity.length(), 0.0, 0.005)
	_check("nose up at rest (deg)", rad_to_deg(car.rotation.x), -0.8, 0.8)
	var at := car.position
	await _steps(600)
	_check("creep in 5 s (m)", car.position.distance_to(at), 0.0, 0.01)

	var t := 0
	car.gas = 1.0
	while car.speed < 100 / 3.6 and t < 3000:
		await physics_frame
		t += 1
	_check("0-100 km/h (s)", t / 120.0, want[0], want[1])
	_check("side drift in the sprint (m)", absf(car.position.x), 0.0, 0.3)
	at = car.position
	car.gas = 0.0
	car.brake = 1.0
	while car.speed > 0.3 and t < 6000:
		await physics_frame
		t += 1
	_check("100-0 km/h (m)", car.position.distance_to(at), want[2], want[3])
	car.brake = 0.0
	# the same on a road that is wet through (Tyre.wet): longer, but it still stops straight
	var dry := car.position.distance_to(at)
	await _new_car()
	car.gas = 1.0
	while car.speed < 100 / 3.6 and t < 12000:
		await physics_frame
		t += 1
	Tyre.wet = 1.0
	at = car.position
	car.gas = 0.0
	car.brake = 1.0
	while car.speed > 0.3 and t < 12000:
		await physics_frame
		t += 1
	Tyre.wet = 0.0
	_check("100-0 km/h in the rain, times the dry", car.position.distance_to(at) / dry, 1.25, 1.55)
	_check("side drift while braking wet (m)", absf(car.position.x), 0.0, 0.5)

	await _new_car()
	car.gas = 1.0
	for i in 120 * 60:
		await physics_frame
		if car.position.z < -500:          # Jolt's plane is finite; this also tries Car.shift at speed
			car.shift(Vector3(0, 0, 500))
	_check("top speed (km/h)", car.speed * 3.6, want[4], want[5])
	_check("top gear", car.engine.gear, 5, 6)

	await _new_car()
	car.steer = 0.6
	var most := 0.0
	var roll := 0.0
	for i in 120 * 25:
		car.gas = 0.6 if car.speed < 22 else 0.15
		await physics_frame
		if i > 120 * 12:
			most = maxf(most, absf(car.speed * car.angular_velocity.y))
			roll = maxf(roll, absf(rad_to_deg(car.rotation.z)))
	_check("sideways grip (m/s2)", most, want[6], want[7])
	_check("roll in the bend (deg)", roll, 1.0, more[2] if more else 6.0)
	_check("wheels on the ground", car.wheels.filter(func(w: Tyre) -> bool: return w.contact).size(), 3, 4)

	await _new_car()
	car.brake = 1.0
	await _steps(120 * 5)
	_check("reverse on the brake pedal (m/s)", car.speed, -21.0, -3.0)

	await _slide()
	await _kickdown()
	await _gravel()
	await _wall()
	if which == 1:
		await _thousand()

	root.get_node("Ground").free()
	_ground(deg_to_rad(12))
	await _new_car()
	at = car.position
	await _steps(600)
	_check("creep on a 12 deg side slope (m)", car.position.distance_to(at), 0.0, 0.02)
	print("FAILED: %d" % fails if fails else "all passed")
	quit(1 if fails else 0)


## A hard swerve at 100 km/h: with the aids the car must not spin.
func _slide() -> void:
	await _new_car()
	car.linear_velocity = Vector3(0, 0, -100 / 3.6)
	for w in car.wheels:
		w.spin = 100 / 3.6 / w.radius
	car.engine.gear = 4
	var worst := 0.0
	for i in 120 * 6:
		car.gas = 0.3
		car.steer = 0.0 if i < 60 or i > 300 else (1.0 if i < 130 else -1.0)
		await physics_frame
		var v := car.linear_velocity * car.global_basis
		if v.length() > 5.0:
			worst = maxf(worst, absf(rad_to_deg(atan2(v.x, -v.z))))
	_check("slip angle in a swerve (deg)", worst, 1.0, 25.0)


## The strong car with its aids on: what a player without fine feet does must not throw it off the road.
func _thousand() -> void:
	await _new_car()
	car.gas = 1.0
	var t := 0
	while car.speed < 200 / 3.6 and t < 3000:
		await physics_frame
		t += 1
	_check("0-200 km/h (s)", t / 120.0, 5.0, 10.0)
	while car.speed < 300 / 3.6 and t < 5000:
		await physics_frame
		t += 1
		if car.position.z < -500:
			car.shift(Vector3(0, 0, 500))
	_check("0-300 km/h (s)", t / 120.0, 10.0, 22.0)
	# a lane change on the motorway, flat out
	var worst := 0.0
	for i in 480:
		car.steer = (0.5 if i < 50 else (-0.5 if i < 100 else 0.0))
		await physics_frame
		worst = maxf(worst, absf(rad_to_deg(car.angle)))
		if car.position.length() > 500:
			car.shift(-car.position * Vector3(1, 0, 1))
	_check("slip angle, lane change at 300 km/h (deg)", worst, 0.0, 12.0)
	car.gas = 0.0
	car.brake = 1.0
	worst = 0.0
	while car.speed > 3.0:
		await physics_frame
		worst = maxf(worst, absf(rad_to_deg(car.angle)))
		if car.position.length() > 500:
			car.shift(-car.position * Vector3(1, 0, 1))
	_check("slip angle, braking from there (deg)", worst, 0.0, 6.0)
	# all the gas in the middle of bends, slow and fast
	for kmh: float in [40.0, 80.0, 140.0]:
		await _new_car()
		for i in 120 * 9:
			car.gas = clampf((kmh / 3.6 - car.speed) * 0.4, 0.0, 0.6)
			car.steer = 0.0 if i < 120 * 6 else 0.7
			await physics_frame
			if car.position.length() > 500:
				car.shift(-car.position * Vector3(1, 0, 1))
		car.gas = 1.0
		worst = 0.0
		for i in 240:
			await physics_frame
			worst = maxf(worst, absf(rad_to_deg(car.angle)))
		_check("slip angle, full gas in a bend at %d km/h" % kmh, worst, 0.0, 20.0)


func _kickdown() -> void:
	await _new_car()
	for i in 120 * 24:
		car.gas = clampf((80 / 3.6 - car.speed) * 0.4, 0.0, 0.5)
		await physics_frame
	_check("gear at a steady 80 km/h", car.engine.gear, want_2[0], want_2[1])
	car.gas = 1.0
	var t := 0
	while car.speed < 120 / 3.6 and t < 2400:
		await physics_frame
		t += 1
	_check("80-120 km/h with the gas down (s)", t / 120.0, want_2[2], want_2[3])


func _gravel() -> void:
	ground = "GRAVEL"
	await _new_car()
	var shake := 0.0
	for i in 120 * 8:
		car.gas = 0.7 if car.speed < 17 else 0.1
		await physics_frame
		if i > 600:
			shake = maxf(shake, absf(car.acc.y))
	_check("shake on gravel at 60 km/h (m/s2)", shake, 0.3, 6.0)
	car.gas = 0.0
	car.brake = 1.0
	var at := car.position
	var v0 := car.speed
	while car.speed > 0.3:
		await physics_frame
	_check("braking on gravel (m/s2)", v0 * v0 / 2.0 / car.position.distance_to(at), want_2[4], want_2[5])
	ground = "ASPHALT"


func _wall() -> void:
	await _new_car()
	var b := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = BoxShape3D.new()
	cs.shape.size = Vector3(20, 4, 1)
	b.add_child(cs)
	b.position = Vector3(0, 0, -12)
	root.add_child(b)
	car.linear_velocity = Vector3(0, 0, -10)
	var most := 0.0
	for i in 240:
		await physics_frame
		most = maxf(most, car.hit)
	_check("hit on a wall at 36 km/h (m/s)", most, 5.0, 16.0)
	_check("upright after it", car.global_basis.y.y, 0.97, 1.0)
	b.free()
