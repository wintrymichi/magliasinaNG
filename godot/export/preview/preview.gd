extends Node3D
## Draws an exported package (godot/FORMAT.md) and saves pictures of it.
##   godot --path godot/export/preview -- <package> <shots.json> <out folder> [<far package>]
## shots.json: [{"name", "eye": [x, y, z], "look": [x, y, z], "fov"}], BeamNG level coordinates (z up).
## Everything is placed relative to the first shot, so no large number reaches the renderer.

const COVER_M := 60.0           ## verge grass farther from every camera is not drawn

var package := ""
var man := {}
var mats := {}
var meshes := {}
var pictures := {}
var eyes: Array[Vector3] = []
var origin := [0.0, 0.0]        # BeamNG x, y of the scene's (0, 0)


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	package = args[0]
	man = JSON.parse_string(FileAccess.get_file_as_string(package + "/manifest.json"))
	var shots: Array = JSON.parse_string(FileAccess.get_file_as_string(args[1]))
	origin = [snappedf(shots[0]["eye"][0], 384.0), snappedf(shots[0]["eye"][1], 384.0)]
	for s: Dictionary in shots:
		eyes.append(_place(s["eye"]))
	_materials()
	_light()
	for key: String in man["tiles"]:
		_tile(key)
	if args.size() > 3:
		_far(args[3])
	var cam := Camera3D.new()
	cam.far = 60000.0
	cam.near = 0.1
	add_child(cam)
	cam.make_current()
	for s: Dictionary in shots:
		cam.fov = s.get("fov", 55.0)
		cam.look_at_from_position(_place(s["eye"]), _place(s["look"]))
		for i in 4:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s.png" % [args[2], s["name"]])
		print("saved ", s["name"])
	get_tree().quit()


## The coarse far view round the package's tiles: a square of 2^k tiles is split while it is near the first camera.
func _far(folder: String) -> void:
	var zone := package
	var here: Dictionary = man["tiles"]
	var far: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(folder + "/manifest.json"))
	package = folder
	_materials()
	var n := 0
	for kind: String in far["far"]:
		var has := {}
		for k: String in far["far"][kind]:
			for key: String in far["far"][kind][k]:
				has["%s_%s" % [k, key]] = true
		var todo: Array = far["far"]["ground"]["5"].map(func(key: String) -> Array: return [5, int(key.split("_")[0]), int(key.split("_")[1])])
		while not todo.is_empty():
			var t: Array = todo.pop_back()
			var k: int = t[0]
			var size: float = 2 ** k * float(man["tile_m"])
			var at := Vector3(man["origin"][0] + t[1] * size - origin[0], 0, -(man["origin"][1] + t[2] * size - origin[1]))
			var gap := Vector2(maxf(maxf(at.x - eyes[0].x, eyes[0].x - at.x - size), 0), maxf(maxf(eyes[0].z - at.z, at.z - size - eyes[0].z), 0)).length()
			var mine := false
			for y in 2 ** k:
				for x in 2 ** k:
					mine = mine or here.has("%d_%d" % [t[1] * 2 ** k + x, t[2] * 2 ** k + y])
			if k > 2 and (mine or gap < size * 2.0):
				for y in 2:
					for x in 2:
						todo.append([k - 1, t[1] * 2 + x, t[2] * 2 + y])
			elif not mine and has.has("%d_%d_%d" % t):
				var mi := MeshInstance3D.new()
				mi.mesh = _mesh("far.%s.%d.%d_%d" % [kind, k, t[1], t[2]])
				mi.position = at
				add_child(mi)
				n += 1
	print(n, " far shapes")
	package = zone


func _place(p: Array) -> Vector3:
	return Vector3(p[0] - origin[0], p[2], -(p[1] - origin[1]))


