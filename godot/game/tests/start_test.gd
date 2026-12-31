extends Node
## The start as the player sees it: loading screen, menu over the car, a place chosen, driving. With pictures.
##   xvfb-run godot --path godot/game res://tests/start_test.tscn -- --packages=<f> --out=/tmp/shots

var bad := 0
var g: Game


func _ok(what: String, ok: bool) -> void:
	printerr("%5.1f s  %s%s" % [Time.get_ticks_msec() / 1000.0, "ok   " if ok else "FAIL ", what])
	bad += 0 if ok else 1


func _shot(name: String) -> void:
	if DisplayServer.get_name() == "headless":
		return
	await RenderingServer.frame_post_draw
	get_window().get_texture().get_image().save_png("%s/start_%s.png" % [Game.option("out", "/tmp/shots"), name])


func _ready() -> void:
	get_window().size = Vector2i(1600, 900)
	_run.call_deferred()


func _run() -> void:
	var before := Settings.last_place
	Settings.last_place = ""
	# as when the game starts by itself: it is the current scene before its _ready, which asks for that
	get_tree().current_scene = null
	get_tree().change_scene_to_file("res://scenes/main.tscn")
	while not get_tree().current_scene is Game:
		await get_tree().process_frame
	g = get_tree().current_scene
	_ok("the loading screen is there at once", g.loading.visible)
	await get_tree().process_frame
	await _shot("0_first")
	var low := 1.0
	var high := 0.0
	var shot := false
	while not g.menu.visible:
		await get_tree().process_frame
		if Game.option("log") != "":
			printerr("%.2f s frame %d, progress %.2f, queue %d, reading %d, running %d" % [Time.get_ticks_msec() / 1000.0, Engine.get_process_frames(), g.world.progress(), g.world._queue.size(), g.world._reading.size(), g.world._running])
		if g.loading._world:
			low = minf(low, g.world.progress())
			high = maxf(high, g.world.progress())
			if high > 0.45 and not shot:
				shot = true
				await _shot("1_loading")
	_ok("the progress goes up (%.2f to %.2f)" % [low, high], low < 0.3 and high > 0.7)
	_ok("the menu at the start, HUD hidden", g.menu.at_start and g.menu._go.text == "Parti")
	if Game.option("quick") != "":
		get_tree().quit()
		return
	get_viewport().disable_3d = true              # without a graphics card a frame takes a second
	await g.world.load_now(1e9)
	get_viewport().disable_3d = false
	await get_tree().create_timer(0.8).timeout
	_ok("the loading screen is gone", not g.loading.visible)
	_ok("the car stands still", g.car.freeze and not g.hud.visible)
	await _shot("2_menu")
	for p: String in g.menu._pages:
		get_viewport().disable_3d = true
		g.menu._show_page(p)
		for i in 3:
			await get_tree().process_frame
		get_viewport().disable_3d = false
		await _shot("3_" + p)
	g.menu.back()
	g.menu.back()
	_ok("there is nothing to go back to at the start", g.menu.visible)
	var places := g.menu._spawns.get_children()
	places[0].pressed.emit()
	_ok("a place: the menu closes, the loading screen opens", not g.menu.visible and g.loading.visible)
	await g.ready_to_drive
	await get_tree().create_timer(0.8).timeout
	_ok("driving there: " + places[0].text, not g.car.freeze and g.hud.visible and not g.loading.visible)
	_ok("the place is remembered", GameMenu.pretty(Settings.last_place) == places[0].text)
	await _shot("4_drive")
	if Driving.get_option("traffic") > 0:
		for i in 600:
			if g.traffic.stats.cars > 0:
				break
			await get_tree().create_timer(0.05).timeout
		_ok("traffic: %d cars" % g.traffic.stats.cars, g.traffic.stats.cars > 0)
	Settings.remember_place(before)
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)
