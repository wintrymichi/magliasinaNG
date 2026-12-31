extends Node
## Pictures of the running game.
##   xvfb-run godot --path godot/game res://tests/shots.tscn -- --spawn=magliaso --out=/tmp/shots --tag=m
## --size=960x540 for a full zone in the cloud: the software renderer runs out of memory at the full size.
## With --cam=x,y,z,yaw,pitch[,fov] (from the spawn's tile corner, degrees) one more picture from there, without the car's camera.


func _ready() -> void:
	_run.call_deferred()


func _shot(name: String) -> void:
	for f in 4:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	var img := get_window().get_texture().get_image()
	img.save_png("%s/%s_%s.png" % [Game.option("out", "/tmp/shots"), Game.option("tag", "shot"), name])


func _run() -> void:
	var px := Game.option("size", "1600x900").split("x")
	get_window().size = Vector2i(int(px[0]), int(px[1]))
	var g: Game = load("res://scenes/main.tscn").instantiate()
	add_child(g)
	await g.ready_to_drive
	g.daylight.env.background_mode = Environment.BG_COLOR
	get_viewport().disable_3d = true          # quick frames while it loads (the cloud draws one a second)
	await g.world.load_now(1e9)
	get_viewport().disable_3d = false
	g.daylight.env.background_mode = Environment.BG_SKY
	for i in 30:
		await get_tree().physics_frame
	print("draws %d, triangles %.2f M, nodes %d, worst add %.1f ms %s, video memory %.0f MB" % [
			Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
			Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1e6, g.world.loaded.size(),
			g.world.stats.worst_add_ms, g.world.stats.worst_kind,
			Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1e6])
	print("car %s on %s" % [g.car.global_position, g.car.wheels.map(func(w: Tyre) -> String: return w.ground)])
	await _shot("chase")
	var c := Game.option("cam")
	if c != "":
		var v := c.split_floats(",")
		var cam := Camera3D.new()
		cam.far = 30000
		cam.fov = v[5] if v.size() > 5 else 60.0
		cam.position = WorldOrigin.to_scene(g._safe.tile, Vector3(v[0], v[1], v[2]))
		cam.rotation_degrees = Vector3(v[4], v[3], 0)
		add_child(cam)
		cam.make_current()
		await _shot("cam")
	get_tree().quit()
