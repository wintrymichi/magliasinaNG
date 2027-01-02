extends Node3D
## Pictures of the traffic's vehicles without a map.  xvfb-run godot --path godot/game res://tests/traffic_look.tscn -- --out=<folder> [--near=<kind> --night=1 --level=1]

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
	var paint := [0, 5, 2, 1, 4, 0, 3, 18, 16, 17, 20]
	RenderingServer.render_loop_enabled = false
	for shot: Array in [] if Game.option("near") != "" or Game.option("night") != "" else [["front", 0, 0.65], ["back", 0, PI - 0.6], ["side", 0, PI / 2], ["level1", 1, 0.65], ["level2", 2, 0.65]]:
		for c in holder.get_children():
			c.free()
		var x := 0.0
		for k in TrafficKinds.ALL.size():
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
	# each kind from near by, front and back; --night=1: with its lamps on, --dent=1: the second one hit twice
	var night := Game.option("night") != ""
	if night:
		sun.light_energy = 0.02
		env.environment.background_mode = Environment.BG_COLOR
		env.environment.background_color = Color(0.01, 0.012, 0.02)
		env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		env.environment.ambient_light_color = Color(0.5, 0.55, 0.7)
		env.environment.ambient_light_energy = 0.12
		env.environment.glow_enabled = true
		RenderingServer.global_shader_parameter_set("lamps", 1.0)
	for near: int in [int(Game.option("near"))] if Game.option("near") != "" else range(TrafficKinds.ALL.size()):
		for c in holder.get_children():
			c.free()
		var long: float = TrafficKinds.ALL[near].long
		var paint_ := [[5, 0], [4, 0], [0, 6], [2, 1], [3, 8], [0, 2], [0, 4], [18, 18], [16, 16], [17, 17], [20, 19]][near] as Array
		for k in 2:
			var one := MultiMeshInstance3D.new()
			var hurt := k == 1 and Game.option("dent") != ""
			one.multimesh = TrafficBodies.one_of(TrafficModels.dented(near, [[Vector3(0.4, 0.6, long * 0.47), Vector3(0, 0, -0.35)], [Vector3(-0.8, 0.7, 0.2), Vector3(0.25, 0, 0)]]) if hurt else TrafficModels.meshes[near][int(Game.option("level", "0"))],
					paint_[k], 8.0 * (123456 + 1000000 * k) + (1.0 if night else 0.0), 0.0)
			one.transform = Transform3D(Basis(Vector3.UP, [PI - 0.6, 0.55][k]), Vector3((k - 0.5) * long * 0.85, 0, 0))
			holder.add_child(one)
		cam.position = Vector3(0, 0.6 + long * 0.26, 1.0 + long * (2.0 if long < 10.0 else 2.3))
		cam.look_at(Vector3(0, TrafficKinds.ALL[near].high * 0.45, 0))
		RenderingServer.render_loop_enabled = true
		for i in 3:
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(out.path_join("near_%s%s.png" % [TrafficKinds.ALL[near].name, "_night" if night else ""]))
		RenderingServer.render_loop_enabled = false
	get_tree().quit()
