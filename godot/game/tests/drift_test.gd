extends SceneTree
## Gearbox by hand, clutch, each aid on its own and the drift mode, on a flat plane without a map.
## The drifting is done by a clumsy player: keys only (all or nothing), a reaction time of 0.2 s.
##   godot --headless --fixed-fps 120 --path godot/game --script res://tests/drift_test.gd -- [--log=1] [--part=gears|drift]

const LATE := 24                     # physics steps

var car: Car
var fails := 0
var talk := false
var part := ""


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--part="):
			part = a.get_slice("=", 1)
	talk = "--log=1" in OS.get_cmdline_user_args()
	_run.call_deferred()


func _check(what: String, value: float, low: float, high: float) -> void:
	var ok := value >= low and value <= high
	fails += 0 if ok else 1
	print("%s %-52s %8.2f   (%.2f to %.2f)" % ["ok  " if ok else "FAIL", what, value, low, high])


func _steps(n: int) -> void:
	for i in n:
		await physics_frame
		if car.position.length() > 700:          # Jolt's plane is finite
			car.shift(-car.position * Vector3(1, 0, 1))


func _new_car(which: int, kmh := 0.0) -> void:
	if car:
		car.free()
	car = Car.new()
	car.ground_of = func(_b: Object, _p: Vector3) -> String: return "ASPHALT"
	car.spec = CarSpec.all()[which]
	root.add_child(car)
	car.place(Vector3(0, 0.1, 0), 0.0)
	await _steps(120)
	car.linear_velocity = Vector3(0, 0, -kmh / 3.6)
	for w in car.wheels:
		w.spin = kmh / 3.6 / w.radius


func _run() -> void:
	var b := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = WorldBoundaryShape3D.new()
	b.add_child(cs)
	root.add_child(b)
	if part != "drift":
		await _sequential()
		await _clutch()
		await _aids()
	if part != "gears":
		for which in 3:
			await _drift(which, true)
		await _drift(1, false)
	print("FAILED: %d" % fails if fails else "all passed")
	quit(1 if fails else 0)


func _sequential() -> void:
	await _new_car(0)
	var e := car.engine
	e.automatic = false
	car.gas = 1.0
	await _steps(120 * 4)
	_check("by hand it stays in first", e.gear, 1, 1)
	_check("on the limiter (rpm)", e.rpm, 6500, 7250)
	e.shift_by(1, car.shaft())
	await _steps(4)
	e.shift_by(1, car.shaft())
	await _steps(60)
	_check("two quick shifts up", e.gear, 3, 3)
	await _steps(120 * 6)
	_check("no first at speed", 1.0 if e.shift_into(1, car.shaft()) else 0.0, 0, 0)
	_check("no reverse at speed", 1.0 if e.shift_into(-1, car.shaft()) else 0.0, 0, 0)
	car.gas = 0.0
	car.brake = 1.0
	await _steps(120 * 6)
	_check("the brake does not reverse (m/s)", car.speed, -0.05, 0.05)
	car.brake = 0.0
	e.shift_into(-1, car.shaft())
	await _steps(30)
	car.gas = 0.6
	await _steps(240)
	_check("reverse on the gas (m/s)", car.speed, -15.0, -2.0)
	car.gas = 0.0
	car.brake = 1.0
	await _steps(360)
	e.shift_into(0, car.shaft())
	await _steps(30)
	e.automatic = true
	car.brake = 0.0
	car.gas = 0.5
	await _steps(240)
	_check("neutral, then automatic: it drives off (m/s)", car.speed, 1.5, 20.0)


