extends Node
## What the game holds on the card, worked out from the sizes of pictures and meshes: needs no card, and knows no buffers of the engine
## itself (shadow maps, the picture's own). By folder, then the largest ones.
##   godot --headless --path godot/game res://tests/card_memory.tscn -- --packages=<f> --spawn=<name> [--jet=1]
## --way_km=10: then the free camera goes so far west and back to the car, and what is there more or less than before is told.

var sums := {}
var all: Array = []
var seen := {}
## Direct3D 12 gives every buffer whole blocks of 64 KB: how many there are, what is in them, and the blocks. By kind of node.
var buffers := {}
var parts := {"vertices": [0, 0.0], "uv": [0, 0.0], "triangles": [0, 0.0], "coarser triangles": [0, 0.0], "copies": [0, 0.0]}
const BLOCK := 65536.0


func _ready() -> void:
	_run.call_deferred()


func _take(r: Resource, where: String) -> void:
	if r == null or seen.has(r.get_instance_id()):
		return
	seen[r.get_instance_id()] = true
	var n := 0.0
	var b: Array[float] = []
	var kinds_of := PackedStringArray()
	if r is Mesh:
		for i in r.get_surface_count():
			if r is ArrayMesh:
				var f: int = r.surface_get_format(i)
				var many: int = r.surface_get_array_len(i)
				n += many * (RenderingServer.mesh_surface_get_format_vertex_stride(f, many) + RenderingServer.mesh_surface_get_format_normal_tangent_stride(f, many)
						+ RenderingServer.mesh_surface_get_format_attribute_stride(f, many) + RenderingServer.mesh_surface_get_format_skin_stride(f, many))
				n += r.surface_get_array_index_len(i) * (2 if many < 65536 else 4)
				b.append(float(many * (RenderingServer.mesh_surface_get_format_vertex_stride(f, many) + RenderingServer.mesh_surface_get_format_normal_tangent_stride(f, many))))
				b.append(float(many * RenderingServer.mesh_surface_get_format_attribute_stride(f, many)))
				b.append(float(r.surface_get_array_index_len(i) * (2 if many < 65536 else 4)))
				kinds_of.append_array(["vertices", "uv", "triangles"])
				for l: Dictionary in _lods(r, i):
					kinds_of.append("coarser triangles")
					b.append(float(l.size))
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
		b.append(n)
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
	if b:
		var row: Array = buffers.get_or_add(where if r is Mesh else where + " (copies)", [0, 0, 0.0, 0.0])
		row[0] += 1
		for x in b:
			if x > 0.0:
				row[1] += 1
				row[2] += x
				row[3] += ceilf(x / BLOCK) * BLOCK
		for i in b.size():
			var part: Array = parts["copies" if r is MultiMesh else kinds_of[i]]
			if b[i] > 0.0:
				part[0] += 1
				part[1] += ceilf(b[i] / BLOCK) * BLOCK
	var k := r.resource_path if r.resource_path and not "::" in r.resource_path else where
	var folder := ("pictures " if r is Texture else "meshes ") + (r.resource_path.get_base_dir() if r.resource_path and not "::" in r.resource_path else where.get_slice(" [", 0))
	sums[folder] = sums.get(folder, 0.0) + n
	all.append([n, k, where])


static func _lods(r: ArrayMesh, i: int) -> Array:
	var out := []
	for l: Dictionary in RenderingServer.mesh_get_surface(r.get_rid(), i).get("lods", []):
		out.append({"size": l.index_data.size()})
	return out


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
	await _settle(g)
	_measure(g)
	var km := Game.option("way_km").to_float()
	if km > 0.0:
		var was := sums.duplicate()
		g.free.begin()
		g.free.at += Vector3(0, 900, 0)
		var gone := 0.0
		while gone < km * 1000.0:
			await get_tree().process_frame
			var d := 200.0 * get_process_delta_time()
			g.free.at += Vector3(-1, 0, 0.25).normalized() * d
			gone += d
		g.free.leave()
		await get_tree().process_frame
		while g.is_moving():
			await get_tree().process_frame
		await _settle(g)
		for d: Dictionary in [sums, buffers, seen]:
			d.clear()
		all.clear()
		for k: String in parts:
			parts[k] = [0, 0.0]
		print("---------------- after the way back")
		_measure(g)
		for k: String in sums:
			was[k] = sums[k] - was.get(k, 0.0)
		for k: String in was:
			if not sums.has(k):
				was[k] = -was[k]
			if absf(was[k]) > 1e6:
				print("MORE %8.1f MB  %s" % [was[k] / 1048576.0, k])
	get_tree().quit()


func _settle(g: Game) -> void:
	for i in 120:
		await get_tree().process_frame
	while g.world._running > 0 or not g.world._queue.is_empty() or not g.world._leaving.is_empty() or not g.world.levels.settled():
		await get_tree().process_frame
	for i in 240:
		await get_tree().process_frame


func _measure(g: Game) -> void:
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
	_walk("res:/")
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
	var kinds := buffers.keys()
	kinds.sort_custom(func(x: String, y: String) -> bool: return buffers[x][3] > buffers[y][3])
	var sum := [0, 0, 0.0, 0.0]
	for k: String in kinds:
		for i in 4:
			sum[i] += buffers[k][i]
		if buffers[k][3] > 5e6:
			print("BUFFERS %6d meshes %6d buffers, %6.0f MB in %6.0f MB  %s" % [buffers[k][0], buffers[k][1], buffers[k][2] / 1048576.0, buffers[k][3] / 1048576.0, k])
	for k: String in parts:
		print("BUFFERS of %s: %d in %.0f MB" % [k, parts[k][0], parts[k][1] / 1048576.0])
	print("BUFFERS in all %d meshes, %d buffers, %.0f MB in %.0f MB" % [sum[0], sum[1], sum[2] / 1048576.0, sum[3] / 1048576.0])
	print("in all %.0f MB" % (whole / 1048576.0))
