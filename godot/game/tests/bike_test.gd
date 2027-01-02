extends SceneTree
## Measures a motorbike on a flat plane, without a map: rest, sprint, top speed, braking, bends, wheelie, stoppie, falls.
##   godot --headless --fixed-fps 120 --path godot/game --script res://tests/bike_test.gd -- [--bike=0] [--only=rest,sprint] [--trace=1]
## The parts do not depend on each other: several runs at once with one part each are quicker.

const PARTS := ["rest", "sprint", "top", "brake", "bend", "swerve", "wheelie", "liftbend", "stoppie", "falls", "rough", "random", "slope", "kerb", "jump"]
## By file: 0-100 km/h (s), 400 m (s), top speed (km/h), 100-0 km/h (m): least and most.
const WANT := {
	"gekko": [5.9, 7.2, 14.2, 15.6, 145.0, 157.0, 36.0, 44.0],
	"grillo": [12.0, 17.0, 18.0, 20.5, 108.0, 122.0, 36.0, 45.0],
	"zanzara": [6.0, 8.3, 14.0, 16.0, 160.0, 175.0, 35.0, 43.0],
	"calabrone": [3.9, 5.4, 12.6, 14.4, 136.0, 152.0, 35.0, 45.0],
	"lince": [3.1, 4.2, 11.0, 12.6, 228.0, 250.0, 34.0, 42.0],
	"saetta": [3.0, 4.0, 10.6, 12.2, 250.0, 272.0, 33.0, 41.0],
	"tempesta": [2.7, 3.7, 9.7, 11.2, 285.0, 302.0, 33.0, 41.0],
}

var car: Car
var bike: BikeMover
var spec: BikeSpec
var fails := 0
var ground := "ASPHALT"
var why := ""
var trace := false
var t := 0.0


static func option(name: String, fallback := "") -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--%s=" % name):
			return a.get_slice("=", 1)
	return fallback


func _initialize() -> void:
	_run.call_deferred()


func _check(what: String, value: float, low: float, high: float) -> void:
	var ok := value >= low and value <= high
	fails += 0 if ok else 1
	print("%s %-46s %8.3f   (%.3f to %.3f)" % ["ok  " if ok else "FAIL", what, value, low, high])


func _run() -> void:
	trace = option("trace") != ""
	spec = BikeSpec.bikes()[int(option("bike", "0"))]
	print("== ", spec.name)
	var b := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = WorldBoundaryShape3D.new()
	b.add_child(cs)
	b.name = "Ground"
	root.add_child(b)
	for p: String in option("only", ",".join(PARTS)).split(","):
		print("-- ", p)
		ground = "ASPHALT"
		await call("_" + p)
	print("FAILED: %d" % fails if fails else "all passed")
	quit(1 if fails else 0)


func _new_bike(kmh := 0.0, gear := 1) -> void:
	if car:
		car.free()
	car = Car.new()
	car.ground_of = func(_b: Object, _p: Vector3) -> String: return ground
	root.add_child(car)
	bike = BikeMover.new(spec)
	bike.take(car)
	car.place(Vector3(0, 0.0, 0), 0.0)
	why = ""
	bike.fell.connect(func(w: String, _v: Vector3) -> void: why = w)
	await _steps(120)
	if kmh > 0.0:
		car.linear_velocity = Vector3(0, 0, -kmh / 3.6)
		for w in car.wheels:
			w.spin = kmh / 3.6 / w.radius
		car.engine.gear = gear
		car.engine.rpm = car.engine.rpm_in(gear, car.wheels[2].spin)
		await _steps(10)


var _n := 0
var _past: Array[String] = []           # with --history=1: the last two seconds before a fall
func _steps(n: int) -> void:
	for i in n:
		await physics_frame
		t += 1 / 120.0
		_n += 1
		if Vector2(car.position.x, car.position.z).length() > 500.0:
			car.shift(-car.position * Vector3(1, 0, 1))
		if bike and option("history") != "" and _n % 5 == 0:
			_past.append("%6.2f v %5.1f lean %5.1f want %5.1f nose %5.1f bars %5.1f N %4.0f %4.0f F %5.0f,%5.0f %5.0f,%5.0f side %5.0f %5.0f slip %.2f %.2f g%d rpm %5.0f gas %.2f steer %.1f br %.0f hb %.0f tilt %.0f yaw %.2f %s%s" % [t, car.speed, rad_to_deg(bike.lean),
					rad_to_deg(bike.want), rad_to_deg(bike.nose), rad_to_deg(bike.bars), car.wheels[0].load, car.wheels[2].load, car.wheels[0].force.x, car.wheels[0].force.y, car.wheels[2].force.x, car.wheels[2].force.y,
					bike._side_f, bike._side_r, car.wheels[0].slip, car.wheels[2].slip, car.engine.gear, car.engine.rpm, car.engine.throttle, car.steer, car.brake, car.handbrake, bike.tilt, car.angular_velocity.y, "W" if bike.wheelie else "", "S" if bike.stoppie else ""])
			if _past.size() > 50:
				_past.pop_front()
		if trace and _n % int(option("every", "12")) == 0:
				print("%6.2f v %5.1f lean %6.1f want %6.1f nose %6.1f bars %6.2f  Nf %5.0f Nr %5.0f  Ff %5.0f,%5.0f Fr %5.0f,%5.0f slip %.2f %.2f gear %d rpm %5.0f gas %.2f yaw %5.2f y %.3f" % [t, car.speed,
					rad_to_deg(bike.lean), rad_to_deg(bike.want), rad_to_deg(bike.nose), rad_to_deg(bike.bars), car.wheels[0].load, car.wheels[2].load,
					car.wheels[0].force.x, car.wheels[0].force.y, car.wheels[2].force.x, car.wheels[2].force.y, car.wheels[0].slip, car.wheels[2].slip,
					car.engine.gear, car.engine.rpm, car.engine.throttle, car.angular_velocity.y, car.position.y])


