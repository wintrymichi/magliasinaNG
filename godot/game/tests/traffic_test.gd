extends Node
## The traffic in the game with the map: how it stands on the roads, what a hit does, pictures.
##   godot --headless --fixed-fps 60 --path godot/game res://tests/traffic_test.tscn -- --traffic=1 --packages=<f> --at=<x,y in BeamNG metres> [--yaw=deg]
##       [--seconds=20] [--hit=1]
## --first=1, with xvfb-run, --size=160x90 and MESA_SHADER_CACHE_DISABLE=1: how long the first cars and the first hit hold the picture;
## with --cold=1 without Traffic.draw_ahead.
## With xvfb-run and --out=<folder> pictures: [--hour=17.5] [--up=metres above the road] [--side=metres to the right] [--size=960x540] [--near=metres of map] [--views=0: only the one of the hit]

var g: Game
var fails := 0


func _ready() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	fails += 0 if ok else 1
	print("ok   " if ok else "FAIL ", what)


func _run() -> void:
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	Driving._cfg.set_value("driving", "traffic", int(Game.option("amount", "3")))
	add_child(g)
	g.daylight.hour = float(Game.option("hour", "17.5"))
	await g.ready_to_drive
	var at := Game.option("at", "-2350,-1650").split(",")
	var x := float(at[0]) + 7230.0
	var y := float(at[1]) + 4731.0
	var tile := Vector2i(floori(x / 384.0), floori(y / 384.0))
	var draws := Game.option("out") != ""
	if draws:
		var px := Game.option("size", "960x540").split("x")
		get_window().size = Vector2i(int(px[0]), int(px[1]))
	g.daylight.env.background_mode = Environment.BG_COLOR
	get_viewport().disable_3d = true
	RenderingServer.render_loop_enabled = false       # nothing to see yet; needs --fixed-fps
	g.jump_to({"name": "test", "tile": tile, "p": Vector3(x - tile.x * 384.0, float(Game.option("high", "290")), -(y - tile.y * 384.0)),
			"yaw": deg_to_rad(float(Game.option("yaw", "0")))})
	await g.ready_to_drive
	for i in 60 * int(Game.option("seconds", "20")):
		await get_tree().process_frame
	print("car at ", g.car.global_position, " ", g.traffic.stats, " near ", g.traffic.near.size())
	_check(g.traffic.stats.cars > 50, "%d cars" % g.traffic.stats.cars)
	var lifts := g.traffic.near.map(func(q: Array) -> float: return absf(q[0].lift))
	_check(lifts.is_empty() or lifts.max() < 0.6, "the road is where the file says: at most %.2f m off" % (0.0 if lifts.is_empty() else lifts.max()))
	if Game.option("first") != "":
		await _first()
	if draws and Game.option("views") != "0":
		await _pictures()
	if Game.option("hit") != "":
		await _hits()
	printerr("FAILED: %d" % fails if fails else "all passed", " at ", Time.get_ticks_msec())
	get_tree().quit(1 if fails else 0)


func _first() -> void:
	var t := g.traffic
	if Game.option("cold") != "":
		t._ahead = 0
		t._dent.free()
		t._dent = null
		for k: int in t._nodes:
			t._nodes[k].multimesh.visible_instance_count = 0
	else:
		_check(t._ahead == Traffic.AHEAD and t._nodes.size() == 26, "all is ready to be drawn ahead")
	t.on = false                                      # the road stays as it is, only the test shows cars
	t.set_process(false)
	for k: int in t._nodes:
		t._nodes[k].multimesh.visible_instance_count = 1 if Game.option("cold") == "" else 0
	get_window().size = Vector2i(160, 90)
	get_viewport().disable_3d = false
	RenderingServer.render_loop_enabled = true
	var first := await _longest(Traffic.AHEAD)
	var usual := await _longest(8)
	var seen := PackedStringArray()
	var worst := 0.0
	for k: int in [0, 1, 2, 5, 24, 28, -1, -2]:
		t._nodes[k].multimesh.visible_instance_count = 1
		var ms := await _longest(3)
		worst = maxf(worst, ms)
		seen.append("%d: %.0f" % [k, ms])
	var one := MultiMeshInstance3D.new()
	one.multimesh = TrafficBodies.one_of(TrafficModels.dented(1, [[Vector3(0, 0.6, 1.8), Vector3(0, 0, -0.2)]]), 1.0, 0.0)
	add_child(one)
	one.global_transform = g.camera.global_transform * Transform3D(Basis(), Vector3(0, 0, -6))
	var dent := await _longest(3)
	print("pictures (ms): the longest of the first %.0f, usual %.0f, when a kind comes %s, with the dented one %.0f" % [first, usual, ", ".join(seen), dent])


## The longest of the next pictures, ms.
func _longest(n: int) -> float:
	var t := Time.get_ticks_usec()
	var out := 0.0
	for i in n:
		await RenderingServer.frame_post_draw
		out = maxf(out, (Time.get_ticks_usec() - t) / 1000.0)
		t = Time.get_ticks_usec()
	return out


