extends SceneTree
## Pictures of the car model: xvfb-run godot --path godot/game --script res://tests/car_look.gd -- <out folder>


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 720)
	# plain light: a --script test must not touch what uses an autoload, as Daylight does
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, -140, 0)
	sun.shadow_enabled = true
	root.add_child(sun)
	var we := WorldEnvironment.new()
	we.environment = Environment.new()
	we.environment.background_mode = Environment.BG_SKY
	we.environment.sky = Sky.new()
	we.environment.sky.sky_material = ProceduralSkyMaterial.new()
	root.add_child(we)
	var floor_mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(60, 60)
	floor_mi.mesh = pm
	floor_mi.material_override = CarBody._mat(Color(0.3, 0.3, 0.31), 0.9, 0)
	root.add_child(floor_mi)
	root.add_child(CarBody.new())
	var cam := Camera3D.new()
	cam.fov = 32
	root.add_child(cam)
	var i := 0
	for p: Vector3 in [Vector3(-5.2, 2.0, -6.2), Vector3(5.4, 2.2, 6.4), Vector3(-9, 1.0, 0)]:
		cam.look_at_from_position(p, Vector3(0, 0.65, 0))
		for f in 6:
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s/car_%d.png" % [OS.get_cmdline_user_args()[0], i])
		i += 1
	quit()