## Holds a speed with the gas.
func _hold(kmh: float) -> void:
	car.gas = clampf((kmh / 3.6 - car.speed) * 0.5 + 0.15, 0.0, 1.0)


func _upright() -> float:
	return 1.0 if bike.state == BikeMover.RIDES else 0.0


func _rest() -> void:
	await _new_bike()
	await _steps(120)
	_check("height at rest (m)", car.position.y, -0.012, 0.012)
	_check("nose at rest (deg)", rad_to_deg(bike.nose), -1.0, 1.0)
	_check("lean at rest (deg)", rad_to_deg(bike.lean), -0.5, 0.5)
	_check("speed at rest (m/s)", car.linear_velocity.length(), 0.0, 0.01)
	var at := car.position
	await _steps(600)
	_check("creep in 5 s (m)", car.position.distance_to(at), 0.0, 0.02)
	car.brake = 1.0
	await _steps(240)
	_check("walks back with the brake held (m/s)", car.speed, -1.6, -0.5)


func _sprint() -> void:
	await _new_bike()
	car.gas = 1.0
	t = 0.0
	var way := 0.0
	var hundred := 0.0
	var nose := 0.0
	while way < 400.0 and t < 40.0:
		await _steps(1)
		way += car.speed / 120.0
		nose = maxf(nose, bike.nose)
		if hundred == 0.0 and car.speed > 100 / 3.6:
			hundred = t
	var w: Array = WANT[spec.file]
	_check("0-100 km/h (s)", hundred, w[0], w[1])
	_check("400 m (s)", t, w[2], w[3])
	_check("highest nose in the sprint (deg)", rad_to_deg(nose), 0.0, 16.0)
	_check("still upright", _upright(), 1, 1)


func _top() -> void:
	await _new_bike(130.0, spec.gears.size())
	car.gas = 1.0
	await _steps(120 * 35)
	var w: Array = WANT[spec.file]
	_check("top speed (km/h)", car.speed * 3.6, w[4], w[5])
	_check("lean (deg)", absf(rad_to_deg(bike.lean)), 0.0, 1.0)


func _brake() -> void:
	await _new_bike(100.0, 4)
	car.brake = 1.0
	var at := 0.0
	var tail := 0.0
	while car.speed > 0.3 and at < 100.0:
		await _steps(1)
		at += car.speed / 120.0
		tail = minf(tail, bike.nose)
	var w: Array = WANT[spec.file]
	_check("100-0 km/h (m)", at, w[6], w[7])
	_check("lowest nose (deg)", rad_to_deg(tail), -12.0, 0.0)
	_check("still upright", _upright(), 1, 1)


func _bend() -> void:
	for kmh: float in [30.0, 60.0, 100.0]:
		await _new_bike(kmh, 2 if kmh < 50 else 3 if kmh < 80 else 4)
		car.steer = 1.0
		var least := 9.0
		var most := 0.0
		var side := 0.0
		for i in 120 * 8:
			_hold(kmh)
			await _steps(1)
			if i > 300:
				least = minf(least, bike.lean)
				most = maxf(most, bike.lean)
				side = lerpf(side, absf(car.angular_velocity.dot(Vector3.UP) * car.speed), 0.02)
		print("   at %d km/h: lean %.1f to %.1f deg, %.2f m/s2, %.0f km/h" % [kmh, rad_to_deg(least), rad_to_deg(most), side, car.speed * 3.6])
		_check("leans at %d km/h (deg)" % kmh, rad_to_deg(most), 30.0, 52.0)
		_check("steady in the bend (deg)", rad_to_deg(most - least), 0.0, 4.0)
		_check("turns as the lean says", side / (9.81 * tan(maxf(bike.lean, 0.1))), 0.75, 1.15)
		_check("still upright", _upright(), 1, 1)


