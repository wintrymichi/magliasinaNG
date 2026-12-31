extends Node
## An automatic flight for a real graphics card: take-off at Agno, low rounds over central Lugano, full power up the valley, landing.
## For each part it prints the frame rate and the memory of the card. It needs no hand and takes about three and a half minutes.
##   godot --path godot/game --disable-vsync res://tests/jet_tour.tscn -- --packages=<f> --spawn=agno --traffic=1 --mute=1 [--quality=...] \
##       [--size=2560x1440] [--shots=<folder>] [--background=1]
## --car=1: only stands with the car in central Lugano, for the comparison of the memory.
## --near=1: rounds and valley stay over the zone of Agno, for a computer with only that zone. Not with --fixed-fps.
## --quick=1: a quarter of the time.

const LUGANO := {"name": "lugano", "tile": Vector2i(36, 16), "p": Vector3(76, 274, -221), "yaw": 0.0}

var g: Game
var bad := 0
var ms := PackedFloat32Array()
var gpu := PackedFloat32Array()
var memory := PackedFloat32Array()
var most_kmh := 0.0
var held := 0
var bare := 0
var last := 0
var loud := -100.0
var steer := Callable()               # what the pilot does, every step


func _ready() -> void:
	if DisplayServer.get_name() != "headless" and Game.option("size") != "":
		var wh := Game.option("size").split("x")
		get_window().mode = Window.MODE_WINDOWED
		get_window().borderless = true
		get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	var long := 0.25 if Game.option("quick") != "" else 1.0
	if Game.option("car") != "":
		await _jump(LUGANO, false)
		_clear()
		await _wait(20.0 * long)
		_tell("car, standing in Lugano")
		get_tree().quit()
		return
	await g.use_car(CarSpec.jet(), Color.WHITE)
	await _wait(3.0)
	var f := g.jet.flight
	_clear()
	f.throttle = 1.0
	f.burner = true
	steer = func() -> void: f.stick = Vector2(0, 0.5 if f.speed > 82.0 and f.height < 140.0 else 0.0)
	await _wait(25.0, func() -> bool: return g.jet.above > 150.0)
	_ok("took off", g.jet.above > 150.0 and g.jet.crashes == 0)
	_tell("take-off at Agno")
	await _picture("takeoff")

	var near := Game.option("near") != ""
	_clear()
	steer = _towards.bind(_place(near), 650.0, 170.0, 0.0)
	await _wait(60.0, func() -> bool: return _far_from(_place(near)) < 1400.0)
	_ok("over the place", _far_from(_place(near)) < 1500.0)
	_tell("the way there")
	_clear()
	steer = _towards.bind(_place(near), 520.0, 160.0, 900.0)
	await _wait(60.0 * long)
	_ok("rounds: %.0f m from the middle" % _far_from(_place(near)), _far_from(_place(near)) < 1700.0)
	_tell("low rounds")
	await _picture("rounds")
	_clear()
	var valley := {"tile": Vector2i(28, 20) if near else Vector2i(28, 34), "p": Vector3.ZERO}
	steer = _towards.bind(valley, 1300.0, 260.0, 0.0)
	await _wait(40.0 * long, func() -> bool: return _far_from(valley) < 800.0)
	_tell("full power")
	await _picture("fast")
	_ok("no crash on the way", g.jet.crashes == 0)

	steer = Callable()
	var place: Dictionary = Jet.RUNWAY.duplicate()
	place.p += Basis(Vector3.UP, Jet.RUNWAY.yaw) * Vector3(0, 0, 1700) + Vector3(0, 108, 0)
	place.air = 85.0
	await _jump(place, true)
	f.stick = Vector2.ZERO
	f.burner = false
	f.throttle = 0.2
	f.gear_down = true
	f.gear = 1.0
	f.flaps = 1.0
	_clear()
	await _wait(60.0, func() -> bool: return f.on_wheels > 0)
	f.throttle = 0.0
	f.brake = true
	await _wait(25.0, func() -> bool: return f.speed < 0.3)
	_ok("landed, whole", f.speed < 0.5 and f.on_wheels > 0 and g.jet.crashes == 0)
	_tell("landing")
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _place(near: bool) -> Dictionary:
	return {"tile": Vector2i(28, 17), "p": Vector3.ZERO} if near else LUGANO


