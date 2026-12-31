extends Node
## What the card is given at a place, counted without one: triangles and draws of everything whose distance lets it be drawn, all
## round and the most in one direction of 90 degrees. Things behind houses count too, shadows do not.
##   godot --headless --path godot/game res://tests/view_count.tscn -- --packages=<f> --spawn=lugano [--tile=36,16 --at=76,274,-221] [--only=house_looks] [--rows=20]

func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	if Game.option("at") != "":
		var t := Game.option("tile").split(",")
		var a := Game.option("at").split(",")
		await g.jump_to({"name": "here", "tile": Vector2i(int(t[0]), int(t[1])), "p": Vector3(float(a[0]), float(a[1]), float(a[2])), "yaw": 0.0})
	g.set_process(false)
	g.set_physics_process(false)
	g.car.freeze = true
	g.world.focus = g.car.global_position
	await g.world.load_now(1e9)
	Engine.max_fps = 60                      # by the clock: the grass and the finest levels come from workers
	await get_tree().create_timer(25.0).timeout
	while not g.world.levels.settled():
		await get_tree().process_frame
	var here: Vector3 = g.car.global_position
	var by := {}
	var all := [0, 0]
	var data := {}                           # shader -> draws, triangles, corners, MB of places, MB of the rest
	var way := []
	for i in 8:
		way.append([0, 0])
	for n: GeometryInstance3D in g.find_children("*", "GeometryInstance3D", true, false):
		var m: Mesh = null
		var times := 1
		if n is MeshInstance3D:
			m = n.mesh
		elif n is MultiMeshInstance3D and n.multimesh:
			m = n.multimesh.mesh
			times = n.multimesh.instance_count if n.multimesh.visible_instance_count < 0 else n.multimesh.visible_instance_count
		if m == null or times == 0 or not n.is_visible_in_tree() or not m is ArrayMesh:
			continue
		var b: AABB = n.global_transform * n.get_aabb()
		var d := b.get_center().distance_to(here)
		if d < n.visibility_range_begin or n.visibility_range_end > 0.0 and d >= n.visibility_range_end:
			continue
		var tris := 0
		for s in m.get_surface_count():
			var k: int = m.surface_get_array_index_len(s)
			tris += (k if k > 0 else m.surface_get_array_len(s)) / 3
		tris *= times
		var kind := "other"                  # its groups, else the first part of its file's name; and the level
		var of := n.get_groups().filter(func(q: StringName) -> bool: return q.begins_with("g_"))
		if not of.is_empty():
			kind = str(of[0])
			if "house_looks" in m.resource_path:
				kind += " LOOKS"
		elif m.resource_path != "":
			kind = m.resource_path.get_file().get_slice(".", 0).rstrip("0123456789_")
		if "." in m.resource_path.get_file().trim_suffix(".res"):
			kind += " " + m.resource_path.get_file().get_slice(".", 1).rstrip("0123456789_").left(14)
		kind += ", level " + m.resource_path.get_basename().right(1)
		if m.resource_path != "" and n is MeshInstance3D:
			var raw: Array = m.get("_surfaces")
			for s in m.get_surface_count():
				var mat := m.surface_get_material(s) as ShaderMaterial
				var e: Array = data.get_or_add(mat.shader.resource_path.get_file().get_basename() if mat and mat.shader else "none", [0, 0, 0, 0.0, 0.0])
				e[0] += 1
				e[1] += m.surface_get_array_index_len(s) / 3
				e[2] += m.surface_get_array_len(s)
				e[3] += raw[s].get("vertex_data", PackedByteArray()).size() / 1048576.0
				e[4] += raw[s].get("attribute_data", PackedByteArray()).size() / 1048576.0
		var row: Array = by.get_or_add(kind, [0, 0, 0])
		row[0] += tris
		row[1] += m.get_surface_count()
		row[2] += 1
		all[0] += tris
		all[1] += m.get_surface_count()
		var r := b.size.length() / 2.0
		var to := b.get_center() - here
		to.y = 0.0
		for i in 8:
			if d < r or absf(angle_difference(TAU * i / 8.0, atan2(to.x, -to.z))) < PI / 4.0 + asin(minf(r / maxf(to.length(), 0.1), 1.0)):
				way[i][0] += tris
				way[i][1] += m.get_surface_count()
	var ks := by.keys()
	ks.sort_custom(func(a: String, b: String) -> bool: return by[a][0] > by[b][0])
	print("COUNT at ", WorldOrigin.tile_at(here), " all round: %.2f million triangles, %d draws" % [all[0] / 1e6, all[1]])
	var most: Array = way.reduce(func(a: Array, b: Array) -> Array: return a if a[0] > b[0] else b)
	print("COUNT most in one direction: %.2f million, %d draws" % [most[0] / 1e6, most[1]])
	var part := Game.option("only")
	for k: String in ks.filter(func(k: String) -> bool: return part == "" or part in k).slice(0, int(Game.option("rows", "20"))):
		print("COUNT   %-44s %7.0f thousand, %5d draws, %5d meshes" % [k, by[k][0] / 1e3, by[k][1], by[k][2]])
	for k: String in data:
		var e: Array = data[k]
		print("COUNT   shader %-28s %6d draws, %6.0f thousand triangles, %6.0f thousand corners, %6.1f + %6.1f MB" % [k, e[0], e[1] / 1e3, e[2] / 1e3, e[3], e[4]])
	get_tree().quit()
