extends SceneTree
## Turns an exported zone (godot/FORMAT.md) into Godot resources and one .pck.
##
##   godot --headless --path godot/game --script res://tools/build_pack.gd -- <exported zone folder> [<out folder>]
##
## The resources go to res://zones/<zone>/ (not in git; the editor can open them) and <out>/<zone>.pck (default:
## res://zones/). Files whose hash in the manifest is the one of the last run are not made again.

const FORMAT := 1
const CHUNK_M := 96.0          # instances are split into squares of this side, so that their detail levels work
const LAYER_PX := 1024
const BUILDER := 3             # raise when the output of this script changes: everything is made again

var src := ""
var dst := ""
var manifest := {}
var materials := {}            # name -> StandardMaterial3D
var mat_defs := {}
var done := {}                 # file -> hash, of the last run
var now := {}
var made := 0
var kept := 0
var errors: PackedStringArray = []


func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	if a.is_empty():
		printerr("usage: ... -- <exported zone folder> [<out folder>]")
		quit(2)
		return
	src = a[0].trim_suffix("/")
	quit(_run(a[1] if a.size() > 1 else "res://zones"))


func _run(out: String) -> int:
	var t0 := Time.get_ticks_msec()
	manifest = _json(src + "/manifest.json")
	if manifest.get("format") != float(FORMAT):
		printerr("format %s, this builder reads %d" % [manifest.get("format"), FORMAT])
		return 1
	dst = "res://zones/" + str(manifest.zone)
	for d in ["terrain", "tiles", "mesh", "materials", "textures", "col"]:
		DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(dst + "/" + d))
	if FileAccess.file_exists(dst + "/build.json"):
		var b: Dictionary = _json(dst + "/build.json")
		if b.get("builder") == float(BUILDER):
			done = b.files

	mat_defs = _json(src + "/materials.json")
	_check_licences()
	if errors.is_empty():
		_materials()
		_meshes()
		_terrain()
		_tiles()
		_collision()
	if not errors.is_empty():
		for e in errors:
			printerr("ERROR ", e)
		return 1
	_write_json(dst + "/manifest.json", manifest)
	_write_json(dst + "/build.json", {"builder": BUILDER, "files": now})
	for f in done:
		if not now.has(f):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(dst + "/" + f))
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(out))
	var pck := "%s/%s.pck" % [out, manifest.zone]
	var err := _pack(ProjectSettings.globalize_path(pck))
	if err != OK:
		printerr("pck: ", error_string(err))
		return 1
	print("%s: %d files made, %d unchanged, %.1f s" % [pck, made, kept, (Time.get_ticks_msec() - t0) / 1000.0])
	return 0


# ---------------------------------------------------------------- helpers
func _json(path: String) -> Dictionary:
	var v: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if v is Dictionary:
		return v
	errors.append("no valid JSON in " + path)
	return {}


func _write_json(path: String, v: Variant) -> void:
	FileAccess.open(path, FileAccess.WRITE).store_string(JSON.stringify(v))


## True if `file` (relative to the zone) has to be made; `key` is the hash of all it comes from.
func _stale(file: String, key: String) -> bool:
	now[file] = key
	if done.get(file) == key and FileAccess.file_exists(dst + "/" + file):
		kept += 1
		return false
	made += 1
	return true


func _save(res: Resource, file: String) -> void:
	var path := dst + "/" + file
	var err := ResourceSaver.save(res, path, ResourceSaver.FLAG_COMPRESS)
	if err != OK:
		errors.append("%s: %s" % [path, error_string(err)])
	res.take_over_path(path)


func _check_licences() -> void:
	for n in mat_defs:
		var d: Dictionary = mat_defs[n]
		if str(d.get("licence", "")) == "" or str(d.get("source", "")) == "":
			errors.append("material %s: no licence or source" % n)
		elif "beamng" in (str(d.licence) + str(d.source)).to_lower():
			errors.append("material %s comes from BeamNG: %s" % [n, d.source])


