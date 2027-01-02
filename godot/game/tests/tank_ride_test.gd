extends "res://tests/destruction_test.gd"
## The tank in the game: through a house, a shell into a house, over a car of the traffic; with --out=<folder> also pictures (needs a window).
##   godot --headless --fixed-fps 60 --path godot/game res://tests/tank_ride_test.tscn -- --packages=<f> --spawn=magliaso_paese --traffic=1 \
##       --do=board,house,shoot,car,out [--nth=0] [--kmh=35] [--out=<folder>] [--film=1]

var tank: Tank
var nth := -1


func _ready() -> void:
	var px := Game.option("size", "1280x720").split("x")
	get_window().size = Vector2i(int(px[0]), int(px[1]))
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	var s := Garage.find("Carro armato")
	await g.use_car(s, s.paint)
	if g._moving:
		await g.ready_to_drive
	tank = g.ride as Tank
	_ok("in the tank", tank != null and tank.on and tank.body.visible)
	if tank == null:
		get_tree().quit(1)
		return
	if out != "":
		await g.world.load_now(float(Game.option("reach", "400")))
	cam.far = 30000
	cam.fov = 55
	add_child(cam)
	g.camera.make_current()
	_draw(false)
	await _steps(120)
	for what in Game.option("do", "board,house,shoot,car,out").split(","):
		print("-- ", what)
		var t0 := Time.get_ticks_msec()
		await call("_" + what)
		print("   %d ms" % (Time.get_ticks_msec() - t0))
	print("FAILED: %d" % fails if fails else "all passed")
	get_tree().quit(1 if fails else 0)


func _ok(what: String, ok: bool) -> void:
	fails += 0 if ok else 1
	print("%s %s" % ["ok  " if ok else "FAIL", what])


## The software renderer needs a second for each picture: only what is kept is drawn.
func _draw(on: bool) -> void:
	get_viewport().disable_3d = not on and out != ""


func _steps(n: int) -> void:
	for i in n:
		await get_tree().physics_frame


## Looks at a place, as the player would.
func _aim(at: Vector3) -> void:
	var w := (at - tank.gun.eye).normalized()
	tank.yaw = atan2(-w.x, -w.z)
	tank.pitch = asin(w.y)


func _frame(name: String) -> void:
	if out == "":
		return
	_draw(true)
	for i in 3:
		await get_tree().process_frame
	await _shot(name)
	_draw(false)


func _board() -> void:
	await _steps(60)
	var c := g.car
	_ok("stands on its tracks (%d of 18), upright %.3f, %.2f m/s" % [tank.mover.grounded, c.global_basis.y.y, c.linear_velocity.length()],
			tank.mover.grounded >= 10 and c.linear_velocity.length() < 0.05)
	_ok("houses give way", g.destruction.on)
	await _frame("board")
	tank._see(Tank.HATCH)
	await _frame("hatch")
	tank._see(Tank.SCOPE)
	await _frame("scope")
	tank._see(Tank.BEHIND)


## --do=houses --many=5 --apart=30: one house after the other, each counted from the place where the game began.
func _houses() -> void:
	var tile := WorldOrigin.tile_at(g.car.global_position)
	var home := g.car.global_position + Vector3(0, 0.05, 0) - WorldOrigin.to_scene(tile)
	for i in int(Game.option("many", "5")):
		nth = i
		tank.mover.gas = 0.0
		g.car.linear_velocity = Vector3.ZERO
		g.car.place(home + WorldOrigin.to_scene(tile), 0.0)
		tank.mover.hold = 1.0
		await _steps(60)
		print("== house %d" % i)
		tank.mover.hold = 0.0
		await _house()


