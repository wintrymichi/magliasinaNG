extends "res://tests/tank_ride_test.gd"
## The tank for somebody who watches, a minute and a half in real time: two shells into a house, then through two houses. Tells the frame
## times of each part; with --out=<folder> it keeps a few pictures (the frames they cost are left out of the times).

var _times := PackedFloat32Array()
var _skip := 0
var _last := 0
var _text := Label.new()
var _follow: Node3D
var _eye := Vector3.INF
var _home := Vector3.ZERO
var _home_tile := Vector2i.ZERO


func _ready() -> void:
	var w := get_window()
	var px := Game.option("size", "1600x900").split("x")
	w.size = Vector2i(int(px[0]), int(px[1]))
	w.title = "Ticino Drive: prova del carro armato"
	w.always_on_top = true
	w.unfocusable = true                     # it never takes the keys; the cross closes it
	w.mouse_passthrough = false
	w.close_requested.connect(func() -> void:
		print("closed by the one who watches")
		get_tree().quit(3))
	if DisplayServer.get_name() != "headless":
		w.move_to_center()
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	var layer := CanvasLayer.new()
	layer.layer = 90
	_text.position = Vector2(24, 20)
	_text.add_theme_font_size_override("font_size", 26)
	_text.add_theme_constant_override("outline_size", 8)
	_text.add_theme_color_override("font_outline_color", Color.BLACK)
	layer.add_child(_text)
	add_child(layer)
	_text.text = "Carico Magliaso, un momento…"
	await g.ready_to_drive
	var s := Garage.find("Carro armato")
	await g.use_car(s, s.paint)
	if g._moving:
		await g.ready_to_drive
	tank = g.ride as Tank
	await g.world.load_now(float(Game.option("reach", "350")))
	g.hud.visible = false
	cam.far = 30000
	cam.fov = 60
	add_child(cam)
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	g.destruction.stats.parts = {}
	await _steps(90)
	_home_tile = WorldOrigin.tile_at(g.car.global_position)
	_home = g.car.global_position + Vector3(0, 0.05, 0) - WorldOrigin.to_scene(_home_tile)
	g.destruction.telling = true
	await _shells()
	await _through_house(0, false)
	await _through_house(2, true)
	_text.text = "Fine della prova. Grazie!"
	await get_tree().create_timer(3.0).timeout
	_costs()
	print("the show is over")
	get_tree().quit()


func _process(_dt: float) -> void:
	var now := Time.get_ticks_usec()
	if _last > 0:
		if _skip > 0:
			_skip -= 1
		else:
			_times.append((now - _last) / 1000.0)
	_last = now
	if _follow and _eye != Vector3.INF:
		var to := _follow.global_position + Vector3(0, 1.5, 0)
		cam.global_transform = cam.global_transform.interpolate_with(Transform3D(Basis(), _eye).looking_at(to), 0.15)


func _begin(text: String) -> void:
	_text.text = text
	_times.clear()
	g.destruction.stats.worst_ms = 0.0


func _tell(what: String) -> void:
	var t := _times.duplicate()
	t.sort()
	if t.is_empty():
		return
	var sum := 0.0
	for x in t:
		sum += x
	print("TIMES %s: %d frames, mean %.0f fps, median %.1f ms, 99%% %.1f, longest %.1f %.1f %.1f ms; our worst step %.1f ms; over 50 ms: %d; smoke level %d" % [what, t.size(), 1000.0 * t.size() / sum,
			t[t.size() / 2], t[int(t.size() * 0.99)], t[-1], t[maxi(t.size() - 2, 0)], t[maxi(t.size() - 3, 0)], g.destruction.stats.worst_ms, Array(t).filter(func(x: float) -> bool: return x > 50.0).size(),
			Graphics.get_option("smoke")])


func _keep(name: String) -> void:
	if out == "":
		return
	_skip = 3
	await _shot(name)


## Where one sees the place from without a wall between.
func _stand(at: Vector3, dir: Vector3, back: float, aside: float, up: float) -> Vector3:
	var side := dir.cross(Vector3.UP)
	for k: float in [1.0, -1.0, 0.5, -0.5, 0.1]:
		var p := at - dir * back + side * aside * k + Vector3(0, up, 0)
		if _ray(at - dir * 2.5 + Vector3(0, 2.5, 0), p).is_empty():
			return p
	return at - dir * back + Vector3(0, up + 3.0, 0)