# ---------------------------------------------------------------- materials
func _texture(rel: String, normal := false) -> Texture2D:
	var file := "textures/" + rel.get_file().get_basename() + ".res"
	if _stale(file, FileAccess.get_sha256(src + "/" + rel)):
		var img := Image.load_from_file(src + "/" + rel)
		if img == null:
			errors.append("texture " + rel)
			return null
		# BC1/BC3/BC5/BC7 want sides that are multiples of 4
		img.resize(maxi(4, (img.get_width() + 3) / 4 * 4), maxi(4, (img.get_height() + 3) / 4 * 4))
		img.generate_mipmaps(normal)
		img.compress(Image.COMPRESS_S3TC, Image.COMPRESS_SOURCE_NORMAL if normal else Image.COMPRESS_SOURCE_SRGB)
		_save(ImageTexture.create_from_image(img), file)
	return load(dst + "/" + file)


func _materials() -> void:
	for n: String in mat_defs:
		var d: Dictionary = mat_defs[n]
		var tex := {}
		for k in ["albedo", "normal", "orm"]:
			if d.get(k):
				tex[k] = _texture(d[k], k == "normal")
		var file := "materials/%s.res" % n.validate_filename()
		if _stale(file, JSON.stringify(d).sha256_text()):
			_save(_material(d, tex), file)
		materials[n] = load(dst + "/" + file)


func _material(d: Dictionary, tex: Dictionary) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	var c: Array = d.get("color", [1, 1, 1, 1])
	m.albedo_color = Color(c[0], c[1], c[2], c[3])
	m.albedo_texture = tex.get("albedo")
	m.roughness = d.get("roughness", 0.9)
	m.metallic = d.get("metallic", 0.0)
	m.metallic_specular = 0.4
	if tex.has("normal"):
		m.normal_enabled = true
		m.normal_texture = tex.normal
	if tex.has("orm"):
		m.ao_enabled = true
		m.ao_texture = tex.orm
		m.ao_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_RED
		m.roughness_texture = tex.orm
		m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
		m.metallic_texture = tex.orm
		m.metallic_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_BLUE
	match d.get("alpha", "opaque"):
		"scissor":
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
			m.alpha_scissor_threshold = d.get("cutoff", 0.5)
		"blend":
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if d.get("two_sided", false):
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
	if d.get("vertex_color", false):
		m.vertex_color_use_as_albedo = true
		m.vertex_color_is_srgb = true
	var uv: Array = d.get("uv_scale", [1, 1])
	m.uv1_scale = Vector3(uv[0], uv[1], 1)
	m.render_priority = int(d.get("decal_order", 0))
	return m


# ---------------------------------------------------------------- meshes

func _meshes() -> void:
	for id: String in manifest.meshes:
		var key := str(manifest.meshes[id])
		var raw := FileAccess.get_file_as_bytes("%s/mesh/%s.tdm" % [src, id])
		if raw.slice(0, 4).get_string_from_ascii() != "TDM1":
			errors.append("mesh %s: not a TDM1 file" % id)
			continue
		var hl := raw.decode_u32(4)
		var head: Dictionary = JSON.parse_string(raw.slice(8, 8 + hl).get_string_from_utf8())
		var lods: Array = head.lods
		mesh_ends[id] = lods.map(func(l: Dictionary) -> float: return l.end_m)
		for i in lods.size():
			var file := "mesh/%s_%d.res" % [id, i]
			if _stale(file, key):
				_save(_mesh(id, lods[i].surfaces, raw, 8 + hl), file)


var mesh_ends := {}            # mesh id -> [end_m of each level]


func _part(raw: PackedByteArray, base: int, off: Variant, bytes: int) -> PackedByteArray:
	return raw.slice(base + int(off), base + int(off) + bytes)


