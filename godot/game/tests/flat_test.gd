extends SceneTree
## Measures the car on a flat asphalt plane, without a map: rest, 0-100, braking, grip in a bend, a slope.
##   godot --headless --path godot/game --script res://tests/flat_test.gd

var car: Car
var fails := 0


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
	car.ground_of = func(_b: Object, _p: Vector3) -> String: return "ASPHALT"
	root.add_child(car)
	car.place(Vector3(0, 0.1, 0), 0.0)
	await _steps(240)


func _run() -> void:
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
	_check("0-100 km/h (s)", t / 120.0, 6.5, 10.5)
	_check("side drift in the sprint (m)", absf(car.position.x), 0.0, 0.3)
	at = car.position
	car.gas = 0.0
	car.brake = 1.0
	while car.speed > 0.3 and t < 6000:
		await physics_frame
		t += 1
	_check("100-0 km/h (m)", car.position.distance_to(at), 33.0, 46.0)
	car.brake = 0.0

	await _new_car()
	car.gas = 1.0
	for i in 120 * 60:
		await physics_frame
		if car.position.z < -500:          # Jolt's plane is finite; this also tries Car.shift at speed
			car.shift(Vector3(0, 0, 500))
	_check("top speed (km/h)", car.speed * 3.6, 190, 250)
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
	_check("sideways grip (m/s2)", most, 7.5, 11.5)
	_check("roll in the bend (deg)", roll, 1.0, 6.0)
	_check("wheels on the ground", car.wheels.filter(func(w: Tyre) -> bool: return w.contact).size(), 3, 4)

	await _new_car()
	car.brake = 1.0
	await _steps(120 * 5)
	_check("reverse on the brake pedal (m/s)", car.speed, -18.0, -3.0)

	root.get_node("Ground").free()
	_ground(deg_to_rad(12))
	await _new_car()
	at = car.position
	await _steps(600)
	_check("creep on a 12 deg side slope (m)", car.position.distance_to(at), 0.0, 0.02)
	print("FAILED: %d" % fails if fails else "all passed")
	quit(1 if fails else 0)