func _clutch() -> void:
	for which in 3:
		await _new_car(which)
		var e := car.engine
		e.automatic = false
		e.own_clutch = true
		car.clutch = 1.0
		await _steps(30)
		e.shift_into(1, car.shaft())
		await _steps(60)
		_check("clutch down, in first: stands (m/s)", absf(car.speed), 0.0, 0.05)
		car.clutch = 0.0
		car.brake = 1.0
		await _steps(300)
		_check("clutch up on the brake: it stalls", 1.0 if e.stalled else 0.0, 1, 1)
		car.brake = 0.0
		car.gas = 1.0
		await _steps(120)
		_check("no drive while it is off (m/s)", absf(car.speed), 0.0, 1.0)
		car.gas = 0.0
		car.clutch = 1.0
		await _steps(180)
		_check("clutch down: it runs again (rpm)", e.rpm, e.spec.idle * 0.85, e.spec.idle * 1.3)
		car.gas = 0.6
		await _steps(50)
		car.clutch = 0.0
		await _steps(240)
		_check("pulls away (m/s)", car.speed, 3.0, 25.0)
		_check("no shift without the clutch", 1.0 if e.shift_by(1, car.shaft()) else 0.0, 0, 0)
		car.clutch = 1.0
		await _steps(12)
		_check("shift with the clutch", 1.0 if e.shift_by(1, car.shaft()) else 0.0, 1, 1)
		car.clutch = 0.0
		await _steps(360)
		_check("second bites (rpm off the wheels')", absf(e.rpm - e.rpm_in(2, car.shaft())), 0.0, 250.0)


func _aids() -> void:
	var far := []
	for on: bool in [true, false]:
		await _new_car(1, 100.0)
		car.abs_aid = on
		car.brake = 1.0
		var locked := 0
		var at := car.position
		await _steps(2)
		while car.speed > 2.0:
			await physics_frame
			if car.speed > 5.0:
				locked = maxi(locked, car.wheels.filter(func(w: Tyre) -> bool: return absf(w.spin) < 1.0).size())
		far.append(car.position.distance_to(at))
		_check("wheels locked, ABS %s" % on, locked, 0 if on else 2, 1 if on else 4)
	_check("ABS stops shorter (m)", far[1] - far[0], 1.0, 20.0)
	for on: bool in [true, false]:
		await _new_car(1)
		car.traction_aid = on
		car.gas = 1.0
		var worst := 0.0
		for i in 240:
			await physics_frame
			worst = maxf(worst, car.wheels[2].spin * car.wheels[2].radius - car.speed)
		_check("wheelspin (m/s), traction control %s" % on, worst, 0.0 if on else 4.0, 5.5 if on else 30.0)


func _drift(which: int, mode: bool) -> void:
	await _new_car(which, 60.0)
	car.assists = mode
	car.drift = mode
	car.engine.automatic = mode              # in the drift mode also for who does not shift
	car.engine.gear = 2
	car.engine.rpm = car.engine.rpm_in(2, car.shaft())
	var seen: Array[float] = []
	var good := 0
	var worst := 0.0
	var sum := 0.0
	var gone := car.position
	var way := 0.0
	for i in 120 * 10:
		seen.append(-rad_to_deg(car.angle))      # + while turning right
		var a := seen[maxi(i - LATE, 0)]
		if i < 90:
			car.steer = 1.0
			car.handbrake = 1.0 if i > 30 else 0.0
			car.gas = 0.0
		else:
			car.handbrake = 0.0
			car.gas = 1.0 if a < 50.0 else 0.0
			car.steer = 1.0 if a < 22.0 else (-1.0 if a > 34.0 else 0.0)
		await physics_frame
		way += (car.position - gone).length()
		gone = car.position
		if i > 120:
			good += 1 if seen[i] > 10.0 and seen[i] < 65.0 else 0
			worst = maxf(worst, absf(seen[i]))
			sum += seen[i]
		if car.position.length() > 700:
			car.shift(-car.position * Vector3(1, 0, 1))
			gone = car.position
		if talk and i % 30 == 0:
			print("   %.2f s  %5.1f deg  %5.1f km/h  gear %d  %d rpm  steer %.0f  gas %.0f" % [i / 120.0, seen[i], car.linear_velocity.length() * 3.6,
					car.engine.gear, car.engine.rpm, car.steer, car.gas])
	var name := "%s, %s" % [car.spec.name, "drift mode" if mode else "no aids"]
	print("   %s: mean angle %.0f deg, %.0f m, %.0f km/h at the end" % [name, sum / 1080.0, way, car.linear_velocity.length() * 3.6])
	_check("part of 9 s in a drift: " + name, good / 1080.0, ([0.03, 0.8, 0.6][which] if mode else 0.1), 1.0)
	_check("worst angle: " + name, worst, 25.0, 90.0 if mode else 180.0)
