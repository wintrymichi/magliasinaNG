extends Node
## The view that the player moves, with the mouse and the right stick, in the game; with --out= a picture of each.
##   xvfb-run godot --fixed-fps 60 --path godot/game res://tests/look_around_test.tscn -- --packages=<folder> --spawn=magliaso [--out=<folder>]
## --jet=1: the fighter too (needs the zone of Agno). Not --headless: the mouse cannot be held there. With
## --rendering-method gl_compatibility before the --, a run without pictures takes one minute in place of ten.

const PAD := 9
var bad := 0
var g: Game


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame


func _mouse(by: Vector2) -> void:
	var e := InputEventMouseMotion.new()
	e.relative = by
	e.screen_relative = by
	Input.parse_input_event(e)
	await _frames(3)


func _axis(axis: int, v: float) -> void:
	var e := InputEventJoypadMotion.new()
	e.device = PAD
	e.axis = axis as JoyAxis
	e.axis_value = v
	Input.parse_input_event(e)
	await _frames(2)


func _tap(k: Key) -> void:
	for down: bool in [true, false]:
		var e := InputEventKey.new()
		e.physical_keycode = k
		e.pressed = down
		Input.parse_input_event(e)
		await _frames(3)


func _shot(name: String) -> void:
	if Game.option("out") == "":
		return
	RenderingServer.render_loop_enabled = true
	for i in 3:
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(Game.option("out") + "/look_" + name + ".png")
	RenderingServer.render_loop_enabled = false


## Where the camera stands, seen from the car: degrees to the right of its tail, and up.
func _side() -> Vector2:
	var d := g.body.global_transform.affine_inverse() * g.camera.global_position - Vector3(0, 1.15, 0)
	return Vector2(rad_to_deg(atan2(d.x, d.z)), rad_to_deg(atan2(d.y, Vector2(d.x, d.z).length())))


func _old_choices() -> void:
	var cfg := ConfigFile.new()
	for a: String in Controls.ACTIONS:
		if not a.begins_with("look_") or a == "look_back":
			cfg.set_value("controls", a, Controls.ACTIONS[a][1])
	cfg.set_value("controls", "high_beam", ["k:L", "a:3-"])
	cfg.set_value("controls", "next_car", ["k:V", "b:14"])
	cfg.save(Controls.FILE)
	Controls._ready()
	_ok("choices of an older version: the stick is the view's, the high beam has its button",
			Controls.codes("look_up") == ["a:3-"] and Controls.codes("high_beam") == ["k:L", "b:14"] and Controls.codes("next_car") == ["k:V"])
	cfg.set_value("controls", "assists", ["k:T", "b:14"])
	cfg.set_value("controls", "next_car", ["k:V"])
	cfg.save(Controls.FILE)
	Controls._ready()
	_ok("a button that the player gave away stays there", Controls.codes("high_beam") == ["k:L"] and Controls.codes("assists") == ["k:T", "b:14"])
	Controls.restore_defaults()


