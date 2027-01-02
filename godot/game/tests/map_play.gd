extends "res://tests/bench.gd"
## The map in the real game on a graphics card. --part=pictures | climb | fps | rescue
##   pictures: --out=<folder> --spawn=lugano_lungolago: the minimap while driving, the map, then a climb (--climb=001) with its panel over the minimap
##   climb:    --out=<folder> --race=001: only the climb
##   fps:      --road=<path.json>: the same drive with and without the minimap, turn about, then the map: opening, moving, zooming,
##             and the climb; its picture goes to --out or beside the road
##   rescue:   (also headless) R from meadows, slopes and upside down; stands the car on the nearest road, free of houses and tunnels

var g: Game
var mini := false


func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame


func _save(name: String) -> void:
	await _frames(3)
	if DisplayServer.get_name() != "headless":
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(Game.option("out", Game.option("road").get_base_dir()).path_join(name + ".png"))
	print("picture ", name)


func _sharp() -> void:
	for i in 400:
		await get_tree().process_frame
		if i > 8 and not g.menu.map._map.tiles.busy() and g.menu.map.mid == g.menu.map._want_mid:
			return


func _run() -> void:
	if DisplayServer.get_name() != "headless":
		var wh := Game.option("size", "2560x1440").split("x")
		get_window().mode = Window.MODE_WINDOWED
		get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	while not TicinoMap.one().places.ready() or not TicinoMap.one().roads.ready():
		await get_tree().process_frame
	g.daylight.hour = float(Game.option("hour", "13.4"))
	match Game.option("part"):
		"pictures": await _part_pictures()
		"climb": await _part_climb()
		"fps": await _part_fps()
		"rescue": await _part_rescue()
	get_tree().quit()


func _part_pictures() -> void:
	var drv := SelfDriver.new()
	drv.top_speed = 12.0
	for i in int(float(Game.option("seconds", "9")) * 120):
		drv.drive(g.car, g.world)
		await get_tree().physics_frame
	print("driving at %d km/h, road \"%s\"" % [g.car.speed * 3.6, g.minimap._name])
	await _save("guida_minimappa")
	g._open_map()
	await _frames(2)
	for z: Array in [["mappa_lugano", Vector2(13568, 6171), 2.5], ["mappa_ticino", Vector2(7000, 32000), 62.0]]:
		g.menu.map.fly_to(z[1], z[2])
		await _sharp()
		await _save(z[0])
	await _start_climb()


func _start_climb() -> void:
	g.menu.map.close()
	g.menu.map.left.emit()
	g.menu.close()
	g.trial.start(g.trial.book.find(Game.option("climb", "001")))
	await g.ready_to_drive
	await _part_climb()


func _part_climb() -> void:
	var t := g.trial
	while t.state != TimeTrial.RUN:
		await get_tree().physics_frame
	var way := RaceDriver.new(t.line, 18.0, 5.0)
	while t.state == TimeTrial.RUN and t.driven < float(Game.option("at", "350")):
		way.drive(g.car)
		await get_tree().physics_frame
	var low: Rect2 = t.panel._low.get_global_rect()
	var paper: Rect2 = g.minimap._paper.get_global_rect().grow(5.0)
	print("CLIMB panel %s, minimap %s, panel visible %s, overlap %s, gap %.0f px" % [low, paper, t.panel._low.is_visible_in_tree(), low.intersects(paper), paper.position.y - low.end.y])
	await _save("salita_minimappa")


# ---------------------------------------------------------------- speed
func _put(the_game: Game, cam: Camera3D, at: float) -> void:
	super(the_game, cam, at)
	if mini:                                 # Game._process stands still here, so that nothing else differs
		the_game.minimap.update(cam.global_transform, 14.0, get_process_delta_time())


