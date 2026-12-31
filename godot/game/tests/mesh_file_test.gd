extends SceneTree
## MeshFile against Godot's own reader, for the houses of some tiles and every small model.
##   godot --headless --path godot/game --script res://tests/mesh_file_test.gd -- <zone.pck> [<more>]


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		ProjectSettings.load_resource_pack(a)
	var bad := 0
	var seen := 0
	var slow := 0
	for z in DirAccess.get_directories_at("res://zones"):
		var files := Array(DirAccess.get_files_at("res://zones/%s/mesh" % z)).filter(func(f: String) -> bool:
			return f.ends_with("_0.res") and (f.begins_with("free.") or ".bld_m3_0" in f or ".props_osm" in f or ".walls_1" in f))
		for f: String in files.slice(0, 140):
			var path := "res://zones/%s/mesh/%s" % [z, f]
			var t0 := Time.get_ticks_usec()
			var mine := MeshFile.read(path)
			slow = maxi(slow, Time.get_ticks_usec() - t0)
			var m: ArrayMesh = load(path)
			seen += 1
			var why := "" if mine.size() == m.get_surface_count() else "%d surfaces of %d" % [mine.size(), m.get_surface_count()]
			for s in m.get_surface_count() if why == "" else 0:
				var a := m.surface_get_arrays(s)
				for k in Mesh.ARRAY_MAX:
					if k == Mesh.ARRAY_INDEX and a[k] == null:
						continue
					if (a[k] == null) != (mine[s][k] == null):
						why = "array %d is %s" % [k, "missing" if mine[s][k] == null else "too much"]
					elif a[k] != null and a[k].size() != mine[s][k].size():
						why = "array %d has %d of %d" % [k, mine[s][k].size(), a[k].size()]
					elif a[k] != null:
						for i in range(0, a[k].size(), 7):
							var d: Variant = a[k][i] - mine[s][k][i]
							var off: float = absf(d) if d is float or d is int else (absf(d.r) + absf(d.g) + absf(d.b) if d is Color else d.length())
							if off > 0.002:
								why = "array %d at %d: %s, not %s" % [k, i, mine[s][k][i], a[k][i]]
			if why != "":
				bad += 1
				if bad < 6:
					print("FAIL ", f, ": ", why)
	print("%d meshes, %d wrong, slowest %.1f ms" % [seen, bad, slow / 1000.0])
	quit(1 if bad or seen == 0 else 0)
