extends Node
## The fighter: runway, take-off, turn, the assist that pulls up, crash and what comes after, landing, back to the car. Headless.
##   godot --headless --fixed-fps 120 --path godot/game res://tests/jet_test.tscn -- --packages=<f> [--only=fast]
## The packages need the zone of Lugano-Agno (ti_0_0) and the far view. --only=fast: a straight flight at full power, for the loading.

var g: Game
var bad := 0


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _tell(what: String) -> void:
	var f := g.jet.flight
	print("     %s: %d km/h, %d m over the ground, bank %d, climb %.1f m/s, %.1f g, wheels %d, %s" % [what, f.speed * 3.6, g.jet.above,
			rad_to_deg(atan2(-g.car.global_basis.x.y, g.car.global_basis.y.y)), g.car.linear_velocity.y, f.load, f.on_wheels, f.broken + g.hud._msg.text])


func _fly(seconds: float, until := Callable()) -> void:
	for i in int(seconds * 120):
		await get_tree().physics_frame
		if until.is_valid() and until.call():
			return


func _ready() -> void:
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	var only := Game.option("only")
	var parts := {"start": _take_off, "turn": _turns, "crash": _crash, "land": _land, "fast": _fast, "car": _car_again}
	for k: String in parts:
		if only == "" and k != "fast" or only == k:
			await parts[k].call()
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)


## In the air over the middle of the runway. The test runs faster than the map loads: it waits for what is near.
func _over(up: float, speed: float, back := 0.0) -> void:
	if not g.jet.on:
		await g.use_car(CarSpec.jet(), Color.WHITE)
	var place: Dictionary = Jet.RUNWAY.duplicate()
	place.p += Basis(Vector3.UP, Jet.RUNWAY.yaw) * Vector3(0, 0, back) + Vector3(0, up, 0)
	place.air = speed
	var done := [false]
	g.ready_to_drive.connect(func() -> void: done[0] = true, CONNECT_ONE_SHOT)
	g.jump_to(place, true)
	while not done[0]:
		await get_tree().process_frame
	await get_tree().physics_frame


func _take_off() -> void:
	var f := g.jet.flight
	await g.use_car(CarSpec.jet(), Color.WHITE)
	_ok("on board, on the runway", g.jet.on and WorldOrigin.tile_at(g.car.global_position) == Jet.RUNWAY.tile and not g.body.visible)
	await _fly(2.0)
	_tell("stands")
	var p := g.car.global_position
	await _fly(1.0)
	_ok("stands still on three wheels (%.1f mm)" % (p.distance_to(g.car.global_position) * 1000), f.on_wheels == 3 and p.distance_to(g.car.global_position) < 0.01)
	f.burner = true
	f.throttle = 1.0
	await _fly(20.0, func() -> bool: return f.speed > 75.0)
	_tell("rolls, %d m" % p.distance_to(g.car.global_position))
	f.stick.y = 0.6
	await _fly(8.0, func() -> bool: return g.jet.above > 25.0)
	_tell("lifts, %d m" % p.distance_to(g.car.global_position))
	_ok("in the air before the runway ends", g.jet.airborne() and p.distance_to(g.car.global_position) < 1350.0)
	f.stick.y = 0.0
	f.burner = false
	await _fly(5.0)
	_tell("climbs")
	_ok("the wheels go up by themselves", f.gear < 0.1 and g.jet.above > 60.0)


func _turns() -> void:
	var f := g.jet.flight
	await _over(700.0, 130.0, 1500.0)
	f.throttle = 0.6
	f.stick.y = 1.0
	await _fly(2.5)
	_tell("pulls")
	f.stick.y = 0.0
	await _fly(6.0)
	_tell("let go")
	_ok("comes back to level flight", absf(g.car.linear_velocity.y) < 3.0)
	var h := g.car.global_position.y
	var yaw := g.car.global_rotation.y
	f.stick.x = 1.0
	await _fly(8.0)
	_tell("turns, %d degrees" % rad_to_deg(wrapf(yaw - g.car.global_rotation.y, 0.0, TAU)))
	_ok("turns and keeps its height (%.0f m)" % (g.car.global_position.y - h), absf(g.car.global_position.y - h) < 60.0 and f.load > 2.0)
	f.stick.x = 0.0
	await _fly(3.0)
	_ok("straightens itself", absf(g.car.global_basis.x.y) < 0.04)
	await _over(500.0, 130.0)
	f.stick.y = -1.0
	var least := INF
	for i in 14 * 120:
		await get_tree().physics_frame
		least = minf(least, g.jet.above)
	_tell("pushed down for 14 s, never lower than %d m" % least)
	_ok("the assist keeps it off the ground", g.jet.crashes == 0 and least < 300.0)
	f.stick = Vector2.ZERO


