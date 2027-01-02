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
	var parts := {"start": _take_off, "turn": _turns, "crash": _crash, "land": _land, "gun": _gun, "house": _house, "fast": _fast, "car": _car_again}
	for k: String in parts:
		if only == "" and not k in ["fast", "house"] and (k != "gun" or g.traffic.on) or only == k:      # the cannon wants cars: --traffic=1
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
## The jet held `from` m away from a place, its nose on it, and the trigger pulled.
func _strafe(target: Callable, from: float, seconds: float) -> void:
	var gun := g.jet.gun
	var out := Vector3(0.75, 0.45, 0.48).normalized()
	var i := 0
	var late := Time.get_ticks_msec() + 25000
	while i < int(seconds * 120) and Time.get_ticks_msec() < late:
		i += int(not g.car.freeze)                  # held: the map is not there yet
		var at: Vector3 = target.call()
		if not at.is_finite():
			print("     no target any more after %.2f s; %d cars, step at %.2f, over %.1f" % [i / 120.0, g.traffic.all.size(), g.traffic.t, g.jet.over])
			break
		g.car.global_transform = Transform3D(Basis.looking_at(-out), at + out * from) * Transform3D(Basis(), -Jet.NOSE)
		g.car.linear_velocity = -out * 120.0
		g.car.angular_velocity = Vector3.ZERO
		g.car.hit = 0.0
		gun.trigger = i > 150                       # the ground there loads first
		await get_tree().physics_frame
	gun.trigger = false


## The cannon: the cars of the traffic go up, far from the jet too, and the ground takes the rounds that miss.
func _gun() -> void:
	await _over(400.0, 120.0)
	var gun := g.jet.gun
	var bodies := g.traffic.bodies
	_ok("the cannon is ready", g.explosions._bursts.size() == Explosions.MANY and g.traffic.everyone)
	await _fly(2.0)
	_ok("cars of the traffic are known from the air (%d)" % g.traffic.all.size(), g.traffic.all.size() > 3)
	if g.traffic.all.is_empty():
		return
	# the nearest; the traffic may take away one that is far off at any time
	var first: TrafficAgent = null
	var best := INF
	for q: Array in g.traffic.all:
		var p := g.traffic.pose(q).origin
		if g.world.index.tiles.has(WorldOrigin.tile_at(p)) and p.distance_to(g.car.global_position) < best:
			best = p.distance_to(g.car.global_position)
			first = q[0]
	var seen := [Vector3.INF, Vector3.ZERO]
	var where := func() -> Vector3:
		var q := g.traffic.copy_of(first)
		if q.is_empty() or bodies.taken.has(first):
			return Vector3.INF
		var v: Vector3 = (q[3] - q[1]) / Traffic.STEP
		seen[0] = g.traffic.pose(q).origin
		return seen[0] + Vector3(0, 0.7, 0) + v * 0.4
	print("     the nearest car: %.0f m, %s" % [best, TrafficKinds.ALL[first.kind].name if first and TrafficKinds.ALL[first.kind].has("name") else str(first)])
	await _strafe(where, 420.0, 6.0)
	print("     fired %d, hits %s, aim %s, %s, wrecks %d" % [gun.fired, gun.hits, gun.aim, g.explosions.stats, bodies.wrecks.size()])
	_ok("a car 420 m away is hit", bodies.wrecks.size() > 0)
	var top := [0.0, 0.0]
	var from: Vector3 = bodies.wrecks[0].now.origin if bodies.wrecks else Vector3.ZERO
	var shifts := WorldOrigin.shifts
	await _fly(3.0, func() -> bool:
		if bodies.wrecks and WorldOrigin.shifts == shifts:
			var d: Vector3 = bodies.wrecks[0].now.origin - from
			top[0] = maxf(top[0], d.y)
			top[1] = maxf(top[1], Vector2(d.x, d.z).length())
		return false)
	_ok("and goes up", g.explosions.stats.cars > 0 and bodies.wrecks.any(func(w: TrafficBodies.Wreck) -> bool: return w.burnt))
	if bodies.wrecks:
		var w: TrafficBodies.Wreck = bodies.wrecks[0]
		await _fly(5.0)
		_ok("the burnt wreck lies on the ground (%.1f m over it)" % (w.now.origin.y - g.world.height_at(w.now.origin) if is_instance_valid(w.body) else -99.0),
				is_instance_valid(w.body) and absf(w.now.origin.y - g.world.height_at(w.now.origin)) < 2.5)
	_ok("it was thrown up, not away (%.1f m, %.1f m)" % [top[0], top[1]], top[0] > 0.5 and top[0] < 12.0)
	# the ground, and how long a round takes the computer
	var spot: Vector3 = seen[0] + Vector3(25, 0, 25)
	spot.y = g.world.height_at(spot)
	if is_nan(spot.y):
		spot = seen[0]
	var was: int = gun.hits.ground + gun.hits.other
	g.explosions.stats.worst_ms = 0.0
	await _strafe(func() -> Vector3: return spot, 700.0, 3.5)
	await _fly(1.0)
	print("     fired %d, hits %s, %s, tick %.2f ms" % [gun.fired, gun.hits, g.explosions.stats, g.traffic.stats.tick_ms])
	_ok("the ground takes the others", gun.hits.ground + gun.hits.other > was + 10)
	_ok("no round is left", gun.rounds.is_empty())
	g.jump_to(Jet.RUNWAY.duplicate())
	await g.ready_to_drive
	await _fly(1.0)
	_ok("after a jump nothing burns on", g.explosions._fires.all(func(f: Explosions.Fire) -> bool: return f.left <= 0.0))
	await g.use_car(CarSpec.sport(), Color.RED)
	_ok("out of the jet the cannon is off", not g.traffic.everyone and not g.world.aim.is_finite())


