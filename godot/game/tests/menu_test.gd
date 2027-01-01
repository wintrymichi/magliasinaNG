extends Node
## The controls: defaults, a new key, a key taken from another action, saving; and a picture of the menu.

var bad := 0


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _key(k: Key) -> InputEventKey:
	var e := InputEventKey.new()
	e.physical_keycode = k
	e.pressed = true
	return e


func _press(e: InputEvent) -> void:
	Input.parse_input_event(e)
	for i in 3:
		await get_tree().process_frame


func _ready() -> void:
	Controls.restore_defaults()
	await _press(_key(KEY_W))
	_ok("W is the gas", Input.get_action_strength("gas") == 1.0)
	var up := _key(KEY_W)
	up.pressed = false
	await _press(up)
	var stick := InputEventJoypadMotion.new()
	stick.axis = JOY_AXIS_LEFT_X
	stick.axis_value = -0.5
	await _press(stick)
	_ok("half a stick steers in part", Input.get_action_strength("left") > 0.3 and Input.get_action_strength("left") < 0.7
			and Input.get_action_strength("right") == 0.0)
	stick.axis_value = 0.0
	await _press(stick)
	var g: Game = load("res://scenes/main.tscn").instantiate()
	add_child(g)
	await g.ready_to_drive
	await _press(_key(KEY_ESCAPE))
	_ok("Esc opens the menu", g.menu.visible)
	g.menu._wait("handbrake")
	await _press(_key(KEY_E))
	_ok("E is the handbrake now", "k:E" in Controls.codes("handbrake") and "b:0" in Controls.codes("handbrake"))
	_ok("the gearbox lost E", not "k:E" in Controls.codes("shift_up") and "b:10" in Controls.codes("shift_up"))
	var cfg := ConfigFile.new()
	_ok("it is saved", cfg.load(Controls.FILE) == OK and "k:E" in cfg.get_value("controls", "handbrake"))
	if DisplayServer.get_name() != "headless":
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(Game.option("out", "/tmp/shots") + "/menu.png")
	g.menu._wait("gas")
	await _press(_key(KEY_ESCAPE))
	_ok("Esc cancels a choice", g.menu.visible and "k:W" in Controls.codes("gas"))
	await _press(_key(KEY_ESCAPE))
	_ok("Esc closes the menu", not g.menu.visible)
	g.night_lights.set_on(false)
	await _press(_key(KEY_L))
	_ok("no high beam by day", not g.night_lights.high)
	g.night_lights.set_on(true)
	await _press(_key(KEY_L))
	_ok("L is the high beam", g.night_lights.high and g.night_lights._head.spot_range > 100.0 and g.hud.high_beam)
	await _press(_key(KEY_L))
	_ok("and the low beam again", not g.night_lights.high and g.night_lights._head.spot_range < 100.0 and not g.hud.high_beam)
	_ok("a stick counts once each time it is pushed out", [0.2, 0.8, 0.6, 0.9, 0.1, 0.9].map(g._stick) == [false, true, false, false, false, true])
	var owner_of := {}
	for a: String in Controls.ACTIONS:
		for c: String in Controls.ACTIONS[a][1]:
			for b: String in owner_of.get(c, []):
				if Controls._same_time(a, b):
					_ok("%s and %s have both %s" % [a, b, c], false)
			owner_of[c] = owner_of.get(c, []) + [a]
	await _press(_key(KEY_ESCAPE))
	g.menu._show_page("places")
	await _press(_key(KEY_ESCAPE))
	_ok("Esc on a page goes back to the entries", g.menu.visible and g.menu._page == "")
	g.menu._filter("nessuno si chiama così")
	_ok("a place that is not there says so", g.menu._none.visible)
	g.menu._filter("màgliaso")
	_ok("the search finds a place without minding accents", not g.menu._none.visible)
	var credits := CreditsText.full()
	_ok("the credits have Godot's and the font's licence", "Permission is hereby granted" in credits
			and "SIL OPEN FONT LICENSE" in credits and "swisstopo" in credits)
	Controls.restore_defaults()
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)