func _ready_there(c: Vector3) -> void:
	for i in 500:
		await get_tree().physics_frame
		g.destruction.watch(c)
		if i > 60 and g.world._near_queue.is_empty() and g.destruction._tasks.is_empty():
			break


func _shells() -> void:
	_text.text = "Preparo la casa…"
	var s := await _find("house", 1)
	if s.is_empty():
		return
	var dir: Vector3 = s.dir
	var side := dir.cross(Vector3.UP)
	g.car.place(s.from - dir * 6.0 + Vector3(0, 0.05, 0), atan2(-dir.x, -dir.z))
	tank.mover.hold = 1.0
	_look(_stand(s.at, dir, 17.0, 11.0, 4.5), s.at + Vector3(0, 2.5, 0))
	await _ready_there(s.at)
	await _keep("1_before")
	_begin("Tre colpi di cannone contro una casa")
	for k in 3:
		var spot: Vector3 = Vector3(s.at.x, s.from.y + 2.6, s.at.z) + side * [-1.2, 1.4, 0.2][k]
		for i in 900:
			_aim(spot)
			await _steps(1)
			if i > 60 and tank.gun.ready_in == 0.0 and tank.gun.goes_to.is_finite() and tank.gun.goes_to.distance_to(spot) < 1.0 or i > 420 and tank.gun.ready_in == 0.0:
				break
		tank.shoot()
		for i in 210:
			await get_tree().process_frame
			if k < 2 and i in [3, 9, 20, 50, 120]:
				await _keep("2_shell%d_%03d" % [k, i])
	await get_tree().create_timer(4.0).timeout
	_tell("shells")
	print("   hits %s, collapse %s" % [tank.gun.hits, g.destruction.collapse.stats])
	await _keep("2_after")


func _through_house(nth: int, own: bool) -> void:
	_text.text = "Preparo la prossima casa…"
	_follow = null
	g.car.linear_velocity = Vector3.ZERO
	g.car.place(_home + WorldOrigin.to_scene(_home_tile), 0.0)      # the houses are counted from here
	var s := await _find("house", nth)
	if s.is_empty():
		return
	var dir: Vector3 = s.dir
	var c := g.car
	var at: Vector3 = s.from - dir * 2.0
	c.linear_velocity = Vector3.ZERO
	c.place(at + Vector3(0, 0.05, 0), atan2(-dir.x, -dir.z))
	tank.yaw = atan2(-dir.x, -dir.z)
	tank.pitch = -0.1
	tank.mover.hold = 1.0
	_eye = _stand(s.at, dir, 13.0, 11.0, 6.0)
	_look(_eye, s.at)
	if own:
		g.camera.make_current()
	else:
		_follow = c
	await _ready_there(s.at)
	await _keep("3_%d_before" % nth)
	_begin("Il carro attraversa una casa" if not own else "Un'altra casa, con la vista del gioco")
	await get_tree().create_timer(1.0).timeout
	tank.mover.hold = 0.0
	c.linear_velocity = dir * 9.0
	tank.mover.belts.fill(9.0)
	tank.mover.gas = 1.0
	var t0 := Time.get_ticks_msec()
	var marks := [9.0, 15.0, 20.0, 27.0]
	var far := 0.0
	while Time.get_ticks_msec() - t0 < 9000 and far < 38.0:
		await get_tree().process_frame
		far = (c.global_position - at).dot(dir)
		if not marks.is_empty() and far > marks[0]:
			await _keep("3_%d_at%02d" % [nth, marks.pop_front()])
	tank.mover.gas = 0.0
	tank.mover.hold = 1.0
	_follow = null
	await get_tree().create_timer(1.5).timeout
	_look(_stand(s.at, dir, 15.0, 9.0, 5.0), s.at + dir * 3.0 + Vector3(0, 1.5, 0))
	await get_tree().create_timer(4.5).timeout
	_tell("house %d" % nth)
	print("   held by %s" % [g.destruction.stats.get("held")])
	print("   %.1f m on, upright %.2f, collapse %s" % [far, c.global_basis.y.y, g.destruction.collapse.stats])
	await _keep("3_%d_after" % nth)
