extends Node
## Pictures of railings at places of the map, without the car's camera; for the same views before and after:
##   xvfb-run godot --path godot/game res://tests/rails_spot.tscn -- --packages=<folder> --spots="name:x,y,z,tx,ty,tz;..." --out=<folder> [--rails=old] [--tag=a]
## x and y metres of the packages' map (tile * 384, y to the north); z about the height of the road, the eye is 1.5 m over it.


func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var px := Game.option("size", "1280x720").split("x")
	get_window().size = Vector2i(int(px[0]), int(px[1]))
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	get_viewport().disable_3d = true
	await g.ready_to_drive
	var cam := Camera3D.new()
	cam.far = 30000.0
	cam.fov = float(Game.option("fov", "60"))
	add_child(cam)
	for s in Game.option("spots").split(";", false):
		var v := s.get_slice(":", 1).split_floats(",")
		var m := Vector2(v[0], v[1])
		var tile := Vector2i((m / WorldOrigin.TILE_M).floor())
		var p := m - Vector2(tile) * WorldOrigin.TILE_M
		get_viewport().disable_3d = true
		g.jump_to({"name": "spot", "race": true, "tile": tile, "p": Vector3(p.x, v[2] + 1.0, -p.y), "yaw": atan2(v[0] - v[3], v[4] - v[1])}, true)
		await g.ready_to_drive
		await g.world.load_now(900.0)
		for i in 20:
			await get_tree().physics_frame
		var eye := WorldOrigin.to_scene(tile, Vector3(p.x, v[2] + 1.5, -p.y))
		var under := g.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(eye + Vector3(0, 1.5, 0), eye - Vector3(0, 6, 0), 1, [g.car.get_rid()]))
		if under:
			eye.y = under.position.y + 1.5
		g.car.visible = false
		for c in g.find_children("*", "CanvasLayer", true, false):
			c.visible = false
		cam.make_current()
		cam.position = eye
		cam.look_at(eye + Vector3(v[3] - v[0], v[5] - v[2] - 0.9, v[1] - v[4]))
		get_viewport().disable_3d = false
		for i in 5:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_window().get_texture().get_image().save_png("%s/%s_%s.png" % [Game.option("out", "/tmp"), s.get_slice(":", 0), Game.option("tag", "a")])
		print("drawn ", s.get_slice(":", 0), " ", under.get("position", "no ground"))
	get_tree().quit()
