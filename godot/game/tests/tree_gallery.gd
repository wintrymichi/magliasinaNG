extends Node3D
## Pictures of the trees of the game, every kind side by side, from several distances with the same size in the picture, to compare
## the detail levels: res://tests/tree_gallery.tscn -- --out=<folder> [--species=a,b] [--at=14,45,90,126,170]
## --real: without the zoom, as seen from a car.

func _ready() -> void:
	var opt := {"out": "user://", "at": "16,45,90,126,170", "species": "chestnut,oak,beech,birch,robinia,spruce,larch,palm"}
	for a in OS.get_cmdline_user_args():
		opt[a.trim_prefix("--").get_slice("=", 0)] = a.get_slice("=", 1)
	TreeLibrary.setup()
	if opt.has("time"):                 # under the game's own sky, 0 to 6 as in the menu
		add_child(load("res://world/daylight.gd").new())
		Graphics.set_option("time", int(opt.time), false)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_SKY
	env.environment.sky = Sky.new()
	env.environment.sky.sky_material = ProceduralSkyMaterial.new()
	env.environment.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	if not opt.has("time"):
		add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, 50, 0)
	sun.light_energy = 1.6
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 260
	if not opt.has("time"):
		add_child(sun)
	var ground := MeshInstance3D.new()
	ground.mesh = PlaneMesh.new()
	ground.mesh.size = Vector2(900, 900)
	var gm := StandardMaterial3D.new()
	gm.albedo_color = Color(0.2, 0.25, 0.1)
	ground.material_override = gm
	add_child(ground)
	var cam := Camera3D.new()
	add_child(cam)
	cam.make_current()
	get_window().size = Vector2i(2560, 1100)
	var x := 0.0
	var spots := []
	for s: String in opt.species.split(","):
		for v: int in TreeLibrary.by_species[s] if opt.has("all") else [TreeLibrary.by_species[s][0]]:
			var w: float = TreeLibrary.all[v].width
			x += w * 0.5 + 0.5
			spots.append([v, x])
			x += w * 0.5 + 0.5
	for d: String in opt.at.split(","):
		var made := []
		for e in spots:
			var t: Dictionary = TreeLibrary.all[e[0]]
			for l in TreeLibrary.LEVELS + 2:
				var m := MultiMesh.new()
				m.transform_format = MultiMesh.TRANSFORM_3D
				m.use_custom_data = true
				var far: bool = l == TreeLibrary.LEVELS + 1
				var shade: bool = l == TreeLibrary.SHADE
				m.mesh = TreeLibrary._quad_mesh if far else TreeLibrary.meshes[e[0]][l]
				m.instance_count = 1
				# every tree stands at the wanted distance from the camera
				var a: float = (e[1] - x * 0.5) / float(d)
				m.set_instance_transform(0, Transform3D(Basis(), Vector3(sin(a), 0, -cos(a)) * float(d)))
				m.set_instance_custom_data(0, Color(0.37, t.layer, t.frame, t.height * 0.5) if far else Color(0.37, 0.0 if shade else TreeLibrary.SPANS[l], TreeLibrary.SPANS[-1] + 1.0 if shade else TreeLibrary.SPANS[l + 1] + 1.0, 0))
				m.custom_aabb = AABB(Vector3(-400, -5, -400), Vector3(800, 60, 800))
				var n := MultiMeshInstance3D.new()
				n.multimesh = m
				n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY if shade else (GeometryInstance3D.SHADOW_CASTING_SETTING_ON if far else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
				if far:
					n.material_override = TreeLibrary.far_material
				add_child(n)
				made.append(n)
		cam.position = Vector3(0, 0.0, 0)
		cam.fov = clampf(rad_to_deg(2.0 * atan(x * 0.5 / float(d) * 1100.0 / 2560.0)) * 1.05, 2, 75)
		rotation = Vector3.ZERO
		cam.look_at_from_position(Vector3(0, 2, 0), Vector3(0, 8, -float(d)))
		rotation_degrees.y = float(opt.get("turn", "0"))
		get_viewport().msaa_3d = Viewport.MSAA_4X
		for i in int(opt.get("frames", "6")):
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/gallery_%03d.png" % [opt.out, int(d)])
		for n in made:
			n.free()
	get_tree().quit()
