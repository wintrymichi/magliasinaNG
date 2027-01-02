extends SceneTree
## Rails of godot/rails/make_rails.py -> res://rails/mesh/<name>_<level>.res. Needs no graphics card:
##   godot --headless --path godot/game -s res://tools/build_rails.gd -- --from=<folder of .json files>


func _init() -> void:
	var from := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--from="):
			from = a.get_slice("=", 1)
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://rails/mesh"))
	for f in DirAccess.get_files_at(from):
		if not f.ends_with(".json"):
			continue
		var h: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(from.path_join(f)))
		var r := PackedFloat32Array(h.rows)
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for i in range(0, r.size(), 9):
			st.set_normal(Vector3(r[i + 3], r[i + 4], r[i + 5]).normalized())
			st.set_uv(Vector2(r[i + 6], r[i + 7]))
			st.set_color(Color(r[i + 8], r[i + 8], r[i + 8]))
			st.add_vertex(Vector3(r[i], r[i + 1], r[i + 2]))
		for i: float in h.index:
			st.add_index(int(i))
		st.generate_tangents()                 # the kind of mesh that DrawAhead makes ready for world_opaque
		var to := "res://rails/mesh/%s.res" % f.get_basename()
		var err := ResourceSaver.save(st.commit(), to, ResourceSaver.FLAG_COMPRESS)
		print(to, " ", h.index.size() / 3, " ", error_string(err))
	quit()