func _house() -> void:
	var s := await _find("house", int(Game.option("nth", "0")) if nth < 0 else nth)
	if s.is_empty():
		_ok("a house to drive at", false)
		return
	var dir: Vector3 = s.dir
	var c := g.car
	var at: Vector3 = s.from - dir * 2.0
	c.place(at + Vector3(0, 0.05, 0), atan2(-dir.x, -dir.z))
	tank.yaw = atan2(-dir.x, -dir.z) + 0.5
	for i in 400:
		await get_tree().physics_frame
		if i > 60 and g.world._near_queue.is_empty() and g.destruction._tasks.is_empty():
			break
	print("   the wall is at %s" % (s.at - WorldOrigin.to_scene(Vector2i(25, 17))))
	var side := dir.cross(Vector3.UP)
	if out != "":
		_look(s.at - dir * 9.0 + side * 9.0 + Vector3(0, 3.0, 0), s.at + Vector3(0, 1.0, 0))
		await _frame("house_0")
	var kmh := float(Game.option("kmh", "35"))
	c.linear_velocity = dir * kmh / 3.6
	c._last_v = c.linear_velocity
	tank.mover.belts.fill(kmh / 3.6)
	tank.mover.gas = 1.0
	var broke := [0]
	var tell := func(_w: String, _at: Vector3, _lost: float) -> void: broke[0] += 1
	g.destruction.broke.connect(tell)
	g.destruction.telling = true
	var slow := 99.0
	var worst := 0.0
	g.destruction.stats.worst_ms = 0.0
	g.destruction.stats.parts = {}
	for i in int(float(Game.option("seconds", "4")) * 60):
		var t0 := Time.get_ticks_usec()
		await get_tree().process_frame
		worst = maxf(worst, (Time.get_ticks_usec() - t0) / 1000.0)
		slow = minf(slow, c.linear_velocity.length())
		if Game.option("trace") != "" and i % 12 == 0:
			var q := PhysicsShapeQueryParameters3D.new()
			q.shape = BoxShape3D.new()
			q.shape.size = Vector3(3.7, 1.4, 7.6)
			q.transform = c.global_transform * Transform3D(Basis(), Vector3(0, 1.5, 0))
			q.exclude = [c.get_rid()]
			var on := {}
			for h in c.get_world_3d().direct_space_state.intersect_shape(q, 12):
				on["%s/%s %d" % [h.collider.get_parent().name, h.collider.name, h.collider.collision_layer]] = h.collider.get_meta_list()
			print("     %.1f m, %.1f m/s, up %.2f, high %.2f, on %d, %s" % [(c.global_position - at).dot(dir), c.linear_velocity.length(), c.global_basis.y.y, c.global_position.y - at.y, tank.mover.grounded, on])
		_draw(i % int(Game.option("each", "30")) > int(Game.option("each", "30")) - 4)
		if out != "" and i % int(Game.option("each", "30")) == int(Game.option("each", "30")) - 1:
			await _shot("house_%03d" % i)
	tank.mover.gas = 0.0
	tank.mover.hold = 1.0
	var far := (c.global_position - at).dot(dir)
	print("   %d things broke; %.1f m on, slowest %.1f m/s, now %.1f, height %.2f, upright %.2f; worst step %.1f ms, picture %.0f ms; pieces moving %d, lying %d" % [broke[0], far, slow,
			c.linear_velocity.length(), c.global_position.y - at.y, c.global_basis.y.y, g.destruction.stats.worst_ms, worst, g.destruction.rubble.live.size(), g.destruction.rubble.kept.size()])
	_costs()
	_ok("through the wall and on", broke[0] > 0 and far > 22.0)
	await _steps(200)
	if out != "":
		await _frame("house_9")
		g.camera.make_current()
		await _frame("house_9b")
	g.destruction.broke.disconnect(tell)
	tank.mover.hold = 0.0


func _shoot() -> void:
	var s := await _find("house", int(Game.option("nth", "0")) + 1)
	if s.is_empty():
		_ok("a house to shoot at", false)
		return
	var dir: Vector3 = s.dir
	var c := g.car
	c.place(s.from - dir * float(Game.option("far", "0")) + Vector3(0, 0.05, 0), atan2(-dir.x, -dir.z) + 0.4)
	await _steps(60)
	var spot: Vector3 = Vector3(s.at.x, c.global_position.y + 3.0, s.at.z)
	var t := 0.0
	while t < 8.0:
		_aim(spot)
		await _steps(1)
		t += 1.0 / Engine.physics_ticks_per_second
		if t > 1.0 and tank.gun.goes_to.is_finite() and tank.gun.goes_to.distance_to(spot) < 0.7 and g.destruction._tasks.is_empty():
			break
	print("   spot %s eye %s target %s goes_to %s at %s yaw %.2f rise %.2f" % [spot, tank.gun.eye, tank.gun.target, tank.gun.goes_to, c.global_position, tank.gun.yaw, tank.gun.rise])
	print("   on target after %.1f s, %.2f m off" % [t, tank.gun.goes_to.distance_to(spot)])
	await _frame("shoot_0")
	if out != "":
		var side := dir.cross(Vector3.UP)
		_look(c.global_position + side * 13.0 - dir * 4.0 + Vector3(0, 3.5, 0), c.global_position + dir * 7.0 + Vector3(0, 1.5, 0))
	var broke := [0]
	var tell := func(_w: String, _at: Vector3, _lost: float) -> void: broke[0] += 1
	g.destruction.broke.connect(tell)
	g.destruction.stats.worst_ms = 0.0
	g.destruction.stats.parts = {}
	_draw(true)
	tank.shoot()
	_ok("fires", tank.gun.fired == 1 and tank.gun.ready_in > 1.0)
	tank.shoot()
	_ok("one at a time", tank.gun.fired == 1)
	var worst := 0.0
	for i in 240:
		var t0 := Time.get_ticks_usec()
		await get_tree().process_frame
		worst = maxf(worst, (Time.get_ticks_usec() - t0) / 1000.0)
		if out != "" and (i in [1, 4, 9, 20, 45, 90, 180]):
			await _shot("shoot_%03d" % i)
		if i == 90:
			_draw(false)
		elif i == 170:
			_draw(true)
	print("   hits %s; picture %.0f ms; pieces moving %d, lying %d" % [tank.gun.hits, worst, g.destruction.rubble.live.size(), g.destruction.rubble.kept.size()])
	_costs()
	_ok("the shell went off", tank.gun.hits.values().reduce(func(a: int, b: int) -> int: return a + b) == 1)
	_ok("loaded again", tank.gun.ready_in == 0.0)
	g.destruction.broke.disconnect(tell)
	g.camera.make_current()