## The cannon at houses from 300 to 1,500 m: walls get holes, and how long the pictures take meanwhile. Without --fixed-fps (--max-fps 100).
func _house() -> void:
	await _over(400.0, 120.0)
	var gun := g.jet.gun
	var d := g.destruction
	var space := g.car.get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.new()
	q.collision_mask = JetGun.MEETS
	for far: float in [300.0, 700.0, 1100.0, 1500.0]:
		var way := Vector3(1.0, -0.4, 0.25).rotated(Vector3.UP, far * 0.004).normalized()
		var spot := Vector3.INF
		# the village of Agno: where a ray from above meets something high, a house stands; its wall is looked for from the jet's side
		var at := WorldOrigin.to_scene(Vector2i(26, 14), Vector3(36, 277, -334))
		for i in 150:
			_hold_at(at - way * far, way)
			await get_tree().physics_frame
		for k in 400:
			var p := at + Vector3((k % 20 - 10) * 7.0, 0, (k / 20 - 10) * 7.0)
			var low := g.world.height_at(p)
			q.from = p + Vector3(0, 40, 0)
			q.to = p - Vector3(0, 5, 0)
			var top := space.intersect_ray(q)
			if is_nan(low) or top.is_empty() or top.position.y < low + 5.0 or not top.collider is StaticBody3D:
				continue
			p.y = low + 3.5
			q.from = p - way * 160.0
			q.to = p + way * 5.0
			var h := space.intersect_ray(q)
			if h and absf(h.normal.y) < 0.3 and h.position.distance_to(p) < 14.0:
				spot = h.position
				print("     at tile %s, %s, yaw %.1f" % [WorldOrigin.tile_at(spot), WorldOrigin.local_at(spot), far * 0.004])
				break
		if not spot.is_finite():
			_ok("a wall %.0f m away" % far, false)
			continue
		var seen := {}
		var count := func(what: String, _at: Vector3, _lost: float) -> void: seen[what] = seen.get(what, 0) + 1
		d.broke.connect(count)
		d.stats.worst_ms = 0.0
		d.stats.parts = {}
		var blasts: int = d.stats.get("blasts", 0)
		var hits: Dictionary = gun.hits.duplicate()
		var ms := PackedFloat32Array()
		var last := Time.get_ticks_usec()
		var from := spot - way * far
		var aim := Vector3.INF
		var until := Time.get_ticks_msec() + 6000
		while Time.get_ticks_msec() < until:
			_hold_at(from, way)
			gun.trigger = until - Time.get_ticks_msec() > 4000
			await get_tree().process_frame
			aim = gun.aim if gun.trigger else aim
			ms.append((Time.get_ticks_usec() - last) / 1000.0)
			last = Time.get_ticks_usec()
		d.broke.disconnect(count)
		ms.sort()
		var long := {}
		for k: String in d.stats.get("parts", {}):
			if d.stats.parts[k][2] > 8.0:
				long[k] = snappedf(d.stats.parts[k][2], 0.1)
		print("     %.0f m: hits on other things %d, on the ground %d; holes %d, broke %s; pictures: median %.1f, 99 %% %.1f, longest %.1f ms, %d over 33; step %.1f ms; long: %s" % [
				far, gun.hits.other - hits.other, gun.hits.ground - hits.ground, d.stats.get("blasts", 0) - blasts, seen, ms[ms.size() / 2], ms[ms.size() * 99 / 100], ms[-1],
				Array(ms).filter(func(x: float) -> bool: return x > 33.0).size(), d.stats.worst_ms, long])
		print("     fired %d in all, crashes %d, origin moved %d, aim %.0f m off the place" % [gun.fired, g.jet.crashes, WorldOrigin.shifts, aim.distance_to(spot)])
		_ok("a house %.0f m away breaks" % far, d.stats.get("blasts", 0) > blasts)


func _hold_at(p: Vector3, way: Vector3) -> void:
	g.car.global_transform = Transform3D(Basis.looking_at(way), p) * Transform3D(Basis(), -Jet.NOSE)
	g.car.linear_velocity = way * 100.0
	g.car.angular_velocity = Vector3.ZERO
	g.car.hit = 0.0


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
