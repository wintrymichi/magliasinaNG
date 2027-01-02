extends Node
## The free camera in the game: flying, speed, the map round it, the world that stands still, a photo, the way back; with --out= pictures.
##   xvfb-run godot --rendering-method gl_compatibility --fixed-fps 60 --path godot/game res://tests/free_camera_test.tscn -- --packages=<f> --spawn=magliaso_paese --photos=<folder> [--out=<folder>]
## Not --headless: the mouse cannot be held there. Without the rendering method: true pictures, slow in the cloud.

const PAD := 9
var bad := 0
var g: Game


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame


func _key(k: Key, down: bool) -> void:
	var e := InputEventKey.new()
	e.physical_keycode = k
	e.pressed = down
	Input.parse_input_event(e)
	await _frames(3)


func _tap(k: Key) -> void:
	await _key(k, true)
	await _key(k, false)


func _wheel(b: MouseButton, n: int) -> void:
	for i in n:
		for down: bool in [true, false]:
			var e := InputEventMouseButton.new()
			e.button_index = b
			e.pressed = down
			Input.parse_input_event(e)
			await _frames(1)


func _sticks() -> void:
	for down: bool in [true, false]:
		for b: int in [JOY_BUTTON_LEFT_STICK, JOY_BUTTON_RIGHT_STICK]:
			var e := InputEventJoypadButton.new()
			e.device = PAD
			e.button_index = b as JoyButton
			e.pressed = down
			Input.parse_input_event(e)
			await _frames(2)


func _shot(name: String) -> void:
	if Game.option("out") == "":
		return
	RenderingServer.render_loop_enabled = true
	for i in 3:
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(Game.option("out") + "/free_" + name + ".png")
	RenderingServer.render_loop_enabled = false


func _ready() -> void:
	g = load("res://scenes/main.tscn").instantiate()
	add_child(g)
	await g.ready_to_drive
	RenderingServer.render_loop_enabled = false
	Controls.pads = [PAD]
	var cam := g.camera
	var f := g.free
	await _frames(60)
	await _key(KEY_W, true)
	while g.car.linear_velocity.length() < 8.0:
		await _frames(1)
	await _key(KEY_W, false)
	var eye := cam.global_position
	await _tap(KEY_P)
	_ok("P: the camera is free, from where it was", f.on and cam.global_position.distance_to(eye) < 2.0)
	_ok("nothing of the car's numbers is on the screen", not g.hud.visible and not g.minimap.visible and f._layer.visible)
	var held := g.car.global_position
	await _key(KEY_W, true)
	await _frames(60)
	_ok("W flies ahead (%.1f m), the car is held" % cam.global_position.distance_to(eye), cam.global_position.distance_to(eye) > 8.0
			and g.car.freeze and g.car.global_position.distance_to(held) < 0.01 and g.car.gas == 0.0)
	_ok("not under the ground", cam.global_position.y > g.world.height_at(cam.global_position))
	await _key(KEY_W, false)
	await _key(KEY_E, true)
	await _frames(90)
	await _key(KEY_E, false)
	_ok("E goes up (%.0f m)" % g.world.above, g.world.above > 15.0)
	await _shot("near")
	await _wheel(MOUSE_BUTTON_WHEEL_UP, 14)
	_ok("the wheel makes it fast (%.0f m/s)" % f.speed, f.speed > 250.0)
	await _wheel(MOUSE_BUTTON_WHEEL_DOWN, 60)
	_ok("and slow (%.1f m/s)" % f.speed, is_equal_approx(f.speed, f.SLOWEST))
	await _wheel(MOUSE_BUTTON_WHEEL_UP, 60)
	_ok("there is a fastest", is_equal_approx(f.speed, f.FASTEST))
	f.speed = 150.0
	f._yaw = PI / 2.0                        # west: to the east the zone ends
	f._pitch = 0.0
	await _key(KEY_W, true)
	await _frames(60 * 12)
	await _key(KEY_W, false)
	# the game's clock runs ahead of the real one here, and the map is read in real time
	var until := Time.get_ticks_msec() + 15000
	while is_nan(g.world.height_at(f.at)) and Time.get_ticks_msec() < until:
		await _frames(5)
	print("     free camera at tile %s, on the map: %s" % [WorldOrigin.tile_at(f.at), g.world.index.tiles.has(WorldOrigin.tile_at(f.at))])
	var away := cam.global_position.distance_to(g.car.global_position)
	_ok("%.0f m away the map is there, round the camera" % away, away > 1500.0 and g.world.ready_at(f.at) and not is_nan(g.world.height_at(f.at))
			and g.world.focus.distance_to(f.at) < 1.0)
	_ok("the numbers stay small (%s)" % f.at.round(), absf(f.at.x) < 4300.0 and absf(f.at.z) < 4300.0)
	_ok("the car is far and still held", g.car.freeze)
	await _tap(KEY_F)
	var t := g.traffic.t
	await _frames(30)
	_ok("F: the traffic stands", f.still and g.traffic.t == t)
	await _shot("far")
	await _tap(KEY_ESCAPE)
	_ok("Esc: the menu over it", g.menu.visible and f.on and not f._layer.visible)
	await _tap(KEY_ESCAPE)
	_ok("and back to the free camera", not g.menu.visible and f.on and f._layer.visible)
	var tile := WorldOrigin.tile_at(g.car.global_position)
	var local := WorldOrigin.local_at(g.car.global_position)
	RenderingServer.render_loop_enabled = true
	var photo: String = await f.take_photo()
	RenderingServer.render_loop_enabled = false
	_ok("a photo (%s)" % photo.get_file(), FileAccess.file_exists(photo))
	await _sticks()
	_ok("both sticks pressed: out of it", not f.on)
	while g.is_moving():
		await _frames(1)
	await _frames(2)
	_ok("the car stands where it was", WorldOrigin.tile_at(g.car.global_position) == tile and WorldOrigin.local_at(g.car.global_position).distance_to(local) < 2.0)
	_ok("it goes on as fast as before (%.1f m/s)" % g.car.linear_velocity.length(), g.car.linear_velocity.length() > 5.0 and not g.car.freeze)
	_ok("its ground is there and its view too", g.world.ready_at(g.car.global_position) and not g.world.flight and g.hud.visible
			and cam.global_position.distance_to(g.car.global_position) < 12.0)
	await _sticks()
	_ok("and in again", f.on and not f.still)
	g.jump_to(g._find_spawn("magliaso_paese"), true)
	await g.ready_to_drive
	await _frames(5)
	_ok("a place from the map ends it", not f.on and not g.world.flight and cam.global_position.distance_to(g.car.global_position) < 12.0)
	await g.use_car(CarSpec.jet(), Color.WHITE)
	await _frames(30)
	await _tap(KEY_P)
	await _frames(10)
	_ok("from the jet too, without its numbers", f.on and not g.ride.hud.visible and g.world.flight)
	await _tap(KEY_P)
	await _frames(5)
	_ok("and back into it", not f.on and g.ride.hud.visible and g.world.flight)
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)
