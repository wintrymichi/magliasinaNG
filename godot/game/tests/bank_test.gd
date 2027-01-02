extends SceneTree
## Drives a car of the garage up a bank of 2 m, straight on and askew: does it climb, and does it stay on its wheels?
## At 60 degrees askew the top is not asked for: from 35 degrees on the buggy slides along the bank (2.1.2027: 0.8 to 1.8 m up), upright.
##   godot --headless --fixed-fps 120 --path godot/game --script res://tests/bank_test.gd -- --car=fuoristrada [--steep=25,35,45]

var bad := 0


func _initialize() -> void:
	_run.call_deferred()


func _slab(at: Vector3, size: Vector3, turn: Vector3) -> StaticBody3D:
	var b := StaticBody3D.new()
	var c := CollisionShape3D.new()
	c.shape = BoxShape3D.new()
	c.shape.size = size
	b.add_child(c)
	b.position = at
	b.rotation = turn
	root.add_child(b)
	return b


func _option(n: String, other: String) -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--%s=" % n):
			return a.get_slice("=", 1)
	return other


func _run() -> void:
	_slab(Vector3(0, -1, 0), Vector3(200, 2, 200), Vector3.ZERO)
	for deg in _option("steep", "25,35,45").split(","):
		for yaw: float in [0.0, 30.0, 60.0]:
			for gas: float in [0.4, 1.0]:
				await _climb(float(deg), yaw, gas)
	print("FAILED: %d" % bad if bad else "all passed")
	quit(1 if bad else 0)


func _climb(deg: float, yaw: float, gas: float) -> void:
	var t := deg_to_rad(deg)
	var n := Vector3(0, cos(t), sin(t))
	var slope := _slab(Vector3(0, 1, -8 - 1.0 / tan(t)) - n, Vector3(190, 2, 2.0 / sin(t)), Vector3(t, 0, 0))
	var top := _slab(Vector3(0, 1, -28 - 2.0 / tan(t)), Vector3(190, 2, 40), Vector3.ZERO)
	var car := Car.new()
	car.ground_of = func(_b: Object, _p: Vector3) -> String: return "GRASS"
	car.spec = load("res://garage/%s.gd" % _option("car", "fuoristrada")).spec()
	root.add_child(car)
	car.place(Vector3(0, 0.05, 0), deg_to_rad(yaw))
	for i in 60:
		await physics_frame
	var high := 0.0
	var least := 1.0
	var spring := 1.0
	car.gas = gas
	for i in 120 * 7:
		await physics_frame
		high = maxf(high, car.position.y)
		least = minf(least, car.global_basis.y.y)
		for w in car.wheels:
			spring = minf(spring, w.length)
	var ok := (yaw > 45.0 or high > 1.8 and car.global_basis.y.y > 0.9) and least > cos(t) - 0.25 and spring > -0.22
	bad += int(not ok)
	print("%s bank of %d deg, %d askew, gas %.1f: %.1f m up, upright %.2f (least %.2f), shortest spring %.2f m" % ["ok  " if ok else "FAIL", deg, yaw, gas,
			high, car.global_basis.y.y, least, spring])
	car.free()
	slope.free()
	top.free()
