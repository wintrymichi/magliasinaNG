extends Node3D
## Pictures of the map from any height without car, game or menu: the far woods and their shadows, before and after a change.
##   xvfb-run godot --path godot/game res://tests/far_wood_look.tscn -- --packages=<f> --out=/tmp/shots --tag=x --size=1100x700 --clouds=0 \
##       "--list=air,27,47,100,1786,-200,25,-24,68[,hour[,count]]"
## Each: name, tile x and y, place in the tile, turned and tilted in degrees, opening angle, hour. It prints what the picture takes: triangles and draws.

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
	var w := TicinoWorld.new()
	w.index.load_from([Game.option("packages")])
	w.set_view([6, 8, 10][Graphics.get_option("view")])
	add_child(w)
	w.set_detail([0.6, 1.0, 1.6][Graphics.get_option("detail")])
	w.set_plants(0, 0, 0)
	var cam := Camera3D.new()
	cam.far = 60000
	add_child(cam)
	cam.make_current()
	for item in list.split(";"):
		var v := item.split(",")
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
		for i in 30:
			await get_tree().process_frame
		get_viewport().disable_3d = false
		for i in 3:
			await RenderingServer.frame_post_draw
		get_window().get_texture().get_image().save_png("%s/%s_%s.png" % [Game.option("out", "/tmp/shots"), Game.option("tag", "w"), v[0]])
		print("PICTURE %s: %.2f million triangles, %d draws, card %d MB, loaded in %.1f s" % [v[0], Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1e6,
				Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME), Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576, (Time.get_ticks_msec() - t0) / 1000.0])
		get_viewport().disable_3d = true
	get_tree().quit()
