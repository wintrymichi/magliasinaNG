extends Node
## The grid of the indirect light (world/light_field.gd) alone, without drawing the map: how long its parts take and, with --out, what
## is in it, for tests/light_grid.py. One minute without a graphics card.
##   xvfb-run godot --path godot/game res://tests/light_grid.tscn -- --packages=<f> --tile=36,16 --hour=17.2 --rounds=1 --out=<folder>


func _ready() -> void:
	var w := TicinoWorld.new()
	w.index.load_from([Game.option("packages")])
	TreeLibrary.setup()
	var at := Game.option("tile", "36,16").split(",")
	var tile := Vector2i(int(at[0]), int(at[1]))
	WorldOrigin.reset(tile)
	w.focus = Vector3(192, 0, -192)
	var t0 := Time.get_ticks_msec()
	for y in range(-2, 3):
		for x in range(-2, 3):
			var t := tile + Vector2i(x, y)
			if not w.index.tiles.has(t):
				continue
			var zone: String = w.index.tiles[t]
			w.loaded["terrain_%d_%d_0" % [t.x, t.y]] = Node3D.new()
			if w.index.radii[t].has(4):
				var n: Node3D = load(w.index.path(zone, "tiles/%d_%d_r4.scn" % [t.x, t.y])).instantiate()
				var names: Array = w.index.zones[zone].layers
				TreeLibrary.plant(n, t, load(w.index.path(zone, "terrain/%d_%d.res" % [t.x, t.y])), TreeLibrary.woods_of(names))
				w.loaded["objects_%d_%d_4" % [t.x, t.y]] = n
			if not w._shaders.has(zone):
				var tints := PackedColorArray()
				for l: Dictionary in w.index.zones[zone].layers:
					var m: ShaderMaterial = load(w.index.path(zone, "materials/%s.res" % str(l.material).validate_filename()))
					tints.append(m.get_shader_parameter("tint") if m else Color.WHITE)
				tints.resize(32)
				w._shaders[zone] = {"layer_tint": tints}
	print("things read in %d ms" % (Time.get_ticks_msec() - t0))
	var d := Daylight.new()
	var s := Daylight.sun_at(float(Game.option("hour", "17.2")), 258)
	var c := Daylight.sunlight(s.y, 1.3) * Daylight.SUN_POWER / PI
	d._light = {"sun_dir": s, "sun": c}
	print("sun ", s, " light ", c)
	var f := LightField.new(w, d)
	add_child(f)
	f.set_process(false)
	f.set_on(true)
	f.rounds = int(Game.option("rounds", "1"))
	t0 = Time.get_ticks_msec()
	f.steps_a_frame = 0
	if Game.option("clock") != "":
		await _clock(f, tile)
		get_tree().quit()
		return
	f._here = tile
	f._look_at_the_sun()
	while true:                                # the worker, then the card
		var t := f._wanting()
		if t.x == 1 << 30:
			break
		var t1 := Time.get_ticks_msec()
		f._start(t)
		Pool.wait(f._task)
		f._task = -1
		var t2 := Time.get_ticks_msec()
		f._put(f._made)
		f._rd.texture_get_data(f._tex.floor, 0)          # waits for the card
		print("%s: %d pieces, %d crowns; read %d ms, grid %d ms" % [t, f._made.parts.size(), f._made.crowns.size() / 4, t2 - t1, Time.get_ticks_msec() - t2])
		f._there[t] = true
	if Game.option("only") == "middle":
		for y in range(-1, 2):
			for x in range(-1, 2):
				if x != 0 or y != 0:
					f._rounds[tile + Vector2i(x, y)] = [99, 0]
	t0 = Time.get_ticks_msec()
	var n := 0
	while f._step():
		n += 1
		if n % 16 == 0:
			f._rd.texture_get_data(f._tex.ground, 0)
	f._rd.texture_get_data(f._tex.ground, 0)
	print("light: %d steps, %d ms" % [n, Time.get_ticks_msec() - t0])
	if Game.option("out") != "":
		for k: String in f._tex:
			FileAccess.open(Game.option("out") + "/" + k + ".bin", FileAccess.WRITE).store_buffer(f._rd.texture_get_data(f._tex[k], 0))
		print("slot ", LightField._slot(tile))
	get_tree().quit()


## --clock=1,6,16: the card's own time for each step, one step a frame and nothing else drawn; the walls in so many pieces.
func _clock(f: LightField, tile: Vector2i) -> void:
	f._here = tile
	f._look_at_the_sun()
	var made := []
	while true:
		var t := f._wanting()
		if t.x == 1 << 30:
			break
		f._start(t)
		Pool.wait(f._task)
		f._task = -1
		made.append(f._made)
		f._there[t] = true
	f.clocked = true
	var rd := f._rd
	for k in Game.option("clock").split(","):
		f.pieces = int(k)
		var times := {}
		for turn in 2:
			for d: Dictionary in made:
				f._begin(d)
				await _read(rd, times if turn else {}, d.tile)
				while not f._laying.is_empty():
					f._lay()
					await _read(rd, times if turn else {}, d.tile)
		_tell("%s pieces" % k, times)
	var times := {}
	f._rounds.clear()
	for i in 700:
		if not f._step():
			break
		await _read(rd, times, tile)
	_tell("light", times)


func _read(rd: RenderingDevice, into: Dictionary, t: Vector2i) -> void:
	for i in 4:                                # the frame must have come back from the card
		await get_tree().process_frame
		var from := {}
		for j in rd.get_captured_timestamps_count():
			var n := rd.get_captured_timestamp_name(j)
			if n.begins_with("light<"):
				from[n.substr(6)] = rd.get_captured_timestamp_gpu_time(j)
			elif n.begins_with("light>") and from.has(n.substr(6)):
				(into.get_or_add(n.substr(6), []) as Array).append([(rd.get_captured_timestamp_gpu_time(j) - from[n.substr(6)]) / 1e6, t])


func _tell(what: String, times: Dictionary) -> void:
	for k: String in times:
		var l: Array = times[k]
		var sum := 0.0
		var by := {}
		for e: Array in l:
			sum += e[0]
			by[e[1]] = by.get(e[1], 0.0) + e[0]
		l.sort_custom(func(a: Array, b: Array) -> bool: return a[0] > b[0])
		var ts := by.keys()
		ts.sort_custom(func(a: Vector2i, b: Vector2i) -> bool: return by[a] > by[b])
		print("COST %s: %-7s mean %.3f ms, longest %.3f %.3f %.3f, of %d; tile with the most: %s %.2f ms" % [what, k, sum / l.size(), l[0][0], l[mini(1, l.size() - 1)][0], l[mini(2, l.size() - 1)][0],
				l.size(), ts[0], by[ts[0]]])
