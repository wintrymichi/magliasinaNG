extends Node
## Pictures of the fighter in the game.
##   xvfb-run godot --fixed-fps 30 --path godot/game res://tests/jet_look.tscn -- --packages=<f> --spawn=agno --out=/tmp/shots \
##       --list="runway;air,300,130;seat,300,130,mode=2;turn,400,150,bank=0.9/burner=1;crash,200,130,crash=1;menu" [--hour=19] [--frames=10] [--set=aa:4/ao:1]
## Each: name, m over the runway, m/s, then what is done, joined by "/": mode (view), bank, pull, burner, smoke, gear, back (m before
## the runway), secs (flown before the picture), crash (secs after it), turn (of the camera on the runway), shoot (m to the car of the
## traffic that it shoots at; --traffic=3), for (secs of it), near (the picture from that many m beside the car), after (secs after the last shot).
## --house=64,278.5,-404,1.2: it shoots at that wall instead.

var g: Game


func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var size := Game.option("size", "1280x720").split("x")
	get_window().size = Vector2i(320, 180)
	get_viewport().disable_3d = true
	for o in Game.option("set", "aa:1/ao:0/reflections:0/bounce:0/shadows:0/clouds:0/grass:0/woods:0/view:0/detail:0/exposure:0/film:0/glow:0/motion_blur:0/focus:0/mist:0/relief:0").split("/", false):
		Graphics.set_option(o.get_slice(":", 0), int(o.get_slice(":", 1)), false)      # the software renderer is slow
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	get_viewport().disable_3d = true
	# from here on nothing is drawn until the last pictures: the software renderer needs seconds for each
	RenderingServer.render_loop_enabled = false
	if Game.option("hour") != "":
		g.daylight.hour = float(Game.option("hour"))
	print("boards")
	await g.use_car(CarSpec.jet(), Color.WHITE)
	var list := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--list="):
			list = a.substr(7)
	var f := g.jet.flight
	for item in list.split(";"):
		var v := item.split(",")
		var how := {}
		if v.size() > 3:
			for o in v[3].split("/"):
				how[o.get_slice("=", 0)] = float(o.get_slice("=", 1))
		RenderingServer.render_loop_enabled = false
		g.menu.close()
		if v.size() > 1:
			var place: Dictionary = Jet.RUNWAY.duplicate()
			place.p += Basis(Vector3.UP, Jet.RUNWAY.yaw) * Vector3(0, 0, how.get("back", 0.0)) + Vector3(0, float(v[1]), 0)
			place.yaw += how.get("yaw", 0.0)
			place.air = float(v[2])
			await _jump(place)
			f.throttle = 0.7
		f.stick = Vector2(how.get("bank", 0.0), how.get("pull", 0.0))
		f.burner = how.get("burner", 0.0) > 0.0
		if how.has("gear"):
			f.gear_down = how.gear > 0.0
			f.gear = how.gear
			f.flaps = how.gear
		g.jet.smoke = how.get("smoke", 0.0) > 0.0
		g.camera.mode = int(how.get("mode", 0.0))
		for i in int(how.get("secs", 2.0) * 120):
			await get_tree().physics_frame
		# it waits in the air while the map loads: the test's clock runs faster
		var v0 := g.car.linear_velocity
		var w0 := g.car.angular_velocity
		g._moving = true
		g.car.freeze = true
		g.car.set_physics_process(false)
		await g.world.load_now(float(Game.option("reach", "1500")))
		g.car.freeze = false
		g.car.set_physics_process(true)
		g.car.linear_velocity = v0
		g.car.angular_velocity = w0
		g._moving = false
		if how.has("crash"):
			g.jet.crash("Hai toccato terra.")
			for i in int(how.crash * 120):
				await get_tree().physics_frame
		var eye: Camera3D = null
		if how.has("shoot"):
			eye = await _shoot(how)
		print("draws ", v[0])
		if v[0].begins_with("menu"):
			g.menu.open(true)
			if v[0] == "menu_cars":
				g.menu._show_page("cars")
			g._turn = how.get("turn", 0.7)
		get_viewport().disable_3d = false
		get_window().size = Vector2i(int(size[0]), int(size[1]))
		RenderingServer.render_loop_enabled = true
		for i in int(Game.option("frames", "3")):
			await RenderingServer.frame_post_draw
			print("  picture at ", Time.get_ticks_msec() / 1000)
		get_window().get_texture().get_image().save_png("%s/jet_%s.png" % [Game.option("out", "/tmp/shots"), v[0]])
		if eye:
			eye.queue_free()
			g.camera.make_current()
			g.jet.hud._view.show()
		_hold = Callable()
		print("jet_%s: %d km/h, %d m over the ground" % [v[0], f.speed * 3.6, g.jet.above])
	get_tree().quit()


var _hold := Callable()                    ## keeps the jet on its target


func _physics_process(_dt: float) -> void:
	if _hold.is_valid():
		_hold.call()


