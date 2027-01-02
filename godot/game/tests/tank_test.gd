extends Node
## Measures the tank on a flat plane, without a map: rest, sprint, top speed, braking, pivot, bends, kerb, step, slope, the kick of its gun.
##   godot --headless --fixed-fps 120 --path godot/game res://tests/tank_test.tscn -- [--only=rest,sprint] [--trace=1]

const PARTS := ["rest", "sprint", "brake", "back", "pivot", "bend", "slope", "parked", "wall", "trench", "kick", "drop"]
const H := 1 / 120.0

var car: Car
var tank: TankMover
var spec: CarSpec
var fails := 0
var things: Array[Node] = []


func _ready() -> void:
	_run.call_deferred()


func _option(name: String, fallback := "") -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--%s=" % name):
			return a.get_slice("=", 1)
	return fallback


func _check(what: String, value: float, low: float, high: float) -> void:
	var ok := value >= low and value <= high
	fails += 0 if ok else 1
	print("%s %-46s %8.3f   (%.3f to %.3f)" % ["ok  " if ok else "FAIL", what, value, low, high])


func _run() -> void:
	spec = load("res://garage/carro_armato.gd").new().spec()
	_solid(WorldBoundaryShape3D.new(), Transform3D(), false)
	for p: String in _option("only", ",".join(PARTS)).split(","):
		print("-- ", p)
		await _fresh()
		await call("_" + p)
		for n in things:
			n.free()
		things.clear()
	print("FAILED: %d" % fails if fails else "all passed")
	get_tree().quit(1 if fails else 0)


func _solid(shape: Shape3D, at: Transform3D, goes := true) -> void:
	var b := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = shape
	b.add_child(cs)
	b.transform = at
	add_child(b)
	if goes:
		things.append(b)


func _box(size: Vector3, at: Transform3D) -> void:
	var s := BoxShape3D.new()
	s.size = size
	_solid(s, at)


func _fresh() -> void:
	if car:
		car.free()
	car = Car.new()
	car.ground_of = func(_b: Object, _p: Vector3) -> String: return "ASPHALT"
	add_child(car)
	car.spec = spec
	tank = TankMover.new(spec)
	tank.take(car)
	car.place(Vector3.ZERO, 0.0)
	await _steps(240)


func _steps(n: int) -> void:
	for i in n:
		await get_tree().physics_frame
		if _option("trace") and i % 30 == 0:
			print("   p %s v %.2f up %.3f yaw/s %.2f belts %.2f %.2f on %d rpm %d" % [car.global_position, -car.linear_velocity.dot(car.global_basis.z),
				car.global_basis.y.y, car.angular_velocity.y, tank.belts[0], tank.belts[1], tank.grounded, tank.engine.rpm])


func _rest() -> void:
	var p := car.global_position
	_check("height of the hull's origin (m)", p.y, -0.03, 0.03)
	await _steps(360)
	_check("creeps in 3 s (m)", p.distance_to(car.global_position), 0.0, 0.01)
	_check("mass (kg)", car.mass, 55999, 56001)
	_check("trembles (m/s)", car.linear_velocity.length(), 0.0, 0.01)


func _sprint() -> void:
	tank.gas = 1.0
	var t := 0.0
	var to_32 := 0.0
	while t < 30.0:
		await _steps(1)
		t += H
		if to_32 == 0.0 and car.linear_velocity.length() > 32.0 / 3.6:
			to_32 = t
	_check("0 to 32 km/h (s)", to_32, 3.5, 9.0)
	_check("top speed (km/h)", car.linear_velocity.length() * 3.6, 64.0, 74.0)
	_check("drifts sideways (m)", absf(car.global_position.x), 0.0, 1.0)


func _at(kmh: float) -> void:
	car.linear_velocity = Vector3(0, 0, -kmh / 3.6)
	tank.belts[0] = kmh / 3.6
	tank.belts[1] = kmh / 3.6
	await _steps(5)


func _brake() -> void:
	await _at(50.0)
	tank.brake = 1.0
	var p := car.global_position
	var n := 0
	while car.linear_velocity.length() > 0.3 and n < 1200 and car.linear_velocity.z < 0.0:
		await _steps(1)
		n += 1
	_check("50 to 0 km/h (m)", p.distance_to(car.global_position), 13.0, 24.0)