## Left, right, left, and straight again: the bars go the other way first.
func _swerve() -> void:
	for kmh: float in [40.0, 90.0, 140.0]:
		await _new_bike(kmh, 2 if kmh < 50 else 4 if kmh < 100 else 6)
		car.steer = 1.0
		var first := 0.0
		for i in 24:
			_hold(kmh)
			await _steps(1)
			first = minf(first, bike.bars)
		_check("counter-steering at %d km/h (deg)" % kmh, rad_to_deg(first), -15.0, -0.1)
		var t0 := t
		car.steer = -1.0
		while bike.lean > -0.5 and t - t0 < 4.0:
			_hold(kmh)
			await _steps(1)
		_check("over to the other side (s)", t - t0, 0.3, 1.9)
		car.steer = 0.0
		for i in 300:
			_hold(kmh)
			await _steps(1)
		_check("straight again (deg)", absf(rad_to_deg(bike.lean)), 0.0, 1.0)
		_check("still upright", _upright(), 1, 1)


func _wheelie() -> void:
	await _new_bike(25.0, 1)
	bike.tilt = 1.0
	car.gas = 1.0
	var high := 0.0
	var s := 0.0
	for i in 120 * 6:
		await _steps(1)
		high = maxf(high, bike.nose)
		s = maxf(s, bike.up_s)
	_check("wheelie with the help: highest nose (deg)", rad_to_deg(high), 20.0, 55.0)
	_check("longest time on one wheel (s)", s, 1.0 if spec.file == "grillo" else 2.0, 7.0)
	bike.tilt = 0.0
	car.gas = 0.1
	await _steps(240)
	_check("both wheels down again (deg)", absf(rad_to_deg(bike.nose)), 0.0, 4.0)
	_check("still upright", _upright(), 1, 1)


## The front up and the bars all the way round: a clumsy thing to do, and the help must cope.
func _liftbend() -> void:
	for kmh: float in [30.0, 50.0, 80.0]:
		await _new_bike(kmh, 1 if kmh < 45 else 2)
		bike.tilt = 1.0
		car.gas = 1.0
		await _steps(120)
		car.steer = 1.0
		var n := 0
		for i in 360:
			await _steps(1)
			if bike.state == BikeMover.DOWN:
				print("   fell at %.0f km/h: %s" % [car.linear_velocity.length() * 3.6, why])
				for l in _past:
					print("      ", l)
				break
			n += 1
		_check("front up and bars round at %d km/h: stays up (s)" % kmh, n / 120.0, 2.9, 3.1)


func _stoppie() -> void:
	await _new_bike(80.0, 3)
	bike.tilt = -1.0
	car.brake = 1.0
	var low := 0.0
	var s := 0.0
	while car.speed > 1.5 and s < 9.0:
		await _steps(1)
		low = minf(low, bike.nose)
		s = maxf(s, bike.up_s)
	_check("stoppie with the help: lowest nose (deg)", rad_to_deg(low), -40.0, -10.0)
	_check("longest time on the front wheel (s)", s, 0.5, 5.0)
	bike.tilt = 0.0
	car.brake = 0.0
	await _steps(240)
	_check("still upright", _upright(), 1, 1)


func _falls() -> void:
	# without the help a wheelie goes over
	await _new_bike(25.0, 1)
	bike.aid = false
	car.traction_aid = false
	bike.tilt = 1.0
	for i in 120 * 5:
		car.gas = 1.0
		car.clutch = 1.0 if i < 30 and car.engine.gear < 3 else 0.0
		await _steps(1)
		if bike.state == BikeMover.DOWN:
			break
	print("   wheelie without help: ", why, " nose ", rad_to_deg(bike.nose))
	# a locked front wheel in a bend
	await _new_bike(60.0, 3)
	bike.aid = false
	car.abs_aid = false
	car.steer = 0.8
	await _steps(180)
	car.brake = 1.0
	await _steps(240)
	_check("front locked in a bend: down", 1.0 - _upright(), 1, 1)
	print("   ", why)
	await _steps(360)
	_check("slides to a stop (m/s)", car.linear_velocity.length(), 0.0, 1.0)
	_check("lies on its side", absf(car.global_basis.y.y), 0.0, 0.6)
	# wet leaves in a bend without the help
	await _new_bike(60.0, 3)
	bike.aid = false
	car.steer = 1.0
	await _steps(200)
	ground = "LEAVES_STRONG"
	await _steps(240)
	_check("leaves in a bend: down", 1.0 - _upright(), 1, 1)
	print("   ", why)
	ground = "ASPHALT"
	# a wall
	await _new_bike(50.0, 2)
	var b := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = BoxShape3D.new()
	cs.shape.size = Vector3(20, 4, 1)
	b.add_child(cs)
	b.position = Vector3(0, 0, car.position.z - 15)
	root.add_child(b)
	await _steps(240)
	_check("a wall at 50 km/h: down", 1.0 - _upright(), 1, 1)
	print("   ", why)
	b.free()
	car.place(Vector3.ZERO, 0.0)
	await _steps(240)
	_check("put back: stands (deg)", absf(rad_to_deg(bike.lean)), 0.0, 1.0)


