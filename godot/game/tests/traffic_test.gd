extends Node
## The traffic in the game with the map: how it stands on the roads, what a hit does, pictures.
##   godot --headless --fixed-fps 60 --path godot/game res://tests/traffic_test.tscn -- --packages=<f> [--at=<x,y in BeamNG metres>: the customs at Ponte Tresa] [--yaw=deg]
##       [--seconds=20] [--hit=1]
## With xvfb-run and --out=<folder> pictures: [--hour=17.5] [--up=metres above the road] [--side=metres to the right] [--size=960x540] [--near=metres of map] [--views=0: only the one of the hit]
##       [--kinds=7,8,9,10: only police and buses drive (TrafficKinds.ALL)]
##       [--eye=x,y,z;... --to=x,y,z;...: pictures from there, BeamNG metres]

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
	for k in Game.option("kinds").split(",", false):
		TrafficKinds.only.append(int(k))
	add_child(g)
	g.traffic.on = true                               # other tests drive on an empty road (Game._ready)
	g.daylight.hour = float(Game.option("hour", "17.5"))
	await g.ready_to_drive
	var at := Game.option("at", "-690,-2700").split(",")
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
	_check(g.traffic.stats.cars > (50 if g.daylight.hour < 20.0 else 10), "%d cars" % g.traffic.stats.cars)
	var lifts := g.traffic.near.map(func(q: Array) -> float: return absf(q[0].lift))
	_check(lifts.is_empty() or lifts.max() < 0.6, "the road is where the file says: at most %.2f m off" % (0.0 if lifts.is_empty() else lifts.max()))
	_feet()
	if draws and Game.option("views") != "0":
		await _pictures()
	if Game.option("hit") != "":
		await _hits()
	printerr("FAILED: %d" % fails if fails else "all passed", " at ", Time.get_ticks_msec())
	get_tree().quit(1 if fails else 0)


## The poles of the traffic lights near by stand on what is there (light_feet.py measured it on the map).
func _feet() -> void:
	var at := g.traffic.sim.net.poles
	var o := g.traffic.to_map(Vector3.ZERO)
	var worst := 0.0
	var n := 0
	for i in range(0, at.size(), TrafficNet.POLE):
		var p := Vector3(at[i + 1], at[i + 2], at[i + 3]) - o
		if p.distance_to(g.car.global_position) < 90.0:
			var h := g.get_world_3d().direct_space_state.intersect_ray(
					PhysicsRayQueryParameters3D.create(p + Vector3(0, 1.5, 0), p - Vector3(0, 1.5, 0), Car.GROUND))
			n += 1
			print("foot ", p + o, " ", "no ground" if h.is_empty() else "%.2f" % (p.y - h.position.y))
			worst = maxf(worst, 9.0 if h.is_empty() else absf(p.y - h.position.y))
	_check(worst < 0.1, "%d poles of traffic lights, at most %.2f m off the ground" % [n, worst])


func _pictures() -> void:
	await g.world.load_now(float(Game.option("near", "900")))
	get_viewport().disable_3d = false
	RenderingServer.render_loop_enabled = true
	g.daylight.env.background_mode = Environment.BG_SKY
	g.set_process(false)
	g.hud.visible = false
	if Game.option("eye") != "":
		g.body.visible = false
		g.car.visible = false
		for n: Node3D in g.find_children("*", "CarShade", true, false):
			n.visible = false                          # the dark under the car that is not drawn
		var eyes := Game.option("eye").split(";")
		for k in eyes.size():
			var ends := [eyes[k], Game.option("to").split(";")[k]].map(func(t: String) -> Vector3:
				var q := t.split_floats(",")
				return WorldOrigin.to_scene(Vector2i.ZERO) + Vector3(q[0] + 7230.0, q[2], -(q[1] + 4731.0)))
			g.camera.look_at_from_position(ends[0], ends[1])
			for i in 4 if k else 30:                  # DrawAhead holds small things before the camera for the first 20 pictures
				await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s/%s_%d.png" % [Game.option("out"), Game.option("tag", "traffic"), k])
		g.set_process(true)
		return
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
		var last := Time.get_ticks_usec()
		var gap_ms := 0.0
		var gap_at := 0
		for i in 90:
			await get_tree().physics_frame
			var now := Time.get_ticks_usec()
			if i > 0 and (now - last) / 1000.0 > gap_ms:
				gap_ms = (now - last) / 1000.0
				gap_at = i
			last = now
			for w: TrafficBodies.Wreck in g.traffic.bodies.wrecks:
				if w.agent == a:
					wreck = w
			hit = maxf(hit, g.car.hit)
			if wreck and i == 45:
				print("  after %d ticks: car %.1f m/s, the other %.1f m/s (%.0f kg), pushed %.1f, wrecks %d" % [i, g.car.speed,
						wreck.body.linear_velocity.length(), wreck.body.mass, wreck.pushed, g.traffic.bodies.wrecks.size()])
		print("  the longest step %.1f ms, step %d" % [gap_ms, gap_at])
		if wreck == null and soft in [1, 2, 3]:
			continue
		_check(wreck != null, "%.1f m/s: a body of the physics, change of the player's speed %.1f m/s" % [speed, hit])
		if wreck == null:
			continue
		if speed > 10.0:
			_check(g.car.speed < 13.0 and wreck.pushed > 1.0, "both feel it")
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