func _back() -> void:
	tank.brake = 1.0
	await _steps(1200)
	_check("backwards (km/h)", car.linear_velocity.z * 3.6, 18.0, 36.0)


func _pivot() -> void:
	tank.steer = 1.0
	await _steps(360)
	_check("turns on the spot (degrees a second)", -rad_to_deg(car.angular_velocity.y), 20.0, 50.0)
	_check("wanders off (m)", Vector2(car.global_position.x, car.global_position.z).length(), 0.0, 1.0)


func _bend() -> void:
	await _at(40.0)
	tank.gas = 0.7
	tank.steer = 1.0
	await _steps(360)
	_check("bend at speed (degrees a second)", -rad_to_deg(car.angular_velocity.y), 12.0, 45.0)
	_check("leans (up)", car.global_basis.y.y, 0.97, 1.0)
	_check("still fast (km/h)", car.linear_velocity.length() * 3.6, 15.0, 60.0)


func _ramp(deg: float) -> Transform3D:
	var b := Basis(Vector3.RIGHT, deg_to_rad(deg))
	return Transform3D(b, Vector3(0, 0, -8.0) + b * Vector3(0, -1.0, -60.0))


func _slope() -> void:
	_box(Vector3(20, 2, 120), _ramp(30.0))
	tank.gas = 1.0
	await _steps(2000)
	_check("climbs 30 degrees (km/h)", car.linear_velocity.length() * 3.6, 6.0, 25.0)
	_check("height reached (m)", car.global_position.y, 12.0, 80.0)


func _parked() -> void:
	_box(Vector3(20, 2, 120), _ramp(25.0))
	tank.gas = 1.0
	await _steps(1000)
	tank.gas = 0.0
	tank.hold = 1.0
	await _steps(300)
	var p := car.global_position
	await _steps(360)
	_check("held on 25 degrees, slides in 3 s (m)", p.distance_to(car.global_position), 0.0, 0.05)


func _wall() -> void:
	_box(Vector3(10, 0.9, 30), Transform3D(Basis(), Vector3(0, 0.45, -25)))
	tank.gas = 0.6
	var n := 0
	while car.global_position.z > -24.0 and n < 1500:
		await _steps(1)
		n += 1
	_check("climbs a step of 0.9 m (m)", car.global_position.y, 0.80, 1.0)


func _trench() -> void:
	# two blocks with a gap of 2.2 m, driven up to on the top of the first
	_box(Vector3(10, 2, 30), Transform3D(Basis(), Vector3(0, 1, 0)))
	_box(Vector3(10, 2, 60), Transform3D(Basis(), Vector3(0, 1, -47.2)))
	car.place(Vector3(0, 2, 0), 0.0)
	await _steps(60)
	tank.gas = 0.5
	var low := 9.0
	for i in 900:
		await _steps(1)
		low = minf(low, car.global_position.y)
	_check("over a trench of 2.2 m, lowest (m)", low, 1.5, 2.1)
	_check("came far (m)", -car.global_position.z, 25.0, 200.0)


func _kick() -> void:
	tank.kick(Vector3(0, 0, -1), car.global_transform * Vector3(0, 1.94, -2), 46000.0)
	var low := 1.0
	var far := 0.0
	for i in 240:
		await _steps(1)
		low = minf(low, car.global_basis.y.y)
		far = maxf(far, car.global_position.length())
	_check("the gun rocks it (degrees)", rad_to_deg(acos(clampf(low, -1, 1))), 0.3, 4.0)
	_check("the gun pushes it (m)", far, 0.0, 0.4)
	_check("quiet again (m/s)", car.linear_velocity.length(), 0.0, 0.05)


func _drop() -> void:
	car.place(Vector3(0, 2.0, 0), 0.0)
	var high := 0.0
	for i in 600:
		await _steps(1)
		if i > 90:
			high = maxf(high, car.global_position.y)
	_check("dropped from 2 m, springs back to (m)", high, 0.0, 0.5)
	_check("lies still (m/s)", car.linear_velocity.length(), 0.0, 0.05)
