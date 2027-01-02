extends Node
## Trees of godot/trees/make_trees.py -> res://trees/mesh/<name>_<level>.res and trees/library.json, then the raw flat
## pictures for godot/trees/make_far.py. Needs a graphics card for the pictures:
##   godot --path godot/game res://tools/build_trees.tscn -- --from=<folder of .tree files> --pictures=<folder>
## With --headless only the meshes are made.

## Where each level is drawn, in metres; the shader's keep_at() says how many ranks are left there.
const SPANS := [0.0, 30.0, 50.0, 80.0]
const CELL := Vector2i(576, 768)
const HEIGHTS := [3.0, 27.0, 55.0]


func _ready() -> void:
	_run.call_deferred()


static func keep_at(d: float) -> float:
	return clampf(21.0 / maxf(d, 1.0), 0.14, 1.0)


func _run() -> void:
	var from := Game.option("from")
	var dir := ProjectSettings.globalize_path("res://trees/mesh")
	DirAccess.make_dir_recursive_absolute(dir)
	var names := Array(DirAccess.get_files_at(from)).filter(func(f: String) -> bool: return f.ends_with(".tree"))
	names.sort()
	var lib := []
	for f: String in names:
		var raw := FileAccess.get_file_as_bytes(from.path_join(f))
		var hl := raw.decode_u32(0)
		var head: Dictionary = JSON.parse_string(raw.slice(4, 4 + hl).get_string_from_utf8())
		var tris := []
		for l in SPANS.size() + 1:             # the last one only throws the shadow: SHADE_KEEP of tree.gdshaderinc
			var mesh := ArrayMesh.new()
			var limit := 2.0 if l == 0 else (0.30 if l == SPANS.size() else keep_at(SPANS[l]) + 0.075)
			var n := 0
			for part in ["wood", "green"]:
				var a := _arrays(raw, 4 + hl, head.parts[part + "_far" if l > (0 if part == "wood" else 1) else part], limit, part == "green")
				n += a[Mesh.ARRAY_INDEX].size() / 3
				mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
			tris.append(n)
			var err := ResourceSaver.save(mesh, "res://trees/mesh/%s_%d.res" % [head.name, l], ResourceSaver.FLAG_COMPRESS)
			if err != OK:
				printerr(head.name, ": ", error_string(err))
		var e := deg_to_rad(HEIGHTS[-1])
		var tall := 2.0 * maxf(head.top * 0.5, head.top * 0.5 * cos(e) + head.reach * sin(e)) * 1.03
		tall = maxf(tall, 2.0 * head.reach * 1.03 / 0.75)
		tall = maxf(tall, head.top + 1.05)         # the trunk goes 0.5 m into the ground: not into the next picture
		lib.append({"name": head.name, "species": head.species, "height": snappedf(head.top, 0.01), "width": head.width, "reach": snappedf(head.reach, 0.01),
				"frame": snappedf(tall, 0.001), "layer": lib.size(), "tris": tris})
		print(head.name, " ", tris)
	FileAccess.open("res://trees/library.json", FileAccess.WRITE).store_string(JSON.stringify(lib, "\t"))
	if DisplayServer.get_name() != "headless" and Game.option("pictures") != "":
		await _pictures(lib, Game.option("pictures"))
	get_tree().quit()


