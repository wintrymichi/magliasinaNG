extends Node
## The video at the start: --mode=play (to its end), skip (a key in the middle), none (no file). Needs a renderer, and a
## video given with --intro=<file.ogv> (--intro=0 for none).
##   xvfb-run godot --path godot/game res://tests/intro_test.tscn -- --packages=<f> --intro=<v> --mode=play --out=/tmp/shots

var bad := 0


func _ok(what: String, ok: bool) -> void:
	printerr("%5.1f s  %s%s" % [Time.get_ticks_msec() / 1000.0, "ok   " if ok else "FAIL ", what])
	bad += 0 if ok else 1


func _shot(name: String) -> void:
	if DisplayServer.get_name() == "headless":
		return                               # no pictures, the order of things can be tested all the same
	await RenderingServer.frame_post_draw
	get_window().get_texture().get_image().save_png("%s/intro_%s.png" % [Game.option("out", "/tmp/shots"), name])


func _ready() -> void:
	if Game.option("size") == "":
		get_window().size = Vector2i(640, 360)  # small: without a graphics card the menu's 3D is slow
	_run.call_deferred()


func _run() -> void:
	var mode := Game.option("mode", "play")
	var before := Settings.last_place
	var g: Game = load("res://scenes/main.tscn").instantiate()
	get_tree().root.add_child(g)
	get_tree().current_scene = g
	if mode == "none":
		_ok("no video: the start as it was", g.intro == null and g.loading.visible)
	else:
		_ok("the ground stands until the video plays", g.intro != null and not g.intro._player.visible)
		while is_instance_valid(g.intro) and not g.intro._player.visible:
			await get_tree().process_frame
		var intro := g.intro
		var t0 := Time.get_ticks_msec()
		_ok("it plays, as large as the window", intro._player.is_playing()
				and is_equal_approx(intro._player.size.x, get_window().get_visible_rect().size.x))
		var slow := 0.0
		var shot := false
		while is_instance_valid(intro) and not intro.over:
			var t := Time.get_ticks_usec()
			await get_tree().process_frame
			slow = maxf(slow, (Time.get_ticks_usec() - t) / 1000.0)
			if Time.get_ticks_usec() - t > 60000:
				printerr("         %.0f ms at %.2f s of the video" % [(Time.get_ticks_usec() - t) / 1000.0, intro._player.stream_position if is_instance_valid(intro) else -1.0])
			if intro._player.stream_position > 1.5 and not shot:
				shot = true
				await _shot(mode + "_video")
				if mode == "skip":
					var e := InputEventKey.new()
					e.physical_keycode = KEY_SPACE
					e.pressed = true
					Input.parse_input_event(e)
			_ok("the menu waits", false) if g.menu.visible and not intro.over else null
		printerr("         video %.1f s, longest frame %.0f ms, loaded %.0f %%" % [(Time.get_ticks_msec() - t0) / 1000.0, slow,
				g.world.progress() * 100.0])
		var began_empty: bool = g.world.loaded.is_empty() and g.world._jobs.is_empty()
		_ok("a key ends it, or its end does", mode != "skip" or Time.get_ticks_msec() - t0 < 4000)
		if mode == "play":
			Engine.time_scale = 0.12         # the frames are slow here: not to miss the fade
			while is_instance_valid(intro) and intro._group.self_modulate.a > 0.6:
				await get_tree().process_frame
			await _shot("play_fade")
			Engine.time_scale = 1.0
			if g.loading.visible:            # not loaded yet: the sheet on which the video ended, then the place
				_ok("all Ticino is under the video", g.loading._place.text == "Ticino" and g.loading._map.metres_px > 20.0)
				while is_instance_valid(intro):
					await get_tree().process_frame
				await _shot("play_sheet")
				await get_tree().create_timer(1.6).timeout
				if g.loading.visible:
					_ok("then the place", g.loading._place.text != "Ticino")
					await _shot("play_place")
		_ok("the map loads only after it", began_empty and g.world.is_processing())
	while not g.menu.visible:
		await get_tree().process_frame
	_ok("the menu comes", g.menu.at_start)
	await get_tree().create_timer(1.0).timeout
	_ok("nothing covers it", not g.loading.visible and not is_instance_valid(g.intro) and not get_window().disable_3d)
	await _shot(mode + "_after")
	Settings.remember_place(before)
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)