func _light() -> void:
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48, -35, 0)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 500.0
	sun.light_energy = 1.5
	add_child(sun)
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = Sky.new()
	var sky := ProceduralSkyMaterial.new()
	sky.ground_horizon_color = sky.sky_horizon_color        # nothing under the edge of a small package: haze, not brown earth
	sky.ground_bottom_color = sky.sky_horizon_color
	env.sky.sky_material = sky
	env.background_energy_multiplier = 1.3
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.ambient_light_energy = 0.75
	env.fog_enabled = true
	env.fog_density = 0.00006
	env.fog_sky_affect = 0.0
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)


func _materials() -> void:
	var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(package + "/materials.json"))
	for k: String in d:
		var v: Dictionary = d[k]
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(v["color"][0], v["color"][1], v["color"][2], v["color"][3])
		m.roughness = v["roughness"]
		m.metallic = v["metallic"]
		m.albedo_texture = _picture(v["albedo"])
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
		if v["normal"]:
			m.normal_enabled = true
			m.normal_texture = _picture(v["normal"])
		if v["orm"]:
			m.ao_enabled = true
			m.ao_texture = _picture(v["orm"])
			m.roughness_texture = m.ao_texture
			m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
			m.metallic_texture = m.ao_texture
			m.metallic_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_BLUE
		m.vertex_color_use_as_albedo = v["vertex_color"]
		m.vertex_color_is_srgb = true
		m.uv1_scale = Vector3(v["uv_scale"][0], v["uv_scale"][1], 1)
		if v["world_m"]:
			m.uv1_triplanar = true
			m.uv1_world_triplanar = true
			m.uv1_scale = Vector3.ONE / v["world_m"]
		if v["two_sided"]:
			m.cull_mode = BaseMaterial3D.CULL_DISABLED
		if v["alpha"] == "scissor":
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
			m.alpha_scissor_threshold = v["cutoff"]
		elif v["alpha"] == "blend":
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			m.render_priority = int(v["decal_order"])
		mats[k] = m


func _picture(name: Variant) -> Texture2D:
	if not name:
		return null
	if not pictures.has(name):
		var im := Image.load_from_file(package + "/" + name)
		im.generate_mipmaps()
		pictures[name] = ImageTexture.create_from_image(im)
	return pictures[name]


func _mesh(id: String) -> ArrayMesh:
	if meshes.has(id):
		return meshes[id]
	var b := FileAccess.get_file_as_bytes(package + "/mesh/" + id + ".tdm")
	var n := b.decode_u32(4)
	var head: Dictionary = JSON.parse_string(b.slice(8, 8 + n).get_string_from_utf8())
	b = b.slice(8 + n)
	var mesh := ArrayMesh.new()
	for s: Dictionary in head["lods"][0]["surfaces"]:       # the finest level only
		var a := []
		a.resize(Mesh.ARRAY_MAX)
		var c := int(s["verts"])
		a[Mesh.ARRAY_VERTEX] = _v3(b, s["pos"], c)
		if s["normal"] != null:
			a[Mesh.ARRAY_NORMAL] = _v3(b, s["normal"], c)
		if s["uv"] != null:
			a[Mesh.ARRAY_TEX_UV] = b.slice(int(s["uv"]), int(s["uv"]) + c * 8).to_vector2_array()
		if s["color"] != null:
			var col := PackedColorArray()
			for i in c:
				var o := int(s["color"]) + i * 4
				col.append(Color8(b[o], b[o + 1], b[o + 2], 255))
			a[Mesh.ARRAY_COLOR] = col
		a[Mesh.ARRAY_INDEX] = b.slice(int(s["index"]), int(s["index"]) + int(s["indices"]) * 4).to_int32_array()
		if mats[s["material"]].normal_enabled and a[Mesh.ARRAY_TEX_UV] != null and a[Mesh.ARRAY_NORMAL] != null:
			var st := SurfaceTool.new()
			st.create_from_arrays(a)
			st.generate_tangents()
			a = st.commit_to_arrays()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
		mesh.surface_set_material(mesh.get_surface_count() - 1, mats[s["material"]])
	meshes[id] = mesh
	return mesh