func _pictures() -> void:
	await g.world.load_now(float(Game.option("near", "900")))
	get_viewport().disable_3d = false
	RenderingServer.render_loop_enabled = true
	g.daylight.env.background_mode = Environment.BG_SKY
	g.set_process(false)
	g.hud.visible = false
	# from beside the car that is nearest, along its lane: forwards, back
	var at := g.car.global_transform
	if g.traffic.near:
		at = g.traffic.pose(g.traffic.near[0])
	var up := float(Game.option("up", "2.6"))
	var side := float(Game.option("side", "2.4"))
	g.body.visible = false
	for k in 2:
		var fwd := -at.basis.z * (1 if k == 0 else -1)
		var p := at.origin - fwd * 7.0 + at.basis.x * side + Vector3(0, up, 0)
		g.camera.look_at_from_position(p, p + fwd * 30.0 - at.basis.x * side - Vector3(0, up * 0.75, 0))
		for i in 3:
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s_%d.png" % [Game.option("out"), Game.option("tag", "traffic"), k])
	g.set_process(true)


## Into the back of the nearest car: hard, then softly.
func _hits() -> void:
	var soft := 0                                      # tries: the car may just drive off
	for speed: float in [16.0, 1.6, 1.6, 1.6, 1.6]:
		if soft < 0:
			break
		soft += 1 if speed < 3.0 else 0
		var q := []
		for i in 1200:
			for n: Array in g.traffic.near:
				if n[0].long < 5.0 and (n[3] - n[1]).length() < 0.02 and n[0].v < 0.1:
					q = n
			if q:
				break
			await get_tree().process_frame
		if q.is_empty():
			_check(false, "no car stands near")
			return
		var a: TrafficAgent = q[0]
		var to := g.traffic.pose(q)
		var gap := 0.6 if speed < 3.0 else 1.2
		g.car.place(to * Vector3(0, 0.05, a.long / 2.0 + Car.LONG / 2.0 + gap), to.basis.get_euler().y)
		g.car.linear_velocity = -to.basis.z * speed
		for w in g.car.wheels:
			w.spin = speed / w.radius
		var before := g.traffic.bodies.wrecks.size()
		var wreck: TrafficBodies.Wreck = null
		var hit := 0.0
		for i in 90:
			await get_tree().physics_frame
			for w: TrafficBodies.Wreck in g.traffic.bodies.wrecks:
				if w.agent == a:
					wreck = w
			hit = maxf(hit, g.car.hit)
			if wreck and i == 45:
				print("  after %d ticks: car %.1f m/s, the other %.1f m/s (%.0f kg), pushed %.1f, wrecks %d" % [i, g.car.speed,
						wreck.body.linear_velocity.length(), wreck.body.mass, wreck.pushed, g.traffic.bodies.wrecks.size()])
		if wreck == null and soft in [1, 2, 3]:
			continue
		_check(wreck != null, "%.1f m/s: a body of the physics, change of the player's speed %.1f m/s" % [speed, hit])
		if wreck == null:
			continue
		if speed > 10.0:
			_check(g.car.speed < 13.0 and wreck.pushed > 3.0, "both feel it")
			var until := Time.get_ticks_msec() + 3000             # a worker bends it, by the clock
			while Time.get_ticks_msec() < until and wreck.skin.multimesh.mesh == TrafficModels.meshes[a.kind][0]:
				await get_tree().process_frame
			_check(not wreck.dents.is_empty() and wreck.skin.multimesh.mesh != TrafficModels.meshes[a.kind][0], "it has dents")
			_check(wreck.body.global_basis.y.y > 0.9, "it stands on its wheels")
			if Game.option("out") != "":
				get_viewport().disable_3d = false
				RenderingServer.render_loop_enabled = true
				var p := wreck.body.global_transform
				g.set_process(false)
				g.camera.look_at_from_position(p * Vector3(3.6, 2.0, 5.5), p * Vector3(0, 0.5, 1.0))
				for i in 3:
					await RenderingServer.frame_post_draw
				get_viewport().get_texture().get_image().save_png("%s/%s_hit.png" % [Game.option("out"), Game.option("tag", "traffic")])
				g.set_process(true)
		else:
			# the player backs off, and it drives on
			soft = -1
			g.car.place(g.car.global_position + to.basis.z * 6.0, to.basis.get_euler().y)
			var again := false
			for i in 60 * 12:
				await get_tree().process_frame
				if not wreck in g.traffic.bodies.wrecks:
					again = true
					break
			if not again:
				var off := g.traffic.to_map(wreck.now.origin) - g.traffic.sim.net.place(a.link, maxf(a.s - a.long / 2.0, 0.0), 0, 0)
				print("  still %.1f s, pushed %.2f, off its lane %s, others on it %d" % [wreck.still, wreck.pushed, off, g.traffic.sim.on.get(a.link, []).size()])
			_check(again and not a.gone, "after a light push it drives on")
