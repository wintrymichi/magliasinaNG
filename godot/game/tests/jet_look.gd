extends Node
## Pictures of the fighter in the game.
##   xvfb-run godot --fixed-fps 30 --path godot/game res://tests/jet_look.tscn -- --packages=<f> --spawn=agno --out=/tmp/shots \
##       --list="runway;air,300,130;seat,300,130,mode=2;turn,400,150,bank=0.9/burner=1;crash,200,130,crash=1;menu" [--hour=19] [--frames=10]
## Each: name, m over the runway, m/s, then what is done, joined by "/": mode (view), bank, pull, burner, smoke, gear, back (m before
## the runway), secs (flown before the picture), crash (secs after it), turn (of the camera on the runway).

var g: Game


func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var size := Game.option("size", "1280x720").split("x")
	get_window().size = Vector2i(int(size[0]), int(size[1]))
	get_viewport().disable_3d = true
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	# nothing is drawn until the last pictures: the software renderer needs seconds for each
	RenderingServer.render_loop_enabled = false
	if Game.option("hour") != "":
		g.daylight.hour = float(Game.option("hour"))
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
		await g.world.load_now(float(Game.option("reach", "2000")))
		if how.has("crash"):
			g.jet.crash("Hai toccato terra.")
			for i in int(how.crash * 120):
				await get_tree().physics_frame
		if v[0].begins_with("menu"):
			g.menu.open(true)
			if v[0] == "menu_cars":
				g.menu._show_page("cars")
			g._turn = how.get("turn", 0.7)
		get_viewport().disable_3d = false
		RenderingServer.render_loop_enabled = true
		for i in int(Game.option("frames", "5")):
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_window().get_texture().get_image().save_png("%s/jet_%s.png" % [Game.option("out", "/tmp/shots"), v[0]])
		print("jet_%s: %d km/h, %d m over the ground" % [v[0], f.speed * 3.6, g.jet.above])
	get_tree().quit()


func _jump(place: Dictionary) -> void:
	var done := [false]
	g.ready_to_drive.connect(func() -> void: done[0] = true, CONNECT_ONE_SHOT)
	g.jump_to(place)
	while not done[0]:
		await get_tree().process_frame
