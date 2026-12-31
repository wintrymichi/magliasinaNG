extends SceneTree
## Patches of godot/trees/make_grass.py -> res://trees/grass/<name>_<level>.res. Needs no graphics card:
##   godot --headless --path godot/game -s res://tools/build_grass.gd -- --from=<folder of .patch files>


func _init() -> void:
	var from := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--from="):
			from = a.get_slice("=", 1)
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://trees/grass"))
	for f in DirAccess.get_files_at(from):
		if not f.ends_with(".patch"):
			continue
		var raw := FileAccess.get_file_as_bytes(from.path_join(f))
		var hl := raw.decode_u32(0)
		var h: Dictionary = JSON.parse_string(raw.slice(4, 4 + hl).get_string_from_utf8())
		var base := 4 + hl
		var n := int(h.verts)
		var floats := func(k: String, m: int) -> PackedFloat32Array:
			return raw.slice(base + int(h[k]), base + int(h[k]) + n * m * 4).to_float32_array()
		var pos: PackedFloat32Array = floats.call("pos", 3)
		var side: PackedFloat32Array = floats.call("side", 3)
		var nor: PackedFloat32Array = floats.call("normal", 3)
		var col: PackedFloat32Array = floats.call("color", 4)
		var along: PackedFloat32Array = floats.call("along", 1)
		var v := PackedVector3Array()
		var nn := PackedVector3Array()
		var c := PackedColorArray()
		var s4 := PackedFloat32Array()
		for i in n:
			v.append(Vector3(pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]))
			nn.append(Vector3(nor[i * 3], nor[i * 3 + 1], nor[i * 3 + 2]).normalized())
			c.append(Color(col[i * 4], col[i * 4 + 1], col[i * 4 + 2], col[i * 4 + 3]))
			s4.append_array([side[i * 3], side[i * 3 + 1], side[i * 3 + 2], along[i]])
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = v
		arr[Mesh.ARRAY_NORMAL] = nn
		arr[Mesh.ARRAY_COLOR] = c
		arr[Mesh.ARRAY_CUSTOM0] = floats.call("root", 4)
		arr[Mesh.ARRAY_CUSTOM1] = s4
		arr[Mesh.ARRAY_INDEX] = raw.slice(base + int(h.index), base + int(h.index) + int(h.indices) * 4).to_int32_array()
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr, [], {},
				Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT | Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT)
		var err := ResourceSaver.save(m, "res://trees/grass/%s_%d.res" % [h.name, int(h.level)], ResourceSaver.FLAG_COMPRESS)
		print(f, " ", int(h.indices) / 3, " triangles ", error_string(err))
	quit()
