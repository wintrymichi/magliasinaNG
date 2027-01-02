extends Node3D
## The boats' physics on an endless lake, without map and game. Headless, some seconds.
##   godot --headless --fixed-fps 120 --path godot/game res://tests/boat_pool.tscn [-- --boat=offshore --trace=1]

class Body extends RigidBody3D:
	var p: BoatPhysics
	func _physics_process(dt: float) -> void:
		Lake.clock = fmod(Lake.clock + dt, 384.0)
		p.step(self, dt)

var bad := 0


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _ready() -> void:
	for n: String in BoatLines.TABLE:
		if Game.option("boat", n) == n:
			await _try(n)
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)


func _make(n: String, at := Vector3.ZERO) -> Body:
	var l := Lake.new()
	l.flat = 0.0
	var b := Body.new()
	b.p = BoatPhysics.new(BoatKind.named(n), l)
	b.mass = b.p.mass
	b.center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	b.center_of_mass = b.p.com
	b.inertia = b.p.inertia
	b.can_sleep = false
	b.linear_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	b.angular_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	b.linear_damp = 0.0
	b.angular_damp = 0.0
	b.position = at
	add_child(b)
	return b


func _bank(b: Body) -> float:
	return rad_to_deg(asin(clampf(-b.global_basis.x.y, -1.0, 1.0)))


func _nose(b: Body) -> float:
	return rad_to_deg(asin(clampf(-b.global_basis.z.y, -1.0, 1.0)))


func _go(b: Body, s: float, each := Callable()) -> void:
	for i in int(s * 120):
		await get_tree().physics_frame
		if each.is_valid():
			each.call()
		if Game.option("trace") != "" and i % 60 == 0:
			print("     %5.1f km/h nose %5.1f bank %5.1f y %5.2f wet %.2f lifted %.2f revs %.2f thrust %6.0f air %.2f bow %.1f" % [b.p.speed * 3.6, _nose(b), _bank(b), b.position.y,
					b.p.wet, b.p.lifted, b.p.revs, b.p.thrust, b.p.in_air, b.p.wet_bow])


func _try(n: String) -> void:
	print("== ", n)
	Lake.wind = 0.0
	var b := _make(n)
	print("     %d kg, centre %s" % [b.mass, b.p.com])
	await _go(b, 5)
	_ok("lies still and level (%.3f m, nose %.1f, bank %.1f)" % [b.position.y, _nose(b), _bank(b)], absf(b.position.y) < 0.05 and absf(_nose(b)) < 1.0 and absf(_bank(b)) < 0.5)
	b.angular_velocity = Vector3(0, 0, 1.2)
	await _go(b, 0.6)
	var lean := absf(_bank(b))
	await _go(b, 6)
	_ok("pushed to %.0f degrees it comes up again (%.1f)" % [lean, _bank(b)], lean > 1.5 and absf(_bank(b)) < 1.5)
	# full gas
	b.p.gas = 1.0
	var took := [0.0, -1.0, 0.0]
	await _go(b, 25, func() -> void:
		took[0] += 1.0 / 120.0
		took[2] = maxf(took[2], _nose(b))
		if took[1] < 0.0 and b.p.speed > b.p.kind.top * 0.7:
			took[1] = took[0])
	var top := b.p.speed
	_ok("full gas: %.0f km/h, 70 %% of the top after %.1f s, bow up to %.1f degrees, then %.1f" % [top * 3.6, took[1], took[2], _nose(b)],
			top > b.p.kind.top * 0.73 and took[1] > 0.0 and took[1] < 14.0 and took[2] > 2.2 and took[2] < 14.0 and _nose(b) > 0.2 and _nose(b) < 7.0)
	_ok("it planes: %.0f %% of its weight on the speed, %.2f of the bottom wet" % [b.p.lifted * 100, b.p.wet], b.p.lifted > 0.55 and b.p.wet < 0.8)
	_ok("straight on (%.1f m aside in %.0f m)" % [b.position.x, -b.position.z], absf(b.position.x) < 0.05 * absf(b.position.z))
	# a bend at speed
	b.p.wheel = 1.0
	var most := [0.0, 0.0]
	await _go(b, 6, func() -> void:
		most[0] = maxf(most[0], _bank(b))
		most[1] = minf(most[1], _bank(b)))
	var yaw := -b.angular_velocity.y
	var r := b.linear_velocity.length() / maxf(yaw, 0.001)
	_ok("turns right in a circle of %.0f m at %.0f km/h, leans in %.0f degrees (most %.0f, %.0f)" % [r, b.linear_velocity.length() * 3.6, _bank(b), most[0], most[1]],
			yaw > 0.12 and r > 9.0 and r < 130.0 and _bank(b) > 4.0 and most[0] < 45.0 and most[1] > -12.0)
	b.p.wheel = 0.0
	b.p.gas = 0.0
	var from := b.position
	await _go(b, 15)
	_ok("without gas it stops: %.1f km/h after %.0f m" % [b.linear_velocity.length() * 3.6, from.distance_to(b.position)], b.linear_velocity.length() < 2.5)
	b.p.gas = -1.0
	await _go(b, 8)
	_ok("astern: %.1f km/h" % (b.p.speed * 3.6), b.p.speed < -0.8 and b.p.speed > -6.0)
	b.queue_free()
	# waves, and three times as high as they ever are
	for high: float in [1.0, 3.0]:
		Lake.wind = high
		b = _make(n)
		b.p.gas = 1.0
		var see := [0.0, 0.0, 0.0, 0.0]
		await _go(b, 25, func() -> void:
			see[0] = maxf(see[0], absf(_bank(b)))
			see[1] = maxf(see[1], absf(_nose(b)))
			see[2] = maxf(see[2], b.p.in_air)
			see[3] = maxf(see[3], b.p.slam))
		_ok("waves x%.0f: %.0f km/h, bank up to %.0f, nose up to %.0f, longest jump %.2f s, hardest blow %.1f m/s" % [high, b.p.speed * 3.6, see[0], see[1], see[2], see[3]],
				b.p.speed > b.p.kind.top * (0.6 if high == 1.0 else 0.3) and see[0] < 35.0 and see[1] < 35.0 and b.position.y > -1.0)
		b.queue_free()
	# thrown in from above
	Lake.wind = 1.0
	b = _make(n, Vector3(0, 4, 0))
	b.angular_velocity = Vector3(0.5, 0, 0.7)
	await _go(b, 10)
	_ok("fallen from 4 m it swims (%.2f m, bank %.1f)" % [b.position.y, _bank(b)], absf(b.position.y) < 0.4 and absf(_bank(b)) < 10.0)
	b.queue_free()
