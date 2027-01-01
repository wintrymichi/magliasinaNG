extends Node
## What stands in the way at one place of a race: rays over the road's width, what they hit, and pictures from the driver's place and
## from above (with xvfb-run).
##   xvfb-run godot --path godot/game res://tests/race_spot.tscn -- --packages=<f> --times=<folder> --race=001 --at=1253 [--out=/tmp/shots]


func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	get_window().size = Vector2i(1280, 720)
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	var line := g.trial.line
	g.trial.stop()
	var s := float(Game.option("at"))
	var m := line.point(s - 12.0)
	var way := (line.point(s) - m).normalized()
	var tile := Vector2i((m / WorldOrigin.TILE_M).floor())
	var p := m - Vector2(tile) * WorldOrigin.TILE_M
	g.jump_to({"name": "spot", "race": true, "tile": tile, "p": Vector3(p.x, line.height(s) + 12.0, -p.y), "yaw": atan2(-way.x, way.y)}, true)
	await g.ready_to_drive
	get_viewport().disable_3d = true
	await g.world.load_now(700.0)
	for i in 120:
		await get_tree().physics_frame
	var space := g.get_world_3d().direct_space_state
	var car := g.car.global_transform
	printerr("car at %s, up %.2f, line height %.1f" % [car.origin, car.basis.y.y, line.height(s)])
	for up: float in [0.3, 0.6, 1.0, 1.4]:
		for side: float in [-1.6, -0.8, 0.0, 0.8, 1.6]:
			var a := car * Vector3(side, up, 0)
			var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(a, car * Vector3(side, up, -24.0), 7, [g.car.get_rid()]))
			if hit:
				printerr("%.1f m up, %.1f m aside: after %.1f m %s, normal %s, %s %s" % [up, side, a.distance_to(hit.position), g.world.ground_name(hit.collider, hit.position),
						hit.normal.snapped(Vector3.ONE * 0.01) * car.basis, hit.collider.get_meta_list(), hit.collider.collision_layer])
	if Game.option("out") != "":
		get_viewport().disable_3d = false
		var cam := Camera3D.new()
		cam.far = 3000.0
		add_child(cam)
		cam.make_current()
		for v: Array in [["low", Vector3(0, 1.6, 2), Vector3(0, 0.6, -12)], ["high", Vector3(0, 22, 6), Vector3(0, 0, -10)]]:
			cam.global_position = car * v[1]
			cam.look_at(car * v[2])
			for f in 3:
				await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_window().get_texture().get_image().save_png("%s/spot_%s_%d_%s.png" % [Game.option("out"), Game.option("race"), s, v[0]])
	get_tree().quit()