func _car() -> void:
	var c := g.car
	var bodies := g.traffic.bodies
	var w: TrafficBodies.Wreck = null
	# the nearest car of the traffic, its body made as by a blow
	for i in 900:
		await _steps(1)
		var best := 90.0
		for a: TrafficAgent in bodies._near if i % 10 == 0 else {}:
			var b: RigidBody3D = bodies._near[a]
			if TrafficKinds.ALL[a.kind].high < TankCrush.HIGHEST and b.global_position.distance_to(c.global_position) < best:
				best = b.global_position.distance_to(c.global_position)
				w = bodies._let_loose(g.traffic.copy_of(a), b, Vector3.ZERO)
				break
		if w:
			break
	_ok("a car of the traffic", w != null)
	if w == null:
		return
	w.pushed = 99.0                          # it does not drive on while the tank is put behind it
	await _steps(60)
	var x := w.body.global_transform
	var dir := (-x.basis.z if Game.option("across") == "" else x.basis.x) * Vector3(1, 0, 1)
	dir = dir.normalized()
	c.place(x.origin - dir * 9.0 + Vector3(0, 0.1, 0), atan2(-dir.x, -dir.z))
	tank.yaw = atan2(-dir.x, -dir.z) + 0.7
	await _steps(60)
	if out != "":
		var side := dir.cross(Vector3.UP)
		_look(x.origin + side * 7.0 - dir * 2.0 + Vector3(0, 2.2, 0), x.origin + Vector3(0, 0.8, 0))
		await _frame("car_0")
	tank.mover.gas = 0.55
	var high := 0.0
	for i in 420:
		await get_tree().process_frame
		high = maxf(high, c.global_position.y - x.origin.y)
		_draw(i % 40 > 36 or i % 40 == 0)
		if out != "" and i % 40 == 0 and i > 70:
			await _shot("car_%03d" % i)
		if (c.global_position - x.origin).dot(dir) > 9.0:
			break
	tank.mover.gas = 0.0
	tank.mover.hold = 1.0
	_ok("flat from %.1f to %.1f m, climbed %.2f m" % [w.flat.x, w.flat.y, high], w.flat.y - w.flat.x > 3.0 and high > 0.2)
	_ok("the car stayed there (%.2f m)" % w.body.global_position.distance_to(x.origin), w.body.global_position.distance_to(x.origin) < 1.5)
	_ok("the tank is over it, upright %.2f" % c.global_basis.y.y, (c.global_position - x.origin).dot(dir) > 5.0 and c.global_basis.y.y > 0.95)
	await _steps(60)
	await _frame("car_9")
	g.camera.make_current()
	tank.mover.hold = 0.0


func _out() -> void:
	tank.mover.hold = 1.0
	await _steps(200)
	_ok("out of the tank", await g.step_out())
	await _steps(30)
	await _frame("out")
	await g.use_car(CarSpec.compact(), Color.BLUE)
	await _steps(120)
	print("   up %.2f, %.2f m/s, mass %.0f, wheels %s" % [g.car.global_basis.y.y, g.car.linear_velocity.length(), g.car.mass, g.car.wheels.map(func(w: Tyre) -> bool: return w.contact)])
	_ok("a car again", g.ride == null and g.body.visible and g.car.mass < 3000.0 and g.car.wheels.filter(func(w: Tyre) -> bool: return w.contact).size() >= 3)      # beside a broken house the ground is uneven


## The long jobs of the breaking.
func _costs() -> void:
	var d := g.destruction
	print("   held by %s, meshes too late %d, rooms %d" % [d.stats.get("held"), d.stats.get("late", 0), d._rooms.size()])
	print("   worst step %.1f ms %s, collapse %s, shells %s" % [d.stats.worst_ms, d.stats.get("worst"), d.collapse.stats, g.explosions.stats])
	var parts: Dictionary = d.stats.parts
	for k: String in parts:
		if parts[k][2] > 3.0:
			print("      %-32s %4d times, %6.1f ms in all, longest %5.1f" % [k, parts[k][0], parts[k][1], parts[k][2]])