func _rough() -> void:
	for g: String in ["GRAVEL", "GRASS", "COBBLESTONE"]:
		ground = "ASPHALT"
		await _new_bike(50.0, 2)
		ground = g
		var most := 0.0
		for i in 120 * 10:
			_hold(50.0)
			car.steer = [0.0, 0.7, -0.7, 0.0][i / 300]
			await _steps(1)
			most = maxf(most, absf(bike.lean))
		_check("%s at 50 km/h: lean (deg)" % g, rad_to_deg(most), 10.0, 45.0)
		car.steer = 0.0
		car.brake = 1.0
		car.gas = 0.0
		await _steps(400)
		_check("upright after braking on it", _upright(), 1, 1)


## Somebody who presses everything at random: with the help on, on a dry road, the bike must nearly always stay up.
func _random() -> void:
	var rng := RandomNumberGenerator.new()
	for seed: int in [1, 2, 3]:
		rng.seed = seed
		await _new_bike(50.0, 2)
		var falls := 0
		var fast := 0.0
		for i in 200:
			car.steer = [-1.0, 0.0, 1.0, rng.randf_range(-1, 1)][rng.randi() % 4]
			car.gas = [0.0, 1.0, 1.0, rng.randf()][rng.randi() % 4]
			car.brake = [0.0, 0.0, 0.0, 1.0][rng.randi() % 4]
			car.handbrake = 1.0 if rng.randf() < 0.05 else 0.0
			bike.tilt = [0.0, 0.0, 0.0, 1.0, -1.0][rng.randi() % 5]
			await _steps(rng.randi_range(10, 110))
			fast = maxf(fast, car.speed)
			if bike.state == BikeMover.DOWN:
				falls += 1
				print("   fell at %.0f km/h: %s (steer %.1f gas %.1f brake %.1f hand %.0f tilt %.0f)" % [car.linear_velocity.length() * 3.6, why, car.steer, car.gas, car.brake, car.handbrake, bike.tilt])
				for l in _past:
					print("      ", l)
				car.place(Vector3.ZERO, 0.0)
				await _steps(60)
		_check("falls in 100 s of random keys, seed %d" % seed, falls, 0, 3)
		print("   up to %.0f km/h" % (fast * 3.6))


func _box(size: Vector3, at: Vector3, turn := Vector3.ZERO) -> StaticBody3D:
	var b := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = BoxShape3D.new()
	cs.shape.size = size
	b.add_child(cs)
	b.position = at
	b.rotation = turn
	root.add_child(b)
	return b


func _slope() -> void:
	# 12 % up and across
	for turn: Vector3 in [Vector3(atan(0.12), 0, 0), Vector3(0, 0, atan(0.10))]:
		var g := root.get_node("Ground")
		g.rotation = turn
		await _new_bike()
		car.place(Vector3.ZERO, 0.0, g.basis.y)
		await _steps(120)
		var at := car.position
		await _steps(360)
		_check("creep on a slope (m)", car.position.distance_to(at), 0.0, 0.05)
		car.gas = 1.0 if spec.mass < 220.0 else 0.6     # the small ones have to be revved
		await _steps(600)
		_check("drives on the slope (km/h)", car.speed * 3.6, 30.0, 130.0)
		_check("still upright", _upright(), 1, 1)
		g.rotation = Vector3.ZERO


func _kerb() -> void:
	for kmh: float in [15.0, 40.0, 70.0]:
		await _new_bike(kmh, 2)
		var b := _box(Vector3(20, 0.24, 30), Vector3(0, 0, car.position.z - 20))
		var most := 0.0
		for i in 240:
			_hold(kmh)
			await _steps(1)
			most = maxf(most, absf(bike.nose))
		_check("kerb of 12 cm at %d km/h: nose (deg)" % kmh, rad_to_deg(most), 1.0, 30.0)
		_check("still upright", _upright(), 1, 1)
		b.free()


func _jump() -> void:
	await _new_bike(70.0, 3)
	var b := _box(Vector3(6, 0.5, 8), Vector3(0, 0.15, car.position.z - 16), Vector3(0.16, 0, 0))
	var air := 0.0
	for i in 360:
		_hold(70.0)
		await _steps(1)
		air = maxf(air, bike.air_s)
	_check("time in the air (s)", air, 0.2, 2.0)
	_check("lands on its wheels", _upright(), 1, 1)
	b.free()
