extends Node
## One place without the whole map, made for the windows at night: only the tiles within --reach. Pictures at several hours.
##   xvfb-run godot --path godot/game res://tests/windows_look.tscn -- --packages=<f> --tile=35,17 --reach=120 --list="hour=22/cam=100,2,-200,0,0,60;hour=3"
## --night=1 lights the street lamps, --lit=0 is for pictures by day, --lamps=1 lists the lamps, --heights=x,z,.. and --roof=x0,z0,x1,z1,step measure.


func _ready() -> void:
	var wh := Game.option("size", "1280x720").split("x")
	get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	get_viewport().disable_3d = true
	var w := TicinoWorld.new()
	add_child(w)
	w.index.load_from([Game.option("packages")])
	var at := Game.option("tile").split_floats(",")
	var day := Daylight.new()
	day.hour = 22.0
	add_child(day)
	Surfaces.setup()
	WorldOrigin.reset(Vector2i(int(at[0]), int(at[1])))
	w.focus = Vector3(192, 300, -192)
	var cam := Camera3D.new()
	cam.far = 30000
	add_child(cam)
	cam.make_current()
	await w.load_now(float(Game.option("reach", "120")))
	print("loaded %d, %d MB" % [w.loaded.size(), OS.get_static_memory_usage() / 1048576])
	for i in 5:
		await get_tree().physics_frame
	RenderingServer.global_shader_parameter_set("lamps", float(Game.option("lit", "1")))
	if Game.option("find") != "":                 # where the meshes of a name are
		for m: MeshInstance3D in w.find_children("*", "MeshInstance3D", true, false):
			if m.mesh and m.mesh.resource_path.contains(Game.option("find")):
				print("found %s: middle %s, size %s" % [m.mesh.resource_path.get_file(), m.global_transform * m.mesh.get_aabb().get_center(), m.mesh.get_aabb().size])
	if Game.option("lamps") != "":               # every lamp of the map within the tiles
		for k: String in w.loaded:
			var l: PackedFloat32Array = w.loaded[k].get_meta("lights", PackedFloat32Array())
			for i in range(0, l.size(), 7):
				print("lamp %s %s range %.1f" % [w.loaded[k].position + Vector3(l[i], l[i + 1], l[i + 2]), k, l[i + 6]])
	if Game.option("roof") != "":                # x0,z0,x1,z1,step: where there is a roof overhead: height of the ground, and up to it
		var r := Game.option("roof").split_floats(",")
		var space := w.get_world_3d().direct_space_state
		for z in range(int(r[1]), int(r[3]), int(r[4])):
			var row := ""
			for x in range(int(r[0]), int(r[2]), int(r[4])):
				var low := float(Game.option("ground", "274"))
				var g := space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(x, low + 3.0, z), Vector3(x, low - 6.0, z)))
				var from := Vector3(x, (g.position.y if g else low) + 1.0, z)
				var up := space.intersect_ray(PhysicsRayQueryParameters3D.create(from, from + Vector3.UP * 12.0))
				row += "%5.1f" % (up.position.y - from.y + 1.0) if up else "    ."
			print("z %d %s" % [z, row])
	if Game.option("heights") != "":             # x,z,x,z..: of the ground
		var h := Game.option("heights").split_floats(",")
		for i in range(0, h.size(), 2):
			var hit := w.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(h[i], 500, h[i + 1]), Vector3(h[i], 200, h[i + 1])))
			print("Vector3(%.1f, %.2f, %.1f)" % [h[i], hit.position.y if hit else 0.0, h[i + 1]])
	if Game.option("count") != "":
		_count(w)
	if Game.option("night") != "":               # the street lamps too
		var n_l := NightLights.new()
		n_l.world = w
		n_l.car = Node3D.new()
		add_child(n_l.car)
		n_l.car.position = Vector3(0, -500, 0)
		add_child(n_l)
		n_l.set_on(true)
	get_viewport().disable_3d = false
	var n := 0
	var list := "day"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--list="):
			list = a.substr(7)
	for item in list.split(";"):
		for part in item.split("/"):
			if part.begins_with("cam="):
				var v := part.substr(4).split_floats(",")
				var q := PhysicsRayQueryParameters3D.create(Vector3(v[0], 3000, v[2]), Vector3(v[0], -100, v[2]), 1)
				var hit := w.get_world_3d().direct_space_state.intersect_ray(q)
				cam.position = Vector3(v[0], v[1] + (hit.position.y if hit else 0.0), v[2])       # height over what lies there
				print("camera ", cam.position)
				cam.rotation_degrees = Vector3(v[4], v[3], 0)
				cam.fov = v[5]
			elif Graphics.OPTIONS.has(part.get_slice("=", 0)):
				Graphics.set_option(part.get_slice("=", 0), int(part.get_slice("=", 1)), false)
			elif "=" in part:
				day.set_indexed(part.get_slice("=", 0), str_to_var(part.get_slice("=", 1)))
		for i in 4:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_window().get_texture().get_image().save_png("%s/%s_%d.png" % [Game.option("out", "/tmp/shots"), Game.option("tag", "win"), n])
		print("picture %d, sun %s, shadows %s to %d m, sine %.3f" % [n, day.sun.light_energy, day.sun.shadow_enabled, day.sun.directional_shadow_max_distance, day.sun.global_basis.z.y])
		n += 1
	get_tree().quit()


## What the houses near the middle are made of: triangles by material.
func _count(w: Node) -> void:
	var sum := {}
	for n: MeshInstance3D in w.find_children("*", "MeshInstance3D", true, false):
		var m := n.mesh as ArrayMesh
		if m == null or not m.has_meta("parts"):
			continue
		var parts: Array = m.get_meta("parts")
		for s in m.get_surface_count():
			var mat := m.surface_get_material(s) as ShaderMaterial
			var table: Texture2D = mat.get_shader_parameter("table") if mat else null
			if table == null or not table.has_meta("names"):
				continue
			for i in range(0, parts[s].size(), 3):
				var name_: String = table.get_meta("names")[parts[s][i]]
				sum[name_] = sum.get(name_, 0) + parts[s][i + 2] / 3
	var names: Array = sum.keys()
	names.sort_custom(func(a: String, b: String) -> bool: return sum[a] > sum[b])
	for k: String in names:
		print("made of %s %d" % [k, sum[k]])