func _v3(b: PackedByteArray, at: float, n: int) -> PackedVector3Array:
	return b.slice(int(at), int(at) + n * 12).to_vector3_array()


func _tile(key: String) -> void:
	var c := key.split("_")
	var root := Node3D.new()
	add_child(root)
	root.position = Vector3(man["origin"][0] + int(c[0]) * man["tile_m"] - origin[0], 0,
			-(man["origin"][1] + int(c[1]) * man["tile_m"] - origin[1]))
	_terrain(key, root)
	var t: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(package + "/tiles/" + key + ".json"))
	for o: Dictionary in t["objects"]:
		var mi := MeshInstance3D.new()
		mi.mesh = _mesh(o["mesh"])
		var q: Array = o.get("q", [0, 0, 0, 1])
		var s: Array = o.get("s", [1, 1, 1])
		mi.transform = Transform3D(Basis(Quaternion(q[0], q[1], q[2], q[3]).normalized()) * Basis.from_scale(Vector3(s[0], s[1], s[2])),
				Vector3(o["p"][0], o["p"][1], o["p"][2]))
		root.add_child(mi)
	for g: Dictionary in t["instances"]:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = _mesh(g["mesh"])
		var xf: Array = g["xf"]
		if g["group"] == "cover":        # the game draws it only near the car
			xf = xf.filter(func(x: Array) -> bool: return eyes.any(func(e: Vector3) -> bool: return e.distance_to(root.position + Vector3(x[0], x[1], x[2])) < COVER_M))
		mm.instance_count = xf.size()
		for i in xf.size():
			var x: Array = xf[i]
			mm.set_instance_transform(i, Transform3D(Basis(Quaternion(x[3], x[4], x[5], x[6]).normalized()).scaled(Vector3.ONE * x[7]),
					Vector3(x[0], x[1], x[2])))
		var mmi := MultiMeshInstance3D.new()
		mmi.multimesh = mm
		root.add_child(mmi)


func _terrain(key: String, root: Node3D) -> void:
	var b := FileAccess.get_file_as_bytes(package + "/terrain/" + key + ".bin")
	if b.is_empty():
		return
	var n := int(man["tile_samples"]) + 1
	var k: float = man["max_height"] / 65535.0
	var sq: float = man["square"]
	var h := PackedFloat32Array()
	h.resize(n * n)
	for i in n * n:
		h[i] = man["z0"] + b.decode_u16(i * 2) * k
	var tools := {}
	for r in n - 1:
		for c in n - 1:
			var lay := b[2 * n * n + r * (n - 1) + c]
			if lay == 255:
				continue
			if not tools.has(lay):
				tools[lay] = [PackedVector3Array(), PackedVector3Array()]
			var i := r * n + c
			for o: Array in [[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]]:       # (row, column), clockwise from above
				var rr: int = r + o[0]
				var cc: int = c + o[1]
				tools[lay][0].append(Vector3(cc * sq, h[rr * n + cc], -rr * sq))
				var w := h[rr * n + maxi(cc - 1, 0)] - h[rr * n + mini(cc + 1, n - 1)]
				var s := h[mini(rr + 1, n - 1) * n + cc] - h[maxi(rr - 1, 0) * n + cc]
				tools[lay][1].append(Vector3(w, 2 * sq, s).normalized())
	var mesh := ArrayMesh.new()
	for lay: int in tools:
		var a := []
		a.resize(Mesh.ARRAY_MAX)
		a[Mesh.ARRAY_VERTEX] = tools[lay][0]
		a[Mesh.ARRAY_NORMAL] = tools[lay][1]
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
		mesh.surface_set_material(mesh.get_surface_count() - 1, mats[man["layers"][lay]["material"]])
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	root.add_child(mi)