func _line(what: String, times: PackedFloat32Array, gpu: PackedFloat32Array) -> void:
	var sorted := times.duplicate()
	sorted.sort()
	var sum := 0.0
	for t in times:
		sum += t
	var gs := 0.0
	for t in gpu:
		gs += t
	var k := maxi(1, times.size() / 100)
	var slow := 0.0
	for t in sorted.slice(times.size() - k):
		slow += t
	print("FPS %s: %d frames, mean %.1f fps, slowest 1%% %.1f fps, longest %.1f ms, GPU mean %.2f ms" % [what, times.size(), 1000.0 * times.size() / sum,
			1000.0 * k / slow, sorted[-1], gs / maxi(1, gpu.size())])


func _part_fps() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	road = JSON.parse_string(FileAccess.get_file_as_string(Game.option("road")))
	print("FPS quality %d, size %s, v-sync %d, limit %d, renderer %s" % [Graphics.get_option("quality"), get_viewport().get_visible_rect().size,
			DisplayServer.window_get_vsync_mode(), Engine.max_fps, RenderingServer.get_current_rendering_driver_name()])
	g.hud.visible = false
	g.set_process(false)
	g.set_physics_process(false)
	g.car.freeze = true
	var cam := Camera3D.new()
	cam.far = g.camera.far
	cam.near = g.camera.near
	cam.fov = 65
	add_child(cam)
	cam.make_current()
	_put(g, cam, 0.0)
	await g.world.load_now(1e9)
	var vp := get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(vp, true)
	var speed := float(Game.option("speed", "8"))
	var long := (road.size() - 60) * 0.5
	for lap: int in [-1, 0, 1, 1, 0]:            # the first only warms up; then off, on, on, off
		mini = lap == 1
		g.minimap.visible = mini
		_put(g, cam, 0.0)
		await _frames(90)
		var times := PackedFloat32Array()
		var gpu := PackedFloat32Array()
		var t0 := Time.get_ticks_usec()
		var last := t0
		while true:
			await get_tree().process_frame
			var now := Time.get_ticks_usec()
			times.append((now - last) / 1000.0)
			last = now
			gpu.append(RenderingServer.viewport_get_measured_render_time_gpu(vp))
			var at := (now - t0) / 1e6 * speed * (3.0 if lap < 0 else 1.0)
			if at > long:
				break
			_put(g, cam, at)
		if lap >= 0:
			_line("minimap %s" % ("on" if mini else "off"), times, gpu)
	mini = false
	cam.queue_free()
	g.set_process(true)
	g.set_physics_process(true)
	g.camera.make_current()
	# back to where the car stands
	WorldOrigin.follow(g.car.global_position)
	await _frames(60)
	for go in 2:
		var at := await _count(40, func(i: int) -> void:
			if i == 2:
				var e := InputEventKey.new()
				e.physical_keycode = KEY_M
				e.keycode = KEY_M
				e.pressed = true
				Input.parse_input_event(e))
		_line("M opens the map, time %d" % (go + 1), at, PackedFloat32Array())
		print("   map open: ", g.menu.map.visible)
		g.menu.map.close()
		g.menu.map.left.emit()
		await _frames(40)
	g._open_map()
	await _frames(10)
	var map := g.menu.map
	for go in 2:
		map.fly_to(Vector2(13568, 6171), 2.5)
		await _sharp()
		_line("moving the map at 2.5 m a pixel, time %d" % (go + 1), await _count(400, func(_i: int) -> void:
			map._want_mid += Vector2(9.0, 5.0) * map.m
			map._limit()), PackedFloat32Array())
		map.fly_to(Vector2(13568, 6171), 110.0)
		await _sharp()
		_line("zooming from the canton to the houses, time %d" % (go + 1), await _count(400, func(i: int) -> void:
			if i % 12 == 0:
				map._zoom(1.0 / 1.28, map._view.size / 2.0)), PackedFloat32Array())
		_line("zooming out again, time %d" % (go + 1), await _count(400, func(i: int) -> void:
			if i % 12 == 0:
				map._zoom(1.28, map._view.size / 2.0)), PackedFloat32Array())
	await _start_climb()


func _count(n: int, each: Callable) -> PackedFloat32Array:
	var times := PackedFloat32Array()
	var last := Time.get_ticks_usec()
	for i in n:
		each.call(i)
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		times.append((now - last) / 1000.0)
		last = now
	return times