func _mesh(id: String, surfaces: Array, raw: PackedByteArray, base: int) -> ArrayMesh:
	var mesh := ArrayMesh.new()
	for s: Dictionary in surfaces:
		var n := int(s.verts)
		var a := []
		a.resize(Mesh.ARRAY_MAX)
		a[Mesh.ARRAY_VERTEX] = _part(raw, base, s.pos, n * 12).to_vector3_array()
		if s.get("normal") != null:
			a[Mesh.ARRAY_NORMAL] = _part(raw, base, s.normal, n * 12).to_vector3_array()
		if s.get("uv") != null:
			a[Mesh.ARRAY_TEX_UV] = _part(raw, base, s.uv, n * 8).to_vector2_array()
		if s.get("uv2") != null:
			a[Mesh.ARRAY_TEX_UV2] = _part(raw, base, s.uv2, n * 8).to_vector2_array()
		if s.get("color") != null:
			var b := _part(raw, base, s.color, n * 4)
			var c := PackedColorArray()
			c.resize(n)
			for i in n:
				c[i] = Color8(b[i * 4], b[i * 4 + 1], b[i * 4 + 2], b[i * 4 + 3])
			a[Mesh.ARRAY_COLOR] = c
		var idx := _part(raw, base, s.index, int(s.indices) * 4).to_int32_array()
		if (a[Mesh.ARRAY_VERTEX] as PackedVector3Array).size() != n or idx.size() != int(s.indices):
			errors.append("mesh %s: buffers shorter than the header says" % id)
			return mesh
		a[Mesh.ARRAY_INDEX] = idx
		var def: Dictionary = mat_defs.get(s.material, {})
		if def.is_empty():
			errors.append("mesh %s: unknown material %s" % [id, s.material])
			return mesh
		if def.get("normal") and a[Mesh.ARRAY_NORMAL] != null and a[Mesh.ARRAY_TEX_UV] != null:
			var st := SurfaceTool.new()
			st.create_from_arrays(a)
			st.generate_tangents()
			a = st.commit_to_arrays()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
		mesh.surface_set_material(mesh.get_surface_count() - 1, materials[s.material])
	return mesh


# ---------------------------------------------------------------- terrain
func _terrain_raw(k: String) -> PackedByteArray:
	if not manifest.tiles.has(k):
		return PackedByteArray()
	return FileAccess.get_file_as_bytes("%s/terrain/%s.bin" % [src, k])


func _terrain() -> void:
	# the layers' colour textures, all of one size, in one array
	var key := ""
	var names := PackedStringArray()
	for l: Dictionary in manifest.layers:
		var d: Dictionary = mat_defs.get(l.material, {})
		if d.is_empty():
			errors.append("terrain layer %s: unknown material %s" % [l.name, l.material])
			return
		l.world_m = d.get("world_m") if d.get("world_m") else 6.0
		names.append(str(d.albedo) if d.get("albedo") else "")
		key += FileAccess.get_sha256(src + "/" + names[-1]) if names[-1] != "" else "-"
	if _stale("terrain/layers.res", key.sha256_text()):
		var imgs: Array[Image] = []
		var px := LAYER_PX if "".join(names) != "" else 4
		for n in names:
			var img := Image.create(4, 4, false, Image.FORMAT_RGB8)
			img.fill(Color.WHITE)
			if n != "":
				img = Image.load_from_file(src + "/" + n)
				img.convert(Image.FORMAT_RGB8)
			img.resize(px, px, Image.INTERPOLATE_LANCZOS)
			img.generate_mipmaps()
			img.compress(Image.COMPRESS_S3TC, Image.COMPRESS_SOURCE_SRGB)
			imgs.append(img)
		var arr := TerrainLayers.new()
		arr.images = imgs
		_save(arr, "terrain/layers.res")
	for k: String in manifest.tiles:
		var c := Vector2i(int(k.get_slice("_", 0).replace("m", "-")), int(k.get_slice("_", 1).replace("m", "-")))
		# the border comes from the eight tiles round it
		var around := ""
		for dy in [-1, 0, 1]:
			for dx in [-1, 0, 1]:
				around += str(manifest.tiles.get("%d_%d" % [c.x + dx, c.y + dy], {}).get("terrain", "-"))
		if _stale("terrain/%s.res" % k, around.sha256_text()):
			_terrain_tile(k, c)