## The jet dives at a car of the traffic and shoots; the last second is drawn, small, for the fire and the smoke live in the pictures.
func _shoot(how: Dictionary) -> Camera3D:
	var all := g.traffic.all.filter(func(q: Array) -> bool: return q[0].v > 3.0 and g.world.index.tiles.has(WorldOrigin.tile_at(g.traffic.pose(q).origin)))
	all.sort_custom(func(a: Array, b: Array) -> bool: return a[1].distance_squared_to(g.car.global_position) < b[1].distance_squared_to(g.car.global_position))
	if all.is_empty():
		print("no car to shoot at")
		return null
	var who: TrafficAgent = all[0][0]
	var house := Game.option("house").split_floats(",")       # x,y,z in tile 26_14, and the yaw from which it is shot at
	var at := [g.traffic.pose(all[0]).origin, 0]
	var along: Vector3 = all[0][4]
	var out := (-along * 0.9 + Vector3(0, 0.34, 0) + along.cross(Vector3.UP) * 0.25).normalized()
	if house.size() == 4:
		who = null
		at[0] = WorldOrigin.to_scene(Jet.RUNWAY.tile, Vector3(house[0], house[1], house[2]))
		out = -Vector3(1.0, -0.4, 0.25).rotated(Vector3.UP, house[3]).normalized()
		along = out.slide(Vector3.UP).normalized()
	_hold = func() -> void:
		var q := g.traffic.copy_of(who) if who else []
		if q and not g.traffic.bodies.taken.has(who):
			at[0] = g.traffic.pose(q).origin
		var p: Vector3 = at[0] + Vector3(0, 0.6, 0)
		var far: float = maxf(how.shoot - 110.0 * at[1] / 120.0, 120.0)
		g.car.global_transform = Transform3D(Basis.looking_at(-out), p + out * far) * Transform3D(Basis(), -Jet.NOSE)
		g.car.linear_velocity = -out * 110.0
		g.car.angular_velocity = Vector3.ZERO
		g.car.hit = 0.0
		g.jet.gun.trigger = at[1] > 0 and at[1] < how.get("for", 1.0) * 120
		at[1] += int(at[1] > 0)
	for i in 30 if who else 200:
		await get_tree().physics_frame
	g._moving = true
	await g.world.load_now(float(Game.option("reach", "1500")))
	g._moving = false
	var until := Time.get_ticks_msec() + 6000           # the walls there get their bodies by the clock, not by the test's fast time
	while Time.get_ticks_msec() < until:
		await get_tree().physics_frame
	at[1] = 1
	var eye: Camera3D = null
	if how.has("near"):
		eye = Camera3D.new()
		add_child(eye)
		var side := along.cross(Vector3.UP).normalized()
		eye.global_position = at[0] + side * how.near * 0.5 + along * how.near * 0.86 + Vector3(0, 2.2, 0)
		eye.look_at(at[0] + Vector3(0, 1.5, 0))
		eye.fov = 55.0
		eye.make_current()
		Settings._cfg.set_value("display", "minimap", 0)        # not saved
		g.jet.hud._view.hide()
	var quiet: float = how.get("for", 1.0) + how.get("after", 0.0) - 1.0
	while at[1] < quiet * 120:
		await get_tree().physics_frame
	get_viewport().disable_3d = false
	RenderingServer.render_loop_enabled = true
	while at[1] < (quiet + 1.0) * 120:
		await RenderingServer.frame_post_draw
		for w in g.traffic.bodies.wrecks:
			if eye and w.burnt:                             # where it came down
				eye.global_position = w.now.origin + Vector3(0.75, 0.0, 0.55).normalized() * how.near + Vector3(0, 2.0, 0)
				eye.look_at(w.now.origin + Vector3(0, 1.0, 0))
				break
		if eye and who == null and g.jet.gun.aim.is_finite():      # down the line on which the rounds come: nothing hides it
			if at.size() == 2:
				at.append(g.jet.gun.aim)
			eye.global_position = at[2] + out.rotated(Vector3.UP, 0.25) * how.near
			eye.look_at(at[2])
		print("  small picture at %d ms, %.2f s" % [Time.get_ticks_msec(), at[1] / 120.0])
	print("  fired %d, %s, %s" % [g.jet.gun.fired, g.jet.gun.hits, g.explosions.stats])
	for w in g.traffic.bodies.wrecks:
		print("  wreck %s at %s, %.1f m/s, burnt %s, hangs %s" % [TrafficKinds.ALL[w.agent.kind].name, w.now.origin, w.body.linear_velocity.length(), w.burnt, w.hangs])
	return eye


func _jump(place: Dictionary) -> void:
	var done := [false]
	g.ready_to_drive.connect(func() -> void: done[0] = true, CONNECT_ONE_SHOT)
	g.jump_to(place)
	while not done[0]:
		await get_tree().process_frame
