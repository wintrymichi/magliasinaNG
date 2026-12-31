extends Node3D
## Pictures of the traffic's vehicles without a map.  xvfb-run godot --path godot/game res://tests/traffic_look.tscn -- --out=<folder>

func _ready() -> void:
	TrafficModels.load_all()
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	var sky := Sky.new()
	sky.sky_material = ProceduralSkyMaterial.new()
	env.environment.sky = sky
	env.environment.background_mode = Environment.BG_SKY
	env.environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.environment.ssao_enabled = true
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, 35, 0)
	sun.shadow_enabled = true
	sun.light_energy = 1.3
	add_child(sun)
	var floor_ := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(200, 200)
	floor_.mesh = plane
	var grey := StandardMaterial3D.new()
	grey.albedo_color = Color(0.33, 0.33, 0.34)
	floor_.material_override = grey
	add_child(floor_)
	var cam := Camera3D.new()
	cam.fov = 28
	add_child(cam)
	var out := Game.option("out", "/tmp")
	var holder := Node3D.new()
	add_child(holder)
	var paint := [0, 5, 2, 1, 4, 0, 3, 11]
	RenderingServer.render_loop_enabled = false
	for shot: Array in [] if Game.option("near") != "" else [["front", 0, 0.65], ["back", 0, PI - 0.6], ["side", 0, PI / 2], ["level1", 1, 0.65], ["level2", 2, 0.65]]:
		for c in holder.get_children():
			c.free()
		var x := 0.0
		for k in 8:
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.use_colors = true
			mm.use_custom_data = true
			mm.mesh = TrafficModels.meshes[k][shot[1]]
			mm.instance_count = 1
			mm.set_instance_transform(0, Transform3D(Basis(Vector3.UP, PI + shot[2]), Vector3((k % 4 - 1.5) * 5.4 * (1.0 if k < 4 else 1.7), 0, -(k / 4) * 11.0 + 5.0)))
			mm.set_instance_color(0, Color(paint[k], (1 if k % 2 else 0) + 8.0 * (123456 + 1000000 * (k % 2)), 0, 0))
			mm.set_instance_custom_data(0, Color(0, 0, 0, 0))
			var mi := MultiMeshInstance3D.new()
			mi.multimesh = mm
			holder.add_child(mi)
		cam.position = Vector3(0, 5.0, 24)
		cam.look_at(Vector3(0, 0.6, -3))
		RenderingServer.render_loop_enabled = true
		for i in 3:
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(out.path_join("models_%s.png" % shot[0]))
		RenderingServer.render_loop_enabled = false
	# one kind from near by, with its driver and its plates
	var near := int(Game.option("near", "1"))
	for c in holder.get_children():
		c.free()
	for k in 2:
		var one := MultiMeshInstance3D.new()
		one.multimesh = TrafficBodies.one_of(TrafficModels.meshes[near][0], [5, 0][k], 8.0 * (123456 + 1000000 * k) if Game.option("dent") == "" else 8.0 * 123456 + 7.0, 0.0)
		if k == 1 and Game.option("dent") != "":
			one.multimesh.mesh = TrafficModels.dented(near, [[Vector3(0.4, 0.6, 2.0), Vector3(0, 0, -0.35)], [Vector3(-0.8, 0.7, 0.2), Vector3(0.25, 0, 0)]])
		one.transform = Transform3D(Basis(Vector3.UP, [PI - 0.6, 0.55][k]), Vector3(k * 3.6 - 1.8, 0, 0))
		holder.add_child(one)
	cam.position = Vector3(0, 1.7, 9.5)
	cam.look_at(Vector3(0, 0.7, 0))
	RenderingServer.render_loop_enabled = true
	for i in 3:
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(out.path_join("models_near.png"))
	get_tree().quit()
