extends Node
## What the game holds on the card, worked out from the sizes of pictures and meshes: needs no card, and knows no buffers of the engine
## itself (shadow maps, the picture's own). By folder, then the largest ones.
##   godot --headless --path godot/game res://tests/card_memory.tscn -- --packages=<f> --spawn=<name> [--jet=1]

var sums := {}
var all: Array = []
var seen := {}


func _ready() -> void:
	_run.call_deferred()


func _take(r: Resource, where: String) -> void:
	if r == null or seen.has(r.get_instance_id()):
		return
	seen[r.get_instance_id()] = true
	var n := 0.0
	if r is Mesh:
		for i in r.get_surface_count():
			if r is ArrayMesh:
				var f: int = r.surface_get_format(i)
				var many: int = r.surface_get_array_len(i)
				n += many * (RenderingServer.mesh_surface_get_format_vertex_stride(f, many) + RenderingServer.mesh_surface_get_format_normal_tangent_stride(f, many)
						+ RenderingServer.mesh_surface_get_format_attribute_stride(f, many) + RenderingServer.mesh_surface_get_format_skin_stride(f, many))
				n += r.surface_get_array_index_len(i) * (2 if many < 65536 else 4)
			_take(r.surface_get_material(i), where)
	elif r is ShaderMaterial:
		if r.shader:
			for p: Dictionary in r.shader.get_shader_uniform_list():
				var v: Variant = r.get_shader_parameter(p.name)
				if v is Texture:
					_take(v, where)
		return
	elif r is BaseMaterial3D:
		for p in BaseMaterial3D.TEXTURE_MAX:
			_take(r.get_texture(p), where)
		return
	elif r is MultiMesh:
		n = r.instance_count * (48.0 + (16 if r.use_custom_data else 0) + (16 if r.use_colors else 0))
		_take(r.mesh, where)
	elif r is Texture2D or r is TextureLayered or r is Texture3D:
		if r is ViewportTexture:
			return
		var deep: int = r.get_layers() if r is TextureLayered else r.get_depth() if r is Texture3D else 1
		n = float(r.get_width()) * r.get_height() * deep * _bytes(r.get_format())
		if r.has_mipmaps():
			n *= 1.333
		where += " [format %d, %dx%dx%d]" % [r.get_format(), r.get_width(), r.get_height(), deep]
	else:
		return
	var k := r.resource_path if r.resource_path and not "::" in r.resource_path else where
	var folder := ("pictures " if r is Texture else "meshes ") + (r.resource_path.get_base_dir() if r.resource_path and not "::" in r.resource_path else where.get_slice(" [", 0))
	sums[folder] = sums.get(folder, 0.0) + n
	all.append([n, k, where])


static func _bytes(f: int) -> float:
	match f:
		Image.FORMAT_DXT1, Image.FORMAT_RGTC_R, Image.FORMAT_ETC2_RGB8, Image.FORMAT_ETC:
			return 0.5
		Image.FORMAT_DXT3, Image.FORMAT_DXT5, Image.FORMAT_RGTC_RG, Image.FORMAT_BPTC_RGBA, Image.FORMAT_BPTC_RGBF, Image.FORMAT_BPTC_RGBFU, Image.FORMAT_DXT5_RA_AS_RG, \
				Image.FORMAT_L8, Image.FORMAT_R8:
			return 1.0
		Image.FORMAT_RG8, Image.FORMAT_LA8, Image.FORMAT_RH, Image.FORMAT_RGB565, Image.FORMAT_RGBA4444:
			return 2.0
		Image.FORMAT_RGBAH, Image.FORMAT_RGF:
			return 8.0
		Image.FORMAT_RGBAF:
			return 16.0
	return 4.0


func _walk(dir: String) -> void:
	for f in ResourceLoader.list_directory(dir):
		if f.ends_with("/"):
			_walk(dir.path_join(f.trim_suffix("/")))
		elif ResourceLoader.has_cached(dir.path_join(f)):
			_take(load(dir.path_join(f)), "file")


func _run() -> void:
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	for i in 120:
		await get_tree().process_frame
	_walk("res:/")
	var nodes := [g]
	while nodes:
		var n: Node = nodes.pop_back()
		nodes.append_array(n.get_children(true))
		var at := str(g.get_path_to(n)).get_slice("/", 0)
		if n.has_meta("job"):
			var j: Dictionary = n.get_meta("job")
			at = "tile " + str(j.kind) + str(j.get("far", "")) + (str(j.get("r", "")) if j.kind == "objects" else "")
		elif n.get_parent() and n.get_parent().has_meta("at_name"):
			at = n.get_parent().get_meta("at_name")
		n.set_meta("at_name", at)
		if n is MeshInstance3D:
			_take(n.mesh, at)
			_take(n.material_override, at)
			for i in n.get_surface_override_material_count():
				_take(n.get_surface_override_material(i), at)
		elif n is MultiMeshInstance3D:
			_take(n.multimesh, at)
			_take(n.material_override, at)
	var keys := sums.keys()
	keys.sort_custom(func(a: String, b: String) -> bool: return sums[a] > sums[b])
	var whole := 0.0
	for k: String in keys:
		whole += sums[k]
		if sums[k] > 2e6:
			print("FOLDER %7.1f MB  %s" % [sums[k] / 1048576.0, k])
	all.sort_custom(func(a: Array, b: Array) -> bool: return a[0] > b[0])
	for i in mini(40, all.size()):
		print("%7.1f MB  %s %s" % [all[i][0] / 1048576.0, all[i][1], all[i][2]])
	print("in all %.0f MB" % (whole / 1048576.0))
	get_tree().quit()