func _arrays(raw: PackedByteArray, base: int, h: Dictionary, limit: float, green: bool) -> Array:
	var n := int(h.verts)
	var get_f := func(k: String, m: int) -> PackedFloat32Array:
		return raw.slice(base + int(h[k]), base + int(h[k]) + n * m * 4).to_float32_array()
	var pos: PackedFloat32Array = get_f.call("pos", 3)
	var nor: PackedFloat32Array = get_f.call("normal", 3)
	var tan: PackedFloat32Array = get_f.call("tangent", 4)
	var uv: PackedFloat32Array = get_f.call("uv", 2)
	var col: PackedFloat32Array = get_f.call("color", 4)
	var anchor: PackedFloat32Array = get_f.call("anchor", 4)
	var idx := raw.slice(base + int(h.index), base + int(h.index) + int(h.indices) * 4).to_int32_array()
	var where := {}
	var V := PackedVector3Array()
	var N := PackedVector3Array()
	var T := PackedFloat32Array()
	var U := PackedVector2Array()
	var C := PackedColorArray()
	var A := PackedFloat32Array()
	var I := PackedInt32Array()
	for i in idx:
		if anchor[i * 4 + 3] > limit:
			continue                       # a card or bough has one rank: whole triangles go
		if not where.has(i):
			where[i] = V.size()
			var p := Vector3(pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2])
			var a := Vector3(anchor[i * 4], anchor[i * 4 + 1], anchor[i * 4 + 2])
			V.append(p)
			N.append(Vector3(nor[i * 3], nor[i * 3 + 1], nor[i * 3 + 2]))
			T.append_array([tan[i * 4], tan[i * 4 + 1], tan[i * 4 + 2], tan[i * 4 + 3]])
			U.append(Vector2(uv[i * 2], uv[i * 2 + 1]))
			C.append(Color(col[i * 4], clampf(p.distance_to(a) / 2.0, 0, 1) if green else 0.0, 0.0, col[i * 4 + 3]))
			A.append_array([a.x, a.y, a.z, anchor[i * 4 + 3]])
		I.append(where[i])
	var out := []
	out.resize(Mesh.ARRAY_MAX)
	out[Mesh.ARRAY_VERTEX] = V
	out[Mesh.ARRAY_NORMAL] = N
	out[Mesh.ARRAY_TANGENT] = T
	out[Mesh.ARRAY_TEX_UV] = U
	out[Mesh.ARRAY_COLOR] = C
	out[Mesh.ARRAY_CUSTOM0] = A
	out[Mesh.ARRAY_INDEX] = I
	return out


## 24 copies of the tree side by side, turned: 8 sides across, 3 heights down.
func _pictures(lib: Array, out: String) -> void:
	DirAccess.make_dir_recursive_absolute(out)
	var vp := SubViewport.new()
	vp.size = Vector2i(CELL.x * 8, CELL.y * 3)
	vp.own_world_3d = true
	vp.transparent_bg = true
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(vp)
	var we := WorldEnvironment.new()
	we.environment = Environment.new()
	we.environment.background_mode = Environment.BG_COLOR
	we.environment.background_color = Color.BLACK
	we.environment.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED
	we.environment.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	vp.add_child(we)
	var cam := Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.near = 1.0
	cam.far = 400.0
	cam.position.z = 200.0
	vp.add_child(cam)
	for t: Dictionary in lib:
		if Game.option("only") != "" and t.species != Game.option("only"):
			continue                       # --only=spruce: the others' pictures in the folder are still good
		var mats := TreeLibrary.materials(t.species)
		var mesh: Mesh = load("res://trees/mesh/%s_0.res" % t.name)
		var tall: float = t.frame
		var wide := tall * 0.75
		cam.size = tall * 3.0
		var all: Array[MeshInstance3D] = []
		for row in 3:
			for side in 8:
				var mi := MeshInstance3D.new()
				mi.mesh = mesh
				mi.set_surface_override_material(0, mats[0])
				mi.set_surface_override_material(1, mats[1])
				var b := Basis(Vector3.RIGHT, deg_to_rad(HEIGHTS[row])) * Basis(Vector3.UP, -TAU * side / 8.0)
				# row 0 is the top of the picture, where v is 0
				mi.transform = Transform3D(b, Vector3((side - 3.5) * wide, (1 - row) * tall, 0) - b * Vector3(0, t.height * 0.5, 0))
				vp.add_child(mi)
				all.append(mi)
		for pass_ in [1, 2, 3]:
			for m: ShaderMaterial in mats:
				m.set_shader_parameter("bake", pass_)
			for i in 3:
				await RenderingServer.frame_post_draw
			var img := vp.get_texture().get_image()
			if t.layer == 0:
				print("picture ", img.get_size(), " format ", img.get_format())
			img.convert(Image.FORMAT_RGBA8)
			img.save_png("%s/%02d_%s_%d.png" % [out, t.layer, t.name, pass_])
		for m: ShaderMaterial in mats:
			m.set_shader_parameter("bake", 0)
		for mi in all:
			mi.free()