func _crash() -> void:
	var f := g.jet.flight
	var before := g.jet.crashes
	await _over(900.0, 170.0)
	f.assist = false
	f.throttle = 1.0
	f.stick = Vector2(0, 0.7)
	var over_top := false
	for i in 16 * 120:
		await get_tree().physics_frame
		over_top = over_top or g.car.global_basis.y.y < -0.8
		if over_top and g.car.global_basis.y.y > 0.95:
			break
	_tell("free: a loop")
	_ok("without the assist, a loop", over_top and g.jet.crashes == before)
	await _fly(9.0)
	f.stick = Vector2(0, -0.35)
	await _fly(40.0, func() -> bool: return g.jet.crashes > before)
	_tell("dives")
	_ok("and it can crash", g.jet.crashes == before + 1 and g.jet.over > 0.0 and not g.jet.body.visible)
	f.stick = Vector2.ZERO
	await _fly(20.0, func() -> bool: return g.jet.over == 0.0 and not g.is_moving())
	await _fly(0.5)
	_tell("again")
	_ok("goes on in the air", g.jet.airborne() and g.jet.above > 150.0 and g.jet.body.visible)


func _car_again() -> void:
	if not g.jet.on:
		await g.use_car(CarSpec.jet(), Color.WHITE)
	var s := CarSpec.sport()
	g.use_car(s, s.paint)
	for i in 3:
		await get_tree().process_frame
	while g.is_moving():
		await get_tree().process_frame
	await _fly(1.5)
	_ok("the car again, with its wheels", not g.jet.on and g.body.visible and g.car.wheels.all(func(w: Tyre) -> bool: return w.contact) and g.car.mass < 2000.0)


func _land() -> void:
	var f := g.jet.flight
	await _over(108.0, 85.0, 1700.0)
	f.gear_down = true
	f.gear = 1.0
	f.flaps = 1.0
	f.throttle = 0.2
	var sink := 0.0
	for i in 60 * 120:
		await get_tree().physics_frame
		if f.on_wheels > 0:
			break
		sink = -g.car.linear_velocity.y
		if i % 480 == 0:
			_tell("comes in")
	_tell("touches with %.1f m/s" % sink)
	_ok("a soft landing without a hand on the stick", f.on_wheels > 0 and f.broken == "" and sink < 4.0)
	f.throttle = 0.0
	f.brake = true
	var p := g.car.global_position
	await _fly(30.0, func() -> bool: return f.speed < 0.3)
	_tell("stopped after %d m" % p.distance_to(g.car.global_position))
	_ok("stops, whole", f.speed < 0.5 and f.broken == "" and g.jet.over == 0.0 and g.jet.above < 3.0)
	await _fly(1.0)


## Straight on at full power, low: how long the frames get and whether the ground is there in time. Not with --fixed-fps.
func _fast() -> void:
	var f := g.jet.flight
	await _over(float(Game.option("up", "250")), 200.0)
	f.throttle = 1.0
	f.burner = true
	f.stick.x = float(Game.option("bank", "0.9"))
	var w := g.world
	var ms := PackedFloat32Array()
	var held := 0
	var blind := 0
	var bare := 0
	var most := 0.0
	var worst_queue := 0
	var last := Time.get_ticks_usec()
	var until := Time.get_ticks_msec() + 30000
	var shifts := WorldOrigin.shifts
	while Time.get_ticks_msec() < until:
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		ms.append((now - last) / 1000.0)
		last = now
		held += int(g.car.freeze)
		most = maxf(most, f.speed)
		var p := g.car.global_position
		var t := WorldOrigin.tile_at(p)
		if w.index.tiles.has(t):
			blind += int(is_nan(w.height_at(p + g.car.linear_velocity * 0.5)) and w.index.tiles.has(WorldOrigin.tile_at(p + g.car.linear_velocity * 0.5)))
			bare += int(not w.loaded.has("terrain_%d_%d_0" % [t.x, t.y]) or not w.loaded.has("objects_%d_%d_6" % [t.x, t.y]) and w.index.radii[t].has(6))
		worst_queue = maxi(worst_queue, w._queue.size() + w.index.far.queue.size())
	_tell("fast")
	ms.sort()
	var n := ms.size()
	print("     %d frames, up to %d km/h: median %.1f ms, 99 %% %.1f ms, longest %.1f ms; held %d, ground half a second ahead missing %d, tile below not drawn for real %d, queue up to %d, origin moved %d" % [
			n, most * 3.6, ms[n / 2], ms[n * 99 / 100], ms[-1], held, blind, bare, worst_queue, WorldOrigin.shifts - shifts])
	print("     nodes in the world %d" % w.loaded.size())
	_ok("the ground is always there", held == 0 and blind == 0)
