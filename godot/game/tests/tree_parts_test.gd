extends Node
## Every tree model must come apart: triangles and size stay the same, and there are logs, boughs and a stump.
##   godot --headless --path godot/game res://tests/tree_parts_test.tscn -- <packs or folders with .res files>


func _ready() -> void:
	var files := {}
	for a in OS.get_cmdline_user_args():
		if a.ends_with(".pck"):
			ProjectSettings.load_resource_pack(a)
		else:
			for f in DirAccess.get_files_at(a):
				if f.ends_with("_0.res"):
					files[a.path_join(f)] = true
	_look("res://", files)
	var fails := 0
	var slow := 0.0
	for path: String in files:
		var m: Mesh = load(path)
		var leafy: Array[bool] = []
		var names := []
		for s in m.get_surface_count():
			leafy.append(TreeParts.is_leafy(m, s))
			var t := m.surface_get_material(s)
			names.append(("%s " % t.resource_path.get_file() if t else "- ") + ("leaves" if leafy[-1] else "wood"))
		var t0 := Time.get_ticks_usec()
		var arrays := MeshFile.read(path)
		for s in m.get_surface_count():
			var real := m.surface_get_arrays(s)
			for k in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_INDEX, Mesh.ARRAY_CUSTOM0]:
				if arrays.size() <= s or arrays[s][k] != real[k]:
					fails += 1
					printerr("FAIL %s: array %d of surface %d is read wrong" % [path, k, s])
		var t1 := Time.get_ticks_usec()
		var p: Dictionary = TreeParts.new()._make(arrays, leafy, hash(path)) if arrays else {}
		var ms := (Time.get_ticks_usec() - t1) / 1000.0
		slow = maxf(slow, ms)
		if p.is_empty():
			print("%-34s whole; %s" % [path.get_file(), names])
			fails += 1 if "tree_" in path.get_file() and not "pot" in path else 0
			continue
		var all := 0
		for a in arrays:
			all += a[Mesh.ARRAY_INDEX].size() / 3
		var mine := 0
		var box := AABB(p.axis[0], Vector3.ZERO)
		var list := [p.feet[0].stump.mesh, p.feet[0].log.mesh]
		for l in p.logs:
			list.append(l.mesh)
		for b in p.boughs:
			list.append(b.mesh)
		for q: ArrayMesh in list:
			for s in q.get_surface_count():
				mine += q.surface_get_array_index_len(s) / 3
			if q.get_surface_count():
				box = box.merge(q.get_aabb())
		var ok: bool = mine >= all and mine < all + 14000 and p.thick[4] > (0.004 if path.get_file().get_slice("_", 0) in ["bramble", "hazel", "laurel"] else 0.03) and box.size.distance_to(m.get_aabb().size) < 0.3
		fails += 0 if ok else 1
		print("%s %-34s %.1f m, logs %d, boughs %d, triangles %d of %d, trunk %.2f m at 1 m, %.0f ms; %s" % ["ok  " if ok else "FAIL", path.get_file(), p.tall, p.logs.size(), p.boughs.size(), mine, all, p.thick[4], ms, names])
	print("%d models, slowest %.0f ms" % [files.size(), slow])
	fails += 1 if files.is_empty() else 0
	print("FAILED: %d" % fails if fails else "all passed")
	get_tree().quit(1 if fails else 0)


func _look(dir: String, files: Dictionary) -> void:
	for f in ResourceLoader.list_directory(dir):
		if f.ends_with("/"):
			if not f.begins_with("tiles") and not f.begins_with("addons"):
				_look(dir.path_join(f), files)
		elif f.ends_with("_0.res") and not f.begins_with("far.") and ("tree" in f or "palm" in f or "oak" in f or "electric" in f and not "tiles" in dir or "/trees/mesh" in dir):
			files[dir.path_join(f)] = true
