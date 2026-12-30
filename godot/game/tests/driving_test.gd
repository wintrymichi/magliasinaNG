extends Node
## The keys and the saved choices of the driving (autoload Driving) in the whole game; with --out= a picture of the
## display. Needs a display and a zone:
##   xvfb-run godot --fixed-fps 60 --path godot/game res://tests/driving_test.tscn -- --packages=<folder> [--out=<png>]

var bad := 0
var g: Game


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _send(e: InputEvent, s := 0.25) -> void:
	Input.parse_input_event(e)
	await get_tree().create_timer(s).timeout


func _key(k: Key, down := true, s := 0.25) -> void:
	var e := InputEventKey.new()
	e.physical_keycode = k
	e.pressed = down
	await _send(e, s)


func _tap(k: Key) -> void:
	await _key(k, true, 0.1)
	await _key(k, false)


func _button(b: int, down: bool) -> void:
	var e := InputEventJoypadButton.new()
	e.button_index = b as JoyButton
	e.pressed = down
	await _send(e)


func _shot(add: String) -> void:
	if Game.option("out") == "":
		return
	RenderingServer.render_loop_enabled = true
	for i in 4:
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(Game.option("out").replace(".png", add + ".png"))
	RenderingServer.render_loop_enabled = false


func _ready() -> void:
	var kept := FileAccess.get_file_as_bytes(Driving.FILE)
	for k: String in Driving.OPTIONS:
		Driving.set_option(k, Driving.OPTIONS[k][2])
	g = load("res://scenes/main.tscn").instantiate()
	add_child(g)
	await g.ready_to_drive
	RenderingServer.render_loop_enabled = false      # only the pictures are drawn; needs --fixed-fps
	var car := g.car
	var e := func() -> CarEngine: return g.car.engine
	await get_tree().create_timer(1.0).timeout
	_ok("automatic, all aids at first", e.call().automatic and car.assists and not car.drift)
	await _tap(KEY_G)
	_ok("G: sequential", Driving.get_option("gearbox") == Driving.SEQUENTIAL and not e.call().automatic)
	await _tap(KEY_E)
	_ok("E: second", e.call().gear == 2)
	await _tap(KEY_3)
	_ok("the lever's keys do nothing now", e.call().gear == 2)
	await _tap(KEY_G)
	await _tap(KEY_1)
	_ok("lever, own clutch not needed: first", e.call().gear == 1)
	await _tap(KEY_9)
	_ok("reverse", e.call().gear == -1)
	await _tap(KEY_0)
	_ok("neutral", e.call().gear == 0)
	Driving.set_option("clutch", 1)
	await _tap(KEY_1)
	_ok("no gear without the clutch, and the player is told", e.call().gear == 0 and "frizione" in g.hud._msg.text)
	await _key(KEY_X)
	await _tap(KEY_1)
	_ok("with the clutch it goes in", e.call().gear == 1)
	await _key(KEY_X, false, 2.0)
	_ok("clutch up without gas: stalled", e.call().stalled)
	await _shot("_off")
	await _key(KEY_X, true, 1.5)
	_ok("clutch down: runs again", not e.call().stalled and e.call().rpm > 600.0)
	var had: Array = Controls.codes("gear_2")
	InputMap.action_add_event("gear_2", Controls.from_code("b:20"))
	await _button(20, true)
	_ok("a wheel's lever: second", e.call().gear == 2)
	await _button(20, false)
	_ok("lever out: neutral", e.call().gear == 0)
	Controls._set_events("gear_2", had)
	await _key(KEY_X, false)
	await _tap(KEY_T)
	_ok("T: the three aids off, the steering help stays", not car.abs_aid and not car.traction_aid and not car.stability_aid and car.steer_aid)
	Driving.set_option("abs", 1)
	_ok("one alone", car.abs_aid and not car.traction_aid)
	await _tap(KEY_F)
	_ok("F: drift", car.drift and car.engine.eager)
	g.next_car()
	await get_tree().process_frame
	_ok("another car keeps the choices", car.drift and car.engine.eager and car.engine.own_clutch and not car.engine.automatic)
	await _shot("")
	if kept:
		FileAccess.open(Driving.FILE, FileAccess.WRITE).store_buffer(kept)
	else:
		DirAccess.remove_absolute(ProjectSettings.globalize_path(Driving.FILE))
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)