func _far_from(place: Dictionary) -> float:
	var d := WorldOrigin.to_scene(place.tile, place.p) - g.car.global_position
	return Vector2(d.x, d.z).length()


## Flies to a place at a height over the sea and a speed, or round it at `radius`.
func _towards(place: Dictionary, high: float, speed: float, radius: float) -> void:
	var f := g.jet.flight
	var v := g.car.linear_velocity
	var d := WorldOrigin.to_scene(place.tile, place.p) - g.car.global_position
	var to := Vector2(d.x, d.z)
	var way := to.normalized()
	if radius > 0.0:                   # clockwise, seen from above: the middle on the right
		way = way.rotated(-PI / 2.0 + clampf((to.length() - radius) / radius, -0.8, 0.8))
	var off := Vector2(v.x, v.z).angle_to(way)
	var lean := off * 1.6 + (atan(v.length_squared() / (9.81 * radius)) / 1.3 if radius > 0.0 else 0.0)
	var climb := clampf((high - g.car.global_position.y) * 0.12, -25.0, 25.0) - v.y
	f.stick = Vector2(clampf(lean, -1.0, 1.0), clampf(climb * 0.05, -1.0, 1.0))
	f.burner = speed > 250.0
	f.throttle = 1.0 if f.burner else clampf(0.5 + (speed - f.speed) * 0.05, 0.0, 1.0)


func _jump(place: Dictionary, in_air: bool) -> void:
	var done := [false]
	g.ready_to_drive.connect(func() -> void: done[0] = true, CONNECT_ONE_SHOT)
	g.jump_to(place, in_air)
	while not done[0]:
		await get_tree().process_frame
	await get_tree().physics_frame


func _clear() -> void:
	ms.clear()
	gpu.clear()
	memory.clear()
	most_kmh = 0.0
	held = 0
	bare = 0
	loud = -100.0
	last = Time.get_ticks_usec()


func _wait(seconds: float, until := Callable()) -> void:
	var end := Time.get_ticks_msec() + int(seconds * 1000)
	while Time.get_ticks_msec() < end:
		await get_tree().process_frame
		if steer.is_valid():
			steer.call()
		var now := Time.get_ticks_usec()
		ms.append((now - last) / 1000.0)
		last = now
		gpu.append(RenderingServer.viewport_get_measured_render_time_gpu(get_viewport().get_viewport_rid()))
		memory.append(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1e6)
		most_kmh = maxf(most_kmh, g.car.linear_velocity.length() * 3.6)
		held += int(g.car.freeze)
		loud = maxf(loud, AudioServer.get_bus_peak_volume_left_db(0, 0))
		var t := WorldOrigin.tile_at(g.car.global_position)
		bare += int(g.world.index.tiles.has(t) and is_nan(g.world.height_at(g.car.global_position)))
		if until.is_valid() and until.call():
			return


func _tell(what: String) -> void:
	var n := ms.size()
	var sorted := ms.duplicate()
	sorted.sort()
	var slow := sorted.slice(n - maxi(1, n / 100))
	var all := 0.0
	var s := 0.0
	var gs := 0.0
	var mem := 0.0
	for i in n:
		all += ms[i]
		gs += gpu[i]
		mem += memory[i]
	for x in slow:
		s += x
	print("TOUR %s | %s: %d s, up to %d km/h, now %d m over the ground; mean %.1f fps, 1%% worst %.1f fps, longest %.1f ms, GPU %.2f ms; card %.0f MB on average, %.0f MB at most, %.0f MB now; waited for the map in %d frames, no ground below in %d; sound peak %.1f dB; crashes %d" % [
			Time.get_time_string_from_system(), what, all / 1000.0, most_kmh, g.jet.above, 1000.0 * n / all, 1000.0 * slow.size() / s, sorted[-1], gs / n,
			mem / n, Array(memory).max(), memory[-1], held, bare, loud, g.jet.crashes])


func _picture(what: String) -> void:
	if Game.option("shots") == "" or DisplayServer.get_name() == "headless":
		return
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(Game.option("shots").path_join("jet_%s.png" % what))