func _ready() -> void:
	var kept := FileAccess.get_file_as_bytes(Controls.FILE)
	_old_choices()
	g = load("res://scenes/main.tscn").instantiate()
	add_child(g)
	await g.ready_to_drive
	RenderingServer.render_loop_enabled = false
	Controls.pads = [PAD]
	var cam := g.camera
	await _frames(90)
	_ok("the game holds the mouse", Input.mouse_mode == Input.MOUSE_MODE_CAPTURED)
	var rest := _side()
	_ok("the view starts behind the car (%s)" % rest, absf(rest.x) < 8.0)
	await _mouse(Vector2(500, 0))
	var side := _side()
	_ok("mouse to the right: the view turns right, the camera goes to the car's left (%s)" % side, side.x < -40.0 and absf(side.y - rest.y) < 12.0)
	await _shot("mouse_right")
	await _frames(240)
	_ok("standing, the view stays", absf(_side().x - side.x) < 2.0)
	await _mouse(Vector2(0, 5000))
	_ok("mouse down: over the car, not past it (%s)" % _side(), _side().y > 65.0 and _side().y < 85.0)
	await _shot("above")
	await _mouse(Vector2(0, -5000))
	var low := _side()
	_ok("mouse up: low behind it, above the ground (%s)" % low, low.y < 3.0 and cam.global_position.y > g.body.global_position.y)
	await _mouse(Vector2(0, 200))
	_ok("and the way back is free at once", _side().y > low.y + 15.0)
	await _tap(KEY_ESCAPE)
	var kept_look := cam.look
	_ok("the menu has the pointer", g.menu.visible and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE)
	await _mouse(Vector2(300, 0))
	await _axis(JOY_AXIS_RIGHT_X, 1.0)
	await _axis(JOY_AXIS_RIGHT_X, 0.0)
	_ok("in the menu nothing turns the view", cam.look == kept_look)
	await _tap(KEY_ESCAPE)
	_ok("the game has the mouse again", not g.menu.visible and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED and cam.look == kept_look)
	await _tap(KEY_C)
	_ok("another view starts straight on", cam.mode == 1 and cam.look == Vector2.ZERO)
	await _tap(KEY_C)
	await _axis(JOY_AXIS_RIGHT_X, 0.1)
	await _frames(30)
	_ok("a worn stick does nothing", cam.look == Vector2.ZERO)
	await _axis(JOY_AXIS_RIGHT_X, 1.0)
	await _frames(25)
	await _axis(JOY_AXIS_RIGHT_X, 0.0)
	var to_right := (g.body.global_basis.inverse() * -cam.global_basis.z).x
	_ok("stick to the right, inside: the driver looks right (%.2f)" % to_right, to_right > 0.6)
	await _shot("driver_right")
	await _axis(JOY_AXIS_RIGHT_X, 1.0)
	await _axis(JOY_AXIS_RIGHT_Y, -1.0)
	await _frames(200)
	_ok("the neck has an end", is_equal_approx(cam.look.x, -cam.LOOK_SEAT.x) and is_equal_approx(cam.look.y, cam.LOOK_SEAT.y))
	await _axis(JOY_AXIS_RIGHT_X, 0.0)
	await _axis(JOY_AXIS_RIGHT_Y, 0.0)
	Controls.pads = []
	await _axis(JOY_AXIS_RIGHT_X, 1.0)
	var was := cam.look
	await _frames(30)
	_ok("the pedals of a wheel do not turn it", cam.look == was)
	await _axis(JOY_AXIS_RIGHT_X, 0.0)
	Controls.pads = [PAD]
	await _tap(KEY_C)
	var gas := InputEventKey.new()
	gas.physical_keycode = KEY_W
	gas.pressed = true
	Input.parse_input_event(gas)
	while g.car.linear_velocity.length() < 5.0:
		await _frames(1)
	await _mouse(Vector2(600, 0))               # only now: on the way from 3 to 5 m/s an older look already swings back
	await _frames(60)
	_ok("driving: it waits a little", absf(cam.look.x) > 1.0)
	await _frames(180)
	_ok("then the view is behind the car again (%s)" % cam.look, cam.look.length() < 0.05)
	gas.pressed = false
	Input.parse_input_event(gas)
	g.testing = true
	await _mouse(Vector2(400, 0))
	_ok("a test that drives by itself is left alone", cam.look.length() < 0.05)
	g.testing = false
	Settings.set_option("look_flip", 1)
	await _mouse(Vector2(0, 200))
	_ok("up and down the other way round", cam.look.y > 0.2)
	Settings.set_option("look_flip", 0)
	await _tap(KEY_ESCAPE)
	g.menu._show_page("controls")
	await _frames(3)
	await _shot("controls")
	await _tap(KEY_ESCAPE)
	await _tap(KEY_ESCAPE)
	# the result of a race, with its buttons
	var panel := g.trial.panel
	panel._game = g
	panel.visible = true
	panel._result.visible = true
	await _tap(KEY_ESCAPE)
	await _tap(KEY_ESCAPE)
	_ok("the result of a race keeps the pointer", not g.menu.visible and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE)
	panel.end()
	_ok("and gives it back", Input.mouse_mode == Input.MOUSE_MODE_CAPTURED)
	if Game.option("jet") != "":
		await _jet()
	Controls.restore_defaults()
	if kept:
		FileAccess.open(Controls.FILE, FileAccess.WRITE).store_buffer(kept)
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)


func _jet() -> void:
	var cam := g.camera
	await g.use_car(CarSpec.jet(), Color.WHITE)
	await _frames(60)
	cam.mode = 0
	await _mouse(Vector2(500, 0))
	var d := g.jet.body.global_transform.affine_inverse() * cam.global_position
	_ok("the fighter: the camera goes round it (%s)" % d, d.x < -8.0 and d.z > 0.0)
	await _shot("jet")
	cam.mode = 2
	await _mouse(Vector2(500, 0))
	_ok("and the pilot looks to the right", (g.jet.body.global_basis.inverse() * -cam.global_basis.z).x > 0.6)
	await _shot("pilot")