# ---------------------------------------------------------------- R
func _steep(p: Vector3) -> float:
	var a := g.world.height_at(p + Vector3(2, 0, 0)) - g.world.height_at(p - Vector3(2, 0, 0))
	var b := g.world.height_at(p + Vector3(0, 0, 2)) - g.world.height_at(p - Vector3(0, 0, 2))
	return Vector2(a, b).length() / 4.0


func _part_rescue() -> void:
	await g.world.load_now(700.0)
	var space := g.get_world_3d().direct_space_state
	var roads := TicinoMap.one().roads
	var home := g.car.global_transform
	var dice := RandomNumberGenerator.new()
	dice.seed = 7
	var left := {"meadow": 5, "slope": 5, "upside down": 5}
	var bad := 0
	var all := 0
	for i in 6000:
		if left.values().max() == 0:
			break
		var p := home.origin + Vector3(dice.randf_range(-450, 450), 0, dice.randf_range(-450, 450))
		var h := g.world.height_at(p)
		if is_nan(h):
			continue
		p.y = h
		var near := roads.nearest(MapRoads.from_scene(p), 4000.0, h)
		# open ground only: nothing above it, and nothing but the ground below
		var q := PhysicsRayQueryParameters3D.create(p + Vector3(0, 80, 0), p - Vector3(0, 2, 0), 1)
		var hit := space.intersect_ray(q)
		if near.is_empty() or near.dist < 15.0 or near.dist > 250.0 or hit.is_empty() or absf(hit.position.y - h) > 0.3:
			continue
		var s := _steep(p)
		var kind := "slope" if s > 0.45 and s < 1.2 else "meadow" if s < 0.12 else ""
		if s < 0.3 and left["upside down"] > 0 and left["meadow"] <= left["upside down"] - 1:
			kind = "upside down"
		if kind == "" or left[kind] == 0:
			continue
		left[kind] -= 1
		all += 1
		g.car.place(p + Vector3(0, 1.3, 0), dice.randf_range(-PI, PI), Vector3.DOWN if kind == "upside down" else Vector3.UP)
		g._now = g.car.global_transform
		for k in 90:                             # it falls, rolls or slides a little
			await get_tree().physics_frame
		var from := g.car.global_position
		var want := roads.nearest(MapRoads.from_scene(from), 4000.0, from.y)
		g._rescue()
		while g.is_moving():
			await get_tree().process_frame
		var touched := false
		for k in 120:
			await get_tree().physics_frame
			touched = touched or g.car.get_contact_count() > 0
		var at := g.car.global_position
		var is_at := roads.nearest(MapRoads.from_scene(at), 200.0, at.y)
		var tunnel: bool = is_at.is_empty() or bool(roads._a.kind[is_at.piece] & MapRoads.TUNNEL)
		var roof := space.intersect_ray(PhysicsRayQueryParameters3D.create(at + Vector3(0, 2.2, 0), at + Vector3(0, 60, 0), 1, [g.car.get_rid()]))
		var wheels := g.car.wheels.filter(func(w: Tyre) -> bool: return w.contact).size()
		var ok: bool = not is_at.is_empty() and is_at.dist < 6.0 and not tunnel and roof.is_empty() and wheels == 4 and not touched and g.car.global_basis.y.y > 0.85
		bad += 0 if ok else 1
		print("R %s %s: road %.0f m away, now %.1f m from a road's middle, %.1f m from the wanted place, up %.2f, wheels %d on %s, touches a wall %s, tunnel %s, above it %s, \"%s\" at %s" % [
				"ok  " if ok else "FAIL", kind, want.get("dist", -1.0), is_at.get("dist", -1.0), MapRoads.from_scene(at).distance_to(want.get("at", Vector2.INF)), g.car.global_basis.y.y, wheels,
				g.car.wheels[0].ground, touched, tunnel, "nothing" if roof.is_empty() else "%s %.1f m up" % [roof.collider.name, roof.position.y - at.y], is_at.get("name", ""), MapRoads.from_scene(at)])
	print("RESCUE: %d of %d ok, not found: %s" % [all - bad, all, left])
