extends SceneTree
## The plants of godot/trees/make_plants.py -> res://trees/plants/<name>_<level>.res and surfaces.json (what each surface is):
##   godot --headless --path godot/game -s res://tools/build_plants.gd -- --from=<folder of .plant files>


func _init() -> void:
	var from := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--from="):
			from = a.substr(7)
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://trees/plants"))
	var names := {}
	for f in DirAccess.get_files_at(from):
		if not f.ends_with(".plant"):
			continue
		var raw := FileAccess.get_file_as_bytes(from.path_join(f))
		var base := 4 + raw.decode_u32(0)
		var head: Dictionary = JSON.parse_string(raw.slice(4, base).get_string_from_utf8())
		for l: int in head.levels.size():
			var mesh := ArrayMesh.new()
			var what := []
			for h: Dictionary in head.levels[l]:
				mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _arrays(raw, base, h))
				what.append(h.what)
			names["%s_%d" % [head.name, l]] = what
			ResourceSaver.save(mesh, "res://trees/plants/%s_%d.res" % [head.name, l], ResourceSaver.FLAG_COMPRESS)
		print(head.name, " ", head.levels.size())
	FileAccess.open("res://trees/plants/surfaces.json", FileAccess.WRITE).store_string(JSON.stringify(names, "\t") + "\n")
	quit()


func _arrays(raw: PackedByteArray, base: int, h: Dictionary) -> Array:
	var n := int(h.verts)
	var get_f := func(k: String, m: int) -> PackedFloat32Array:
		return raw.slice(base + int(h[k]), base + int(h[k]) + n * m * 4).to_float32_array()
	var pos: PackedFloat32Array = get_f.call("pos", 3)
	var nor: PackedFloat32Array = get_f.call("normal", 3)
	var uv: PackedFloat32Array = get_f.call("uv", 2)
	var col: PackedFloat32Array = get_f.call("color", 4)
	var V := PackedVector3Array()
	var N := PackedVector3Array()
	var U := PackedVector2Array()
	var C := PackedColorArray()
	for i in n:
		V.append(Vector3(pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]))
		N.append(Vector3(nor[i * 3], nor[i * 3 + 1], nor[i * 3 + 2]))
		U.append(Vector2(uv[i * 2], uv[i * 2 + 1]))
		var c := Color(col[i * 4], col[i * 4 + 1], col[i * 4 + 2], col[i * 4 + 3])
		C.append(c.linear_to_srgb() if h.what == "solid" else c)          # the world's shaders read their colours as sRGB
	var out := []
	out.resize(Mesh.ARRAY_MAX)
	out[Mesh.ARRAY_VERTEX] = V
	out[Mesh.ARRAY_NORMAL] = N
	out[Mesh.ARRAY_TANGENT] = get_f.call("tangent", 4)
	out[Mesh.ARRAY_TEX_UV] = U
	out[Mesh.ARRAY_COLOR] = C
	out[Mesh.ARRAY_INDEX] = raw.slice(base + int(h.index), base + int(h.index) + int(h.indices) * 4).to_int32_array()
	return out