func _terrain_tile(k: String, c: Vector2i) -> void:
	const V := 257
	const Q := 256
	const LAY := V * V * 2
	var raw := _terrain_raw(k)
	if raw.size() != LAY + Q * Q:
		errors.append("terrain %s: %d bytes" % [k, raw.size()])
		return
	var w := _terrain_raw("%d_%d" % [c.x - 1, c.y])
	var e := _terrain_raw("%d_%d" % [c.x + 1, c.y])
	var s := _terrain_raw("%d_%d" % [c.x, c.y - 1])
	var n := _terrain_raw("%d_%d" % [c.x, c.y + 1])
	var scale := float(manifest.max_height) / 65535.0
	var z0 := float(manifest.z0)
	var d := TerrainTileData.new()
	var h := PackedFloat32Array()
	h.resize(V * V)
	for i in V * V:
		h[i] = z0 + raw.decode_u16(i * 2) * scale
	var nr := PackedFloat32Array()
	nr.resize(V * V * 2)
	for j in V:
		for i in V:
			var here := h[j * V + i]
			var hw := h[j * V + i - 1] if i > 0 else (z0 + w.decode_u16((j * V + Q - 1) * 2) * scale if w else here)
			var he := h[j * V + i + 1] if i < Q else (z0 + e.decode_u16((j * V + 1) * 2) * scale if e else here)
			var hs := h[(j - 1) * V + i] if j > 0 else (z0 + s.decode_u16(((Q - 1) * V + i) * 2) * scale if s else here)
			var hn := h[(j + 1) * V + i] if j < Q else (z0 + n.decode_u16((V + i) * 2) * scale if n else here)
			var g := Vector3((hw - he) / 3.0, 1.0, (hn - hs) / 3.0).normalized()
			nr[(j * V + i) * 2] = g.x
			nr[(j * V + i) * 2 + 1] = g.z
	d.heights = h
	var m := h.duplicate()
	m.sort()
	d.low = m[0]
	d.high = m[-1]
	d.normals = Image.create_from_data(V, V, false, Image.FORMAT_RGF, nr.to_byte_array())
	d.normals.convert(Image.FORMAT_RGH)
	var lay := PackedByteArray()
	lay.resize(258 * 258)
	for j in 258:
		for i in 258:
			var x := i - 1
			var y := j - 1
			var from := raw
			if x < 0 and w and y >= 0 and y < Q:
				from = w
				x = Q - 1
			elif x >= Q and e and y >= 0 and y < Q:
				from = e
				x = 0
			elif y < 0 and s and x >= 0 and x < Q:
				from = s
				y = Q - 1
			elif y >= Q and n and x >= 0 and x < Q:
				from = n
				y = 0
			lay[j * 258 + i] = from[LAY + clampi(y, 0, Q - 1) * Q + clampi(x, 0, Q - 1)]
	d.has_holes = raw.slice(LAY).has(255)
	d.layers = Image.create_from_data(258, 258, false, Image.FORMAT_R8, lay)
	_save(d, "terrain/%s.res" % k)


# ---------------------------------------------------------------- objects
func _tiles() -> void:
	for k: String in manifest.tiles:
		var t: Dictionary = _json("%s/tiles/%s.json" % [src, k])
		var by_radius := {}
		for o: Dictionary in t.get("objects", []):
			by_radius.get_or_add(int(o.radius), [[], []])[0].append(o)
		for g: Dictionary in t.get("instances", []):
			by_radius.get_or_add(int(g.radius), [[], []])[1].append(g)
		var radii := {}
		for r: int in by_radius:
			var file := "tiles/%s_r%d.scn" % [k, r]
			radii[str(r)] = by_radius[r][0].size() + by_radius[r][1].size()
			# the levels of the meshes are part of the scene
			var key: String = JSON.stringify(by_radius[r])
			for o: Dictionary in by_radius[r][0] + by_radius[r][1]:
				if not mesh_ends.has(o.mesh):
					errors.append("tile %s: unknown mesh %s" % [k, o.mesh])
					return
				key += str(mesh_ends[o.mesh])
			if _stale(file, key.sha256_text()):
				_tile_scene(file, by_radius[r][0], by_radius[r][1])
		manifest.tiles[k].radii = radii


