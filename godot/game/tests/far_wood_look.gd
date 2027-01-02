extends Node3D
## Pictures of the map from any height without car, game or menu: the far woods and their shadows, before and after a change.
##   xvfb-run godot --path godot/game res://tests/far_wood_look.tscn -- --packages=<f> --out=/tmp/shots --tag=x --size=1100x700 --clouds=0 \
##       "--list=air,27,47,100,1786,-200,25,-24,68[,hour[,count]]"
## Each: name, tile x and y, place in the tile, turned and tilted in degrees, opening angle, hour. It prints what the picture takes: triangles and draws.
## --grass=3: with the blades. --watch=<file>: stays, and as soon as that file is there draws the list in it with the shaders as they are on
## the disk by then (an empty file ends it): a change of a colour is seen in seconds, without loading the map again.
## --time=<frames>: also how long a frame of it takes (on a real card, with --disable-vsync).

func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var wh := Game.option("size", "1100x700").split("x")
	get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	# the software renderer needs seconds for a picture. Not render_loop_enabled: the workers wait for the drawing
	get_viewport().disable_3d = true
	var list := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--list="):
			list = a.substr(7)
	var day := Daylight.new()
	add_child(day)
	day.env.background_mode = Environment.BG_COLOR           # the sky is drawn with disable_3d too, and takes the software renderer seconds
	var w := TicinoWorld.new()
	w.index.load_from([Game.option("packages")])
	w.set_view([6, 8, 10][Graphics.get_option("view")])
	add_child(w)
	w.set_detail([0.6, 1.0, 1.6][Graphics.get_option("detail")])
	var blades := int(Game.option("grass", "0"))
	w.set_plants(blades, mini(blades, 1), mini(blades, 2))
	var cam := Camera3D.new()
	cam.far = 60000
	add_child(cam)
	cam.make_current()
	var items := Array(list.split(";"))
	while true:
		if items.is_empty():
			items = await _watch()
			if items.is_empty():
				break
		var item: String = items.pop_front()
		var v := item.split(",")
		if v[0] == "sun":                          # a property of the sun for the pictures after it: sun,shadow_normal_bias,3
			day.sun.set(v[1], float(v[2]))
			continue
		WorldOrigin.pinned = true
		var tile := Vector2i(int(v[1]), int(v[2]))
		if WorldOrigin.tile != tile:
			w.clear()
			WorldOrigin.tile = tile
		cam.position = Vector3(float(v[3]), float(v[4]), float(v[5]))
		cam.rotation_degrees = Vector3(float(v[7]), float(v[6]), 0)
		cam.fov = float(v[8])
		if v.size() > 9:
			day.hour = float(v[9])
		w.focus = cam.position
		var t0 := Time.get_ticks_msec()
		await w.load_now(1e9)
		while FarWood.waiting() > 0:
			await get_tree().process_frame
		for i in 30 + 40 * mini(blades, 1):
			await get_tree().process_frame
		get_viewport().disable_3d = false
		day.env.background_mode = Environment.BG_SKY
		for i in 3:
			await RenderingServer.frame_post_draw
		get_window().get_texture().get_image().save_png("%s/%s_%s.png" % [Game.option("out", "/tmp/shots"), Game.option("tag", "w"), v[0]])
		print("PICTURE %s: %.2f million triangles, %d draws, card %d MB, loaded in %.1f s" % [v[0], Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1e6,
				Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME), Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576, (Time.get_ticks_msec() - t0) / 1000.0])
		await _variants(v[0])
		if int(Game.option("time", "0")) > 0:
			await _clock(v[0], int(Game.option("time")))
		get_viewport().disable_3d = true
		day.env.background_mode = Environment.BG_COLOR
	get_tree().quit()


func _watch() -> Array:
	var file := Game.option("watch")
	if file == "":
		return []
	while not FileAccess.file_exists(file):
		await get_tree().create_timer(0.3).timeout
	var list := FileAccess.get_file_as_string(file).strip_edges()
	DirAccess.remove_absolute(file)
	for f: String in ["mountain.gdshaderinc", "terrain.gdshader", "far.gdshader", "grass.gdshader"]:
		var code := FileAccess.get_file_as_string("res://shaders/" + f)
		var r := load("res://shaders/" + f)
		if r.code != code:
			r.code = code
	return Array(list.split(";", false))


## The same view with other numbers in the shaders (`files`), without loading again: --variants="a:WOOD_SOFT=2.5,WOOD_ROUND=0.8;b:..."
func _variants(what: String) -> void:
	var list := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--variants="):
			list = a.substr(11)
	if list == "":                           # or from a file beside the pictures, which can still change while the run waits for its turn
		list = FileAccess.get_file_as_string("%s/variants.txt" % Game.option("out", "/tmp/shots")).strip_edges()
	if list == "":
		return
	var files := ["tree.gdshaderinc", "terrain.gdshader", "far.gdshader"].map(func(f: String) -> Resource: return load("res://shaders/" + f))
	var was := files.map(func(f: Resource) -> String: return f.code)
	for one in list.split(";", false):
		var code := was.duplicate()
		for set in one.get_slice(":", 1).split(",", false):
			var r := RegEx.create_from_string("(const \\w+ %s = )[^;]+;" % set.get_slice("=", 0))
			var there := false
			for k in files.size():
				if r.search(code[k]):
					there = true
					code[k] = r.sub(code[k], "${1}%s;" % set.get_slice("=", 1).replace("|", ","))
			if not there:
				push_error("no such number: " + set)
		for k in files.size():
			if files[k].code != code[k]:
				files[k].code = code[k]
		for i in 20:
			await RenderingServer.frame_post_draw
		get_window().get_texture().get_image().save_png("%s/%s_%s_%s.png" % [Game.option("out", "/tmp/shots"), Game.option("tag", "w"), what, one.get_slice(":", 0)])
	for k in files.size():
		if files[k].code != was[k]:
			files[k].code = was[k]
	for i in 20:
		await RenderingServer.frame_post_draw


## What a frame of this view takes: the whole frame and the card's part of it, without vertical sync
func _clock(what: String, n: int) -> void:
	var v := get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(v, true)
	for i in mini(60, 2 * n):
		await get_tree().process_frame
	var all := PackedFloat32Array()
	var card := PackedFloat32Array()
	var t := Time.get_ticks_usec()
	for i in n:
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		all.append((now - t) / 1000.0)
		t = now
		card.append(RenderingServer.viewport_get_measured_render_time_gpu(v))
	all.sort()
	card.sort()
	print("TIME %s: %d frames, middle %.2f ms, worst 1 %% from %.2f ms; card %.2f ms, worst 1 %% from %.2f ms" % [what, n, all[n / 2], all[int(n * 0.99)], card[n / 2], card[int(n * 0.99)]])
