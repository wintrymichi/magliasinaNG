extends Node
## Pictures of the boats on the lake.
##   --set=quality:3 is Ultra; --fps=12 measures instead of drawing (see _speed)
##   xvfb-run godot --fixed-fps 30 --path godot/game res://tests/boat_look.tscn -- --packages=<f> --spawn=agno --out=/tmp/shots \
##       --list="run,classica,secs=7;turn,offshore,secs=9/wheel=0.7/side=6" [--hour=19] [--size=1280x720] [--set=reflections:1]
## Each: name, boat, then joined by "/": secs (driven before the picture), gas, wheel (in the last 3 s), mode (view), side and up and
## back (m, a free camera beside the boat that looks at it), yaw (added to the mooring's), out (m off the mooring to begin with).

var g: Game


func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var size := Game.option("size", "1280x720").split("x")
	get_window().size = Vector2i(320, 180)
	get_viewport().disable_3d = true
	for o in Game.option("set", "aa:1/ao:0/reflections:1/bounce:0/shadows:1/clouds:1/grass:0/woods:1/view:1/detail:0/exposure:0/film:0/glow:0").split("/", false):
		Graphics.set_option(o.get_slice(":", 0), int(o.get_slice(":", 1)), false)
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	get_viewport().disable_3d = true
	if Game.option("hour") != "":
		g.daylight.hour = float(Game.option("hour"))
	var list := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--list="):
			list = a.substr(7)
	var cam := Camera3D.new()
	cam.fov = 50.0
	add_child(cam)
	for item in list.split(";"):
		var v := item.split(",")
		var how := {}
		if v.size() > 2:
			for o in v[2].split("/"):
				how[o.get_slice("=", 0)] = float(o.get_slice("=", 1))
		get_viewport().disable_3d = true
		get_window().size = Vector2i(320, 180)
		for s in Garage.specs():
			if s.name == BoatKind.named(v[1]).title:
				await g.use_car(s, s.paint)
		var b: Boat = g.ride
		while g._moving:
			await get_tree().process_frame
		if how.has("yaw") or how.has("out"):
			var place := b.home()
			place.yaw += how.get("yaw", 0.0)
			place.p += Basis(Vector3.UP, place.yaw) * Vector3(0, 0, -how.get("out", 0.0))
			g.jump_to(place)
			while g._moving or g.car.freeze:
				await get_tree().process_frame
		b.physics.gas = how.get("gas", 1.0)
		b.physics.wheel = 0.0
		g.camera.mode = int(how.get("mode", 0.0))
		if Game.option("fps") != "":
			await _speed(b, size)
			continue
		var began := Engine.get_physics_frames()
		var left := 1
		while left > 0:
			left = int(how.get("secs", 6.0) * 120) - (Engine.get_physics_frames() - began)
			b.physics.wheel = how.get("wheel", 0.0) if left < 360 else 0.0
			get_viewport().disable_3d = left > 180      # the drops move only where a picture is drawn
			await get_tree().process_frame
		print("draws ", v[0], " at ", Time.get_ticks_msec() / 1000)
		var t := g.car.global_transform
		if how.has("side") or how.has("back"):
			cam.global_position = t * Vector3(how.get("side", 0.0), 0, how.get("back", 0.0))
			cam.global_position.y = b.level + how.get("up", 1.8)
			cam.look_at(t * Vector3(0, 0.3, how.get("aim", 0.0)))
			cam.make_current()
		else:
			g.camera.make_current()
		g.process_mode = Node.PROCESS_MODE_DISABLED       # the same moment in each of the last pictures
		get_viewport().disable_3d = false
		get_window().size = Vector2i(int(size[0]), int(size[1]))
		for i in int(Game.option("frames", "3")):
			await RenderingServer.frame_post_draw
		get_window().get_texture().get_image().save_png("%s/boat_%s.png" % [Game.option("out", "/tmp/shots"), v[0]])
		print("boat_%s: %.0f km/h at %d s" % [v[0], b.physics.speed * 3.6, Time.get_ticks_msec() / 1000])
		g.process_mode = Node.PROCESS_MODE_INHERIT
	get_tree().quit()


## --fps=<seconds>, without --fixed-fps and vertical sync: how fast the game is with a boat at rest, the same view with the flat lake
## again, and in a wide circle at full gas.
func _speed(b: Boat, size: PackedStringArray) -> void:
	get_viewport().disable_3d = false
	get_window().size = Vector2i(int(size[0]), int(size[1]))
	g.camera.make_current()
	b.physics.gas = 0.0
	await get_tree().create_timer(5.0).timeout
	for what: String in ["at rest", "at rest, flat lake", "full gas"]:
		if what == "full gas":
			b.physics.gas = 1.0
			for i in 50:
				_steer(b)
				await get_tree().create_timer(0.1).timeout
		b.waves.off = what.ends_with("flat lake")
		await get_tree().create_timer(0.5).timeout
		var slowest := INF
		var times := PackedFloat32Array()
		var end := Time.get_ticks_msec() + int(float(Game.option("fps")) * 1000)
		var last := Time.get_ticks_usec()
		while Time.get_ticks_msec() < end:
			await get_tree().process_frame
			slowest = minf(slowest, b.physics.speed)
			_steer(b)
			var now := Time.get_ticks_usec()
			times.append((now - last) / 1000.0)
			last = now
		times.sort()
		var sum := 0.0
		for x in times:
			sum += x
		var bad := times.slice(int(times.size() * 0.99))
		var slow := 0.0
		for x in bad:
			slow += x
		print("fps %s, %s: %.1f mean, %.1f slowest 1 %%, longest %.1f ms, %.0f km/h (never under %.0f), %d draws, %.1f GB" % [b.kind.id, what, 1000.0 * times.size() / sum, 1000.0 * bad.size() / slow,
				times[-1], b.physics.speed * 3.6, slowest * 3.6, Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME), Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1e9])


var _hard := 0.0                       # a hard turn goes on to the same side until the way is free


## In a wide circle, and hard to the side with more water where the lake ends.
func _steer(b: Boat) -> void:
	if b.physics.gas <= 0.0:
		return
	var need := maxf(b.physics.speed * 5.0, 40.0)
	if _free(b, 0.0, need) >= need:
		_hard = 0.0
	elif _hard == 0.0:
		_hard = 1.0 if _free(b, -0.7, 300.0) + _free(b, -1.4, 300.0) > _free(b, 0.7, 300.0) + _free(b, 1.4, 300.0) else -1.0
	b.physics.wheel = _hard if _hard != 0.0 else 0.25


## Metres of water more than 1.8 m deep from the boat, turned by `yaw` from its bow.
func _free(b: Boat, yaw: float, most: float) -> float:
	var f := Basis(Vector3.UP, yaw) * (-g.car.global_basis.z * Vector3(1, 0, 1)).normalized()
	var d := 0.0
	while d < most:
		d += 8.0
		var p := g.car.global_position + f * d
		if is_nan(b.lake.level_at(p)) or is_nan(g.world.height_at(p)) or b.lake.depth_at(p) < 1.8:
			return d
	return most