func _v3(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


func _level(node: GeometryInstance3D, ends: Array, i: int) -> void:
	node.visibility_range_begin = ends[i - 1] if i > 0 else 0.0
	node.visibility_range_end = ends[i]
	node.visibility_range_end_margin = 0.0
	node.gi_mode = GeometryInstance3D.GI_MODE_DISABLED


## The object is not in the collision cells: it collides with its own finest mesh.
func _solid(root: Node3D, mi: MeshInstance3D) -> void:
	var body := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	# the scale goes into the shape: a scaled body is not allowed
	var f := mi.mesh.get_faces()
	for i in f.size():
		f[i] = mi.transform.basis * f[i]
	var s := ConcavePolygonShape3D.new()
	s.set_faces(f)
	cs.shape = s
	body.position = mi.position
	body.add_child(cs)
	root.add_child(body)
	body.owner = root
	cs.owner = root


func _tile_scene(file: String, objects: Array, instances: Array) -> void:
	var root := Node3D.new()
	for o: Dictionary in objects:
		var q: Array = o.get("q", [0, 0, 0, 1])
		var b := Basis(Quaternion(q[0], q[1], q[2], q[3]).normalized()).scaled_local(_v3(o.get("s", [1, 1, 1])))
		var ends: Array = mesh_ends[o.mesh]
		for i in ends.size():
			var mi := MeshInstance3D.new()
			mi.mesh = load("%s/mesh/%s_%d.res" % [dst, o.mesh, i])
			mi.transform = Transform3D(b, _v3(o.p))
			_level(mi, ends, i)
			if i == 0:
				mi.set_meta("id", o.id)
				mi.set_meta("editable", o.get("editable", false))
				if o.get("solid", false):
					_solid(root, mi)
			mi.add_to_group("g_" + str(o.group).get_slice("/", 0), true)
			root.add_child(mi)
			mi.owner = root
	for g: Dictionary in instances:
		var chunks := {}
		var xf: Array = g.xf
		for i in xf.size():
			var c := Vector2i(floori(xf[i][0] / CHUNK_M), floori(xf[i][2] / CHUNK_M))
			chunks.get_or_add(c, []).append(i)
		var ends: Array = mesh_ends[g.mesh]
		for c: Vector2i in chunks:
			var list: Array = chunks[c]
			# in the middle of the chunk: the detail levels go by the distance to the node
			var mid := Vector3((c.x + 0.5) * CHUNK_M, xf[list[0]][1], (c.y + 0.5) * CHUNK_M)
			var ids := PackedStringArray()
			for l in ends.size():
				var mm := MultiMesh.new()
				mm.transform_format = MultiMesh.TRANSFORM_3D
				mm.mesh = load("%s/mesh/%s_%d.res" % [dst, g.mesh, l])
				mm.instance_count = list.size()
				for n in list.size():
					var v: Array = xf[list[n]]
					var b := Basis(Quaternion(v[3], v[4], v[5], v[6]).normalized()).scaled(Vector3.ONE * v[7])
					mm.set_instance_transform(n, Transform3D(b, _v3(v) - mid))
					if l == 0 and g.has("ids"):
						ids.append(g.ids[list[n]])
				var node := MultiMeshInstance3D.new()
				node.multimesh = mm
				node.position = mid
				_level(node, ends, l)
				if l == 0:
					node.set_meta("ids", ids)
				node.add_to_group("g_" + str(g.group).get_slice("/", 0), true)
				root.add_child(node)
				node.owner = root
	var ps := PackedScene.new()
	ps.pack(root)
	_save(ps, file)
	root.free()


# ---------------------------------------------------------------- collision and pck
func _collision() -> void:
	for c: String in manifest.col:
		var file := "col/%s.bin" % c
		if _stale(file, str(manifest.col[c])):
			DirAccess.copy_absolute(src + "/" + file, ProjectSettings.globalize_path(dst + "/" + file))


func _pack(path: String) -> Error:
	var p := PCKPacker.new()
	var err := p.pck_start(path)
	var files := now.keys()
	files.append("manifest.json")
	for f: String in files:
		if err == OK:
			err = p.add_file("%s/%s" % [dst, f], ProjectSettings.globalize_path("%s/%s" % [dst, f]))
	return p.flush() if err == OK else err
