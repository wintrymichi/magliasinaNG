extends SceneTree
## Turns an exported zone (godot/FORMAT.md) into Godot resources and one .pck.
##
##   godot --headless --path godot/game --script res://tools/build_pack.gd -- <exported zone folder> [<out folder>] [--textures-apart]
##
## Textures are named by their content and shared by all zones: res://common/textures/<hash>.res. They go into the
## zone's .pck, or with --textures-apart into <out>/textures/, for tools/pack_textures.gd to put them in packs of
## their own.
##
## The meshes have one surface for each kind of material (opaque, cut out, see-through) and not for each material: see
## "many materials in one surface" below, layers.json and shaders/world.gdshaderinc (MANY).
##
## The resources go to res://zones/<zone>/ (not in git; the editor can open them) and <out>/<zone>.pck (default:
## res://zones/). Files whose hash in the manifest is the one of the last run are not made again.

const FORMATS := [1.0, 2.0]    # 2: cells and houses (godot/export/join_far.py)
const CHUNK_TRIS := 8000        # triangles of repeated things in one node, about
const WATER_RADIUS := 10       # tiles: as far as the real ground, whose lake bed is dry
const COVER_M := 60.0          # BeamNG draws it to 30-50 m
const LAYER_PX := 1024
const LIGHTS_RADIUS := 6        # tiles: the lamps of a tile go into its scene of this radius
const MAX_BYTES := 1_500_000_000        # of a pack: GitHub takes files up to 2 GiB
const TEXTURES := 1            # raise when textures are made in another way
## Groups drawn without shadows: grass, and the small parts of the houses (frames, dirt, rafters), as in BeamNG.
const NO_SHADOW := ["cover", "buildings/house_looks"]
const BUILDER := 17            # raise when the output of this script changes: everything is made again

var GAME_FILE := RegEx.create_from_string("(?i)(^|\\s|/)(assets/(materials|meshes)|vehicles|gameengine|levels/(?!ticino/))")

var WATER := RegEx.create_from_string("(^|_)water(_|$)")

## Materials with a shader of their own, or that the game looks at by themselves: a surface for each.
var APART := RegEx.create_from_string("^(free_|tc_|ter_)|(^|_)water(_|$)")
const SETS := {"albedo": ["a", "t"], "normal": ["n", "n"], "orm": ["o", "o"]}
const PAINT := 8               # render priority of the paint and wear that lie on the roads: over all else see-through

var src := ""
var dst := ""
var manifest := {}
var materials := {}            # name -> ShaderMaterial
var mat_defs := {}
var done := {}                 # file -> hash, of the last run
var now := {}
var made := 0
var kept := 0
var apart := false
var errors: PackedStringArray = []


func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	var i := a.find("--textures-apart")
	if i >= 0:
		apart = true
		a.remove_at(i)
	if a.is_empty():
		printerr("usage: ... -- <exported zone folder> [<out folder>]")
		quit(2)
		return
	src = a[0].trim_suffix("/")
	quit(_run(a[1] if a.size() > 1 else "res://zones"))


func _run(out: String) -> int:
	var t0 := Time.get_ticks_msec()
	manifest = _json(src + "/manifest.json")
	if not manifest.get("format") in FORMATS:
		printerr("format %s, this builder reads %s" % [manifest.get("format"), FORMATS])
		return 1
	dst = "res://zones/" + str(manifest.zone)
	for d in ["terrain", "tiles", "mesh", "materials", "col"]:
		DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(dst + "/" + d))
	for d in ["textures", "arrays"]:
		DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://common/" + d))
	if FileAccess.file_exists(dst + "/build.json"):
		var b: Dictionary = _json(dst + "/build.json")
		if b.get("builder") == float(BUILDER):
			done = b.files

	mat_defs = _json(src + "/materials.json")
	_check_licences()
	_pavement()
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
	_write_json(dst + "/build.json", {"builder": BUILDER, "files": now})
	for f: String in done:
		if not now.has(f) and not f.begins_with("common/"):        # other zones may use a shared file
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


func _abs(file: String) -> String:
	return "res://" + file if file.begins_with("common/") else dst + "/" + file


## True if `file` (relative to the zone) has to be made; `key` is the hash of all it comes from.
func _stale(file: String, key: String) -> bool:
	now[file] = key
	# a shared file has its content's hash as its name
	if (done.get(file) == key or file.begins_with("common/")) and FileAccess.file_exists(_abs(file)):
		kept += 1
		return false
	made += 1
	return true


func _save(res: Resource, file: String) -> void:
	var path := _abs(file)
	var err := ResourceSaver.save(res, path, ResourceSaver.FLAG_COMPRESS)
	if err != OK:
		errors.append("%s: %s" % [path, error_string(err)])
	res.take_over_path(path)


func _check_licences() -> void:
	for n in mat_defs:
		var d: Dictionary = mat_defs[n]
		if str(d.get("licence", "")) == "" or str(d.get("source", "")) == "":
			errors.append("material %s: no licence or source" % n)
		elif GAME_FILE.search(str(d.source)) or "bcdl" in str(d.licence).to_lower():
			errors.append("material %s comes from BeamNG: %s" % [n, d.source])
	# origins.json says where every texture and mesh file comes from; shared/assets/check.py is the full check
	if FileAccess.file_exists(src + "/origins.json"):
		var origins := _json(src + "/origins.json")
		for f: String in origins:
			if GAME_FILE.search(str(origins[f])):
				errors.append("%s comes from BeamNG: %s" % [f, origins[f]])


# ---------------------------------------------------------------- materials
func _texture(rel: String, kind: String) -> Texture2D:
	var normal := kind == "normal"
	var how := "normal" if normal else ("orm" if kind == "orm" else "colour")
	var key := (FileAccess.get_sha256(_from(rel)) + how + str(TEXTURES)).sha256_text()
	var file := "common/textures/%s.res" % key.left(24)
	if _stale(file, key):
		var img := Image.load_from_file(_from(rel))
		if img == null:
			errors.append("texture " + rel)
			return null
		# BC1/BC3/BC5/BC7 want sides that are multiples of 4
		img.resize(maxi(4, (img.get_width() + 3) / 4 * 4), maxi(4, (img.get_height() + 3) / 4 * 4))
		img.generate_mipmaps(normal)
		img.compress(Image.COMPRESS_S3TC, Image.COMPRESS_SOURCE_NORMAL if normal else
				(Image.COMPRESS_SOURCE_GENERIC if kind == "orm" else Image.COMPRESS_SOURCE_SRGB))
		_save(ImageTexture.create_from_image(img), file)
	return load(_abs(file))


func _materials() -> void:
	_places()
	var many := PackedStringArray()
	for n: String in mat_defs:
		if APART.search(n):
			_alone(n)
		else:
			many.append(n)
	many.sort()
	_table(many)


## Where a picture is read from: the exported folder, or the game's own ones.
func _from(rel: String) -> String:
	return ProjectSettings.globalize_path(rel) if rel.begins_with("res://") else src + "/" + rel


## Zones made before the map's step stone_kerbs have the road's asphalt on their pavements: they get the one the step gives.
func _pavement() -> void:
	var d: Dictionary = mat_defs.get("mp_sidewalk", {})
	if not d.get("albedo") or _stem(d.albedo) != "asphalt_albedo":
		return
	for k: String in SETS:
		d[k] = "res://textures/walk_%s.png" % k
	d.color = [1, 1, 1, 1]
	d.roughness = 1.0
	d.uv_scale = [4.0 / 6.0, 4.0 / 6.0]


func _alone(n: String) -> void:
	var d: Dictionary = mat_defs[n]
	var tex := {}
	for k in ["albedo", "normal", "orm"]:
		if d.get(k):
			tex[k] = _texture(d[k], k)
	var file := "materials/%s.res" % n.validate_filename()
	var key := JSON.stringify(d)
	for k: String in tex:
		key += (tex[k] as Resource).resource_path if tex[k] else "-"
	if _stale(file, key.sha256_text()):
		_save(_material(n, d, tex), file)
	materials[n] = load(dst + "/" + file)


func _material(n: String, d: Dictionary, tex: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	if d.get("alpha") == "blend" and WATER.search(n):
		return _water(n, m)
	m.shader = load("res://shaders/world_%s%s.gdshader" % [d.get("alpha", "opaque"), "_2s" if d.get("two_sided", false) else ""])
	var c: Array = d.get("color", [1, 1, 1, 1])
	var uv: Array = d.get("uv_scale", [1, 1])
	m.set_shader_parameter("tint", Color(c[0], c[1], c[2], c[3]))
	m.set_shader_parameter("uv_scale", Vector2(uv[0], uv[1]))
	m.set_shader_parameter("roughness_k", d.get("roughness", 0.9))
	m.set_shader_parameter("metallic_k", d.get("metallic", 0.0))
	m.set_shader_parameter("cutoff", d.get("cutoff", 0.5))
	m.set_shader_parameter("vertex_colour", d.get("vertex_color", false))
	for k: String in tex:
		m.set_shader_parameter(k + "_tex", tex[k])
	m.set_shader_parameter("has_normal", tex.has("normal"))
	m.set_shader_parameter("has_orm", tex.has("orm"))
	if n == "bld_openings_lit":
		m.set_shader_parameter("glow", Color(1.0, 0.74, 0.42))
	m.render_priority = int(d.get("decal_order", 0))
	return m


## Lakes and rivers have a shader of their own; the colour is the shader's.
func _water(n: String, m: ShaderMaterial) -> ShaderMaterial:
	m.shader = load("res://shaders/water.gdshader")
	var river := "river" in n
	m.set_shader_parameter("river", river)
	m.set_shader_parameter("tint", Color(0.20, 0.235, 0.17) if river else Color(0.07, 0.17, 0.17))
	m.set_shader_parameter("clear_m", 2.2 if river else 3.0)
	m.set_shader_parameter("wave", 0.8 if river else 1.0)
	return m


# ---------------------------------------------------------------- many materials in one surface
# A surface is a draw and three buffers of at least 64 KB each on the card, and a house has six to ten materials. So the
# numbers of the materials are the rows of a table (materials/table.res), a vertex says its row (CUSTOM0, low byte and high
# byte; the other two are the marks of a wall, FORMAT.md), and the pictures that most zones use are layers of texture arrays, the same for all zones (layers.json, made by
# godot/export/layer_list.py). Any other picture stays by itself, and a surface can have one such set of pictures.
#
# For the game: table.res has the names of its rows as meta "names" and what is in it as "numbers" (20 for each row, as
# _table() writes them; the kind of surface is for world/surfaces.gd to fill in); a mesh has as meta "parts", for each surface, its
# row, first index and number of indices, one material after the other ([] for a surface of a material by itself).

var layers := {}               # set -> {picture's name: layer}
var layers_id := ""            # which layers.json: arrays of another one have other names
var rows := {}                 # material -> row
var layer_files := {}          # set -> {layer: file}
var table: ImageTexture
var _merged := {}              # what a merged material is made of -> ShaderMaterial


func _places() -> void:
	var text := FileAccess.get_file_as_string("res://tools/layers.json")
	layers_id = text.replace("\r", "").sha256_text().left(8)
	var list: Dictionary = JSON.parse_string(text)
	for k: String in list:
		layers[k] = {}
		for i in (list[k] as Array).size():
			layers[k][list[k][i]] = i


## The file name of a picture without the hash of its content.
static func _stem(rel: String) -> String:
	var n := rel.get_file().get_basename()
	return n.left(-9) if n.length() > 9 and n[-9] == "_" and n.right(8).is_valid_hex_number() else n


## Where a picture of a material lies: -1 none, a layer of the 1024 arrays, 1000 + one of the 2048 arrays, 2000 by itself.
func _place(d: Dictionary, k: String) -> int:
	if not d.get(k):
		return -1
	var what := "%s %s %s" % [k, d.get("alpha", "opaque"), d[k]]
	if not _placed.has(what):
		_placed[what] = _find_place(d, k)
	return _placed[what]


var _placed := {}


func _find_place(d: Dictionary, k: String) -> int:
	var name := _stem(d[k])
	for big in 2:
		var s: String = SETS[k][0 if d.get("alpha", "opaque") == "opaque" else 1] + str(big + 1)
		if layers[s].has(name):
			var i: int = layers[s][name]
			_layer(d[k], s, i)
			return big * 1000 + i
	return 2000


## A picture as one layer: compressed as the whole array has to be, and of its size.
func _layer(rel: String, s: String, i: int) -> void:
	var key := (FileAccess.get_sha256(_from(rel)) + s + str(TEXTURES)).sha256_text()
	var file := "common/textures/layer_%s_%s_%d_%s.res" % [layers_id, s, i, key.left(16)]
	var had: String = layer_files.get_or_add(s, {}).get_or_add(i, file)
	if had != file:
		errors.append("%s: two pictures for layer %d of %s" % [rel, i, s])
	elif not now.has(file) and _stale(file, key):
		var img := Image.load_from_file(_from(rel))
		if img == null:
			errors.append("texture " + rel)
			return
		_save(TextureArrays.layer(img, s), file)


func _table(names: PackedStringArray) -> void:
	if names.size() > 65535:
		errors.append("more materials than a vertex can tell")
		return
	var nums := PackedFloat32Array()
	for i in names.size():
		var n := names[i]
		var d: Dictionary = mat_defs[n]
		rows[n] = i
		var c: Array = d.get("color", [1, 1, 1, 1])
		var tint := Color(c[0], c[1], c[2], c[3]).srgb_to_linear()
		var uv: Array = d.get("uv_scale", [1, 1])
		var glow := Color(1.0, 0.74, 0.42).srgb_to_linear() if n == "bld_openings_lit" else Color.BLACK
		nums.append_array([tint.r, tint.g, tint.b, tint.a,
				d.get("roughness", 0.9), d.get("metallic", 0.0), d.get("cutoff", 0.5), 0.0,
				_place(d, "albedo"), _place(d, "normal"), _place(d, "orm"), -1.0,
				uv[0], uv[1], 1.0 if d.get("vertex_color", false) else 0.0, 0.0,
				glow.r, glow.g, glow.b, 0.0])
	if names.is_empty():
		return
	if _stale("materials/table.res", (JSON.stringify(names) + nums.to_byte_array().hex_encode()).sha256_text()):
		var t := ImageTexture.create_from_image(Image.create_from_data(5, names.size(), false, Image.FORMAT_RGBAF, nums.to_byte_array()))
		t.set_meta("names", names)
		t.set_meta("numbers", nums)
		_save(t, "materials/table.res")
	table = load(dst + "/materials/table.res")
	# in one zone's own .pck the arrays are made of what the zone has; else tools/pack_textures.gd makes them of all zones
	for s: String in layers:
		var file := "common/arrays/%s_%s.ctexarray" % [layers_id, s]
		var some := {}
		if not apart:
			some = layer_files.get(s, {}).duplicate()
			for i: int in some:
				some[i] = "res://" + some[i]
			now[file] = ""
		var err := TextureArrays.write("res://" + file, s, some)
		if err != OK:
			errors.append("%s: %s" % [file, error_string(err)])


## What a material needs of its own in a merged surface: its pictures that are in no array.
func _own(d: Dictionary) -> String:
	var out := ""
	for k: String in SETS:
		if d.get(k) and _place(d, k) == 2000:
			out += k + "=" + str(d[k]) + ";"
	return out


## Which surface a material goes to: how it is drawn, and for paint a second kind, as it has to lie over other things.
func _look(d: Dictionary) -> String:
	var a: String = d.get("alpha", "opaque")
	return a + "_many" + ("_2s" if d.get("two_sided", false) else "") + (":paint" if a == "blend" and int(d.get("decal_order", 0)) > 0 else "")


func _many(look: String, own: String, first: int) -> ShaderMaterial:
	# paint with a picture of its own keeps its place among the other paint
	var priority := (PAINT if own == "" else first) if look.ends_with(":paint") else 0
	var key := "%s|%s|%d" % [look, own, priority]
	if not _merged.has(key):
		var file := "materials/%s_%s.res" % [look.replace(":", "_"), key.sha256_text().left(12)]
		var tex := {}
		for part in own.split(";", false):
			tex[part.get_slice("=", 0)] = _texture(part.get_slice("=", 1), part.get_slice("=", 0))
		if _stale(file, (key + layers_id + str(now["materials/table.res"])).sha256_text()):
			var m := ShaderMaterial.new()
			m.shader = load("res://shaders/world_%s.gdshader" % look.get_slice(":", 0))
			m.render_priority = priority
			m.set_shader_parameter("table", table)
			for k: String in SETS:
				var s: String = SETS[k][0 if look.begins_with("opaque") else 1]
				m.set_shader_parameter(k + "_small", load("res://common/arrays/%s_%s1.ctexarray" % [layers_id, s]))
				m.set_shader_parameter(k + "_big", load("res://common/arrays/%s_%s2.ctexarray" % [layers_id, s]))
				if tex.has(k):
					m.set_shader_parameter(k + "_tex", tex[k])
			_save(m, file)
		_merged[key] = load(dst + "/" + file)
	return _merged[key]


## The surfaces of a mesh in groups that become one surface each: [look, own pictures, [surfaces]]. A material whose pictures
## are all in the arrays goes with any other of its look.
func _groups(surfaces: Array) -> Array:
	var by := {}
	var out := []
	for s: Dictionary in surfaces:
		if not rows.has(s.material):
			out.append(["", s.material, [s]])
			continue
		var d: Dictionary = mat_defs[s.material]
		by.get_or_add(_look(d), {}).get_or_add(_own(d), []).append(s)
	for look: String in by:
		var g: Dictionary = by[look]
		if g.has("") and g.size() > 1:
			var free: Array = g[""]
			g.erase("")
			g[g.keys()[0]].append_array(free)
		for own: String in g:
			# paint from below to above, else by row
			g[own].sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
				var x := int(mat_defs[a.material].get("decal_order", 0)) * 65536 + int(rows[a.material])
				return x < int(mat_defs[b.material].get("decal_order", 0)) * 65536 + int(rows[b.material]))
			out.append([look, own, g[own]])
	return out


## The arrays of several surfaces one after the other, with what any of them has.
func _join(list: Array, names: Array) -> Array:
	var has := {}
	for a: Array in list:
		for k in [Mesh.ARRAY_TEX_UV, Mesh.ARRAY_TEX_UV2, Mesh.ARRAY_COLOR, Mesh.ARRAY_TANGENT]:
			if a[k] != null:
				has[k] = true
	var out := []
	out.resize(Mesh.ARRAY_MAX)
	var pos := PackedVector3Array()
	var normal := PackedVector3Array()
	var uv := PackedVector2Array()
	var uv2 := PackedVector2Array()
	var colour := PackedColorArray()
	var tangent := PackedFloat32Array()
	var row := PackedByteArray()
	var index := PackedInt32Array()
	var parts := PackedInt32Array()
	for i in list.size():
		var a: Array = list[i]
		var base := pos.size()
		var n := (a[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()
		pos.append_array(a[Mesh.ARRAY_VERTEX])
		if a[Mesh.ARRAY_NORMAL] != null:
			normal.append_array(a[Mesh.ARRAY_NORMAL])
		else:
			var up := PackedVector3Array()
			up.resize(n)
			up.fill(Vector3.UP)
			normal.append_array(up)
		if has.has(Mesh.ARRAY_TEX_UV):
			if a[Mesh.ARRAY_TEX_UV] != null:
				uv.append_array(a[Mesh.ARRAY_TEX_UV])
			uv.resize(base + n)
		if has.has(Mesh.ARRAY_TEX_UV2):
			if a[Mesh.ARRAY_TEX_UV2] != null:
				uv2.append_array(a[Mesh.ARRAY_TEX_UV2])
			uv2.resize(base + n)
		if has.has(Mesh.ARRAY_COLOR):
			if a[Mesh.ARRAY_COLOR] != null:
				colour.append_array(a[Mesh.ARRAY_COLOR])
			else:
				var white := PackedColorArray()
				white.resize(n)
				white.fill(Color.WHITE)
				colour.append_array(white)
		if has.has(Mesh.ARRAY_TANGENT):
			if a[Mesh.ARRAY_TANGENT] != null:
				tangent.append_array(a[Mesh.ARRAY_TANGENT])
			else:
				var east := PackedColorArray()        # four numbers each
				east.resize(n)
				east.fill(Color(1, 0, 0, 1))
				tangent.append_array(east.to_byte_array().to_float32_array())
		var r: int = rows[names[i]]
		var some := PackedInt32Array()
		some.resize(n)
		some.fill(r)                                  # low byte, high byte, and of a wall where its foot and its top are
		if a.size() > Mesh.ARRAY_MAX:
			var marks: PackedInt32Array = a[Mesh.ARRAY_MAX]
			for k in n:
				some[k] = r | marks[k]
		row.append_array(some.to_byte_array())
		var idx: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		parts.append_array([r, index.size(), idx.size()])
		if base > 0:
			for t in idx.size():
				idx[t] += base
		index.append_array(idx)
	out[Mesh.ARRAY_VERTEX] = pos
	out[Mesh.ARRAY_NORMAL] = normal
	if has.has(Mesh.ARRAY_TEX_UV):
		out[Mesh.ARRAY_TEX_UV] = uv
	if has.has(Mesh.ARRAY_TEX_UV2):
		out[Mesh.ARRAY_TEX_UV2] = uv2
	if has.has(Mesh.ARRAY_COLOR):
		out[Mesh.ARRAY_COLOR] = colour
	if has.has(Mesh.ARRAY_TANGENT):
		out[Mesh.ARRAY_TANGENT] = tangent
	out[Mesh.ARRAY_CUSTOM0] = row
	out[Mesh.ARRAY_INDEX] = index
	return [out, parts]


# ---------------------------------------------------------------- meshes

func _meshes() -> void:
	for id: String in manifest.meshes:
		var raw := FileAccess.get_file_as_bytes("%s/mesh/%s.tdm" % [src, id])
		if raw.slice(0, 4).get_string_from_ascii() != "TDM1":
			errors.append("mesh %s: not a TDM1 file" % id)
			continue
		var hl := raw.decode_u32(4)
		var head: Dictionary = JSON.parse_string(raw.slice(8, 8 + hl).get_string_from_utf8())
		var lods: Array = head.lods
		# the rows and the materials it is made with count too
		var key := str(manifest.meshes[id]) + layers_id
		for l: Dictionary in lods:
			for u: Dictionary in l.surfaces:
				if not mat_defs.has(u.material):
					errors.append("mesh %s: unknown material %s" % [id, u.material])
					return
				key += "%s %d %s;" % [u.material, rows.get(u.material, -1), _look(mat_defs[u.material]) + _own(mat_defs[u.material]) if rows.has(u.material) else ""]
		key = key.sha256_text()
		mesh_tris[id] = lods.map(func(l: Dictionary) -> int: return int(l.surfaces.reduce(
				func(n: float, u: Dictionary) -> float: return n + u.indices, 0.0) / 3))
		mesh_ends[id] = lods.map(func(l: Dictionary) -> float: return l.end_m)
		for i in lods.size():
			var file := "mesh/%s_%d.res" % [id, i]
			if _stale(file, key):
				_save(_mesh(id, lods[i].surfaces, raw, 8 + hl), file)


var mesh_tris := {}            # mesh id -> [triangles of each level]
var mesh_ends := {}            # mesh id -> [end_m of each level]


func _part(raw: PackedByteArray, base: int, off: Variant, bytes: int) -> PackedByteArray:
	return raw.slice(base + int(off), base + int(off) + bytes)


func _mesh(id: String, surfaces: Array, raw: PackedByteArray, base: int) -> ArrayMesh:
	var mesh := ArrayMesh.new()
	var parts := []
	for g: Array in _groups(surfaces):
		var list := []
		for s: Dictionary in g[2]:
			var a := _arrays(id, s, raw, base)
			if a.is_empty():
				return mesh
			list.append(a)
		if g[0] == "":
			mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, list[0].slice(0, Mesh.ARRAY_MAX))
			mesh.surface_set_material(mesh.get_surface_count() - 1, materials[g[1]])
			parts.append(PackedInt32Array())
			continue
		var j := _join(list, g[2].map(func(s: Dictionary) -> String: return s.material))
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, j[0], [], {}, Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
		mesh.surface_set_material(mesh.get_surface_count() - 1,
				_many(g[0], g[1], int(mat_defs[g[2][0].material].get("decal_order", 0))))
		parts.append(j[1])
	mesh.set_meta("parts", parts)
	return mesh


## The arrays of one surface of the package, [] when they are not as the header says.
func _arrays(id: String, s: Dictionary, raw: PackedByteArray, base: int) -> Array:
	var n := int(s.verts)
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = _part(raw, base, s.pos, n * 12).to_vector3_array()
	if s.get("normal") != null:
		a[Mesh.ARRAY_NORMAL] = _part(raw, base, s.normal, n * 12).to_vector3_array()
	if s.get("uv") != null:
		a[Mesh.ARRAY_TEX_UV] = _part(raw, base, s.uv, n * 8).to_vector2_array()
	if s.get("uv2") != null and manifest.format > 1.0:        # before: only the marks of house_looks, for the map's steps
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
		return []
	a[Mesh.ARRAY_INDEX] = idx
	var def: Dictionary = mat_defs.get(s.material, {})
	if def.is_empty():
		errors.append("mesh %s: unknown material %s" % [id, s.material])
		return []
	if def.get("normal") and a[Mesh.ARRAY_NORMAL] != null and a[Mesh.ARRAY_TEX_UV] != null:
		var st := SurfaceTool.new()
		st.create_from_arrays(a)
		st.generate_tangents()
		a = st.commit_to_arrays()
	if s.get("marks") != null and (a[Mesh.ARRAY_VERTEX] as PackedVector3Array).size() == n:
		a.append(_part(raw, base, s.marks, n * 4).to_int32_array())        # behind the arrays that Godot knows
	return a


# ---------------------------------------------------------------- terrain
func _terrain_raw(k: String) -> PackedByteArray:
	if not manifest.tiles.has(k) and not manifest.get("border", {}).has(k):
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
		var px := LAYER_PX if "".join(names) != "" else 512
		# a layer that has only a colour gets a soft grain of our own, so that the ground is not one flat patch
		var fnl := FastNoiseLite.new()
		fnl.frequency = 0.02
		fnl.fractal_octaves = 6
		fnl.fractal_gain = 0.75
		var grain := fnl.get_seamless_image(512, 512)
		grain.convert(Image.FORMAT_RGB8)
		for y in 512:
			for x in 512:
				grain.set_pixel(x, y, Color.WHITE * clampf(0.93 + (grain.get_pixel(x, y).r - 0.5) * 0.42, 0.0, 1.0))
		for n in names:
			var img := grain
			if n != "":
				img = Image.load_from_file(src + "/" + n)
				img.convert(Image.FORMAT_RGB8)
			img = img.duplicate()
			img.resize(px, px, Image.INTERPOLATE_LANCZOS)
			img.generate_mipmaps()
			img.compress(Image.COMPRESS_S3TC, Image.COMPRESS_SOURCE_SRGB)
			imgs.append(img)
		var arr := TerrainLayers.new()
		arr.images = imgs
		_save(arr, "terrain/layers.res")
	var todo: Array[String] = []
	for k: String in manifest.tiles:
		var c := Vector2i(int(k.get_slice("_", 0).replace("m", "-")), int(k.get_slice("_", 1).replace("m", "-")))
		# the border comes from the eight tiles round it
		var around := ""
		for dy in [-1, 0, 1]:
			for dx in [-1, 0, 1]:
				var q := "%d_%d" % [c.x + dx, c.y + dy]
				around += str(manifest.tiles[q].terrain if manifest.tiles.has(q) else manifest.get("border", {}).get(q, "-"))
		if _stale("terrain/%s.res" % k, around.sha256_text()):
			todo.append(k)
	# worked out on all cores, saved here
	for at in range(0, todo.size(), 32):
		var some := todo.slice(at, at + 32)
		var out := []
		out.resize(some.size())
		WorkerThreadPool.wait_for_group_task_completion(WorkerThreadPool.add_group_task(
				func(i: int) -> void: out[i] = _terrain_tile(some[i]), some.size()))
		for i in some.size():
			if out[i] == null:
				errors.append("terrain %s: wrong size" % some[i])
			else:
				_save(out[i], "terrain/%s.res" % some[i])


func _terrain_tile(k: String) -> TerrainTileData:
	var c := Vector2i(int(k.get_slice("_", 0)), int(k.get_slice("_", 1)))
	const V := 257
	const Q := 256
	const LAY := V * V * 2
	var raw := _terrain_raw(k)
	if raw.size() != LAY + Q * Q:
		return null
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
	var around: Array[PackedByteArray] = []
	for dy in [-1, 0, 1]:
		for dx in [-1, 0, 1]:
			around.append(raw if dx == 0 and dy == 0 else _terrain_raw("%d_%d" % [c.x + dx, c.y + dy]))
	d.drops = _drops(around, scale)
	return d


## How much the vertices of the coarse detail levels (a sample every 2, 4, 8, 16, 32) go down, so that the coarse ground
## stays under the exact one: otherwise it comes up through the roads far away, now here and now there while driving.
## A vertex goes down by the most any square round it is too high, also squares of the next tiles, so that both tiles
## say the same on their edge. On the edge of the zone, where the next tile is not known, only the edge itself counts,
## which both zones have.
func _drops(around: Array[PackedByteArray], scale: float) -> Image:
	const V := 257
	var out := PackedFloat32Array()
	out.resize(129 * 253)
	var row := 0
	for step: int in [2, 4, 8, 16, 32]:
		var n := 256 / step
		var most := 0.35 * step * 1.5
		# the squares, with one row more on every side
		var over := PackedFloat32Array()
		over.resize((n + 2) * (n + 2))
		for y in n + 2:
			for x in n + 2:
				var tx := 0 if x == 0 else (2 if x == n + 1 else 1)
				var ty := 0 if y == 0 else (2 if y == n + 1 else 1)
				var h := around[ty * 3 + tx]
				if not h.is_empty():
					over[y * (n + 2) + x] = _over(h, posmod(x - 1, n) * step, posmod(y - 1, n) * step, step)
		var raw := around[4]
		for y in n + 1:
			for x in n + 1:
				var known := true
				for ty in [1 if y > 0 else 0, 1 if y < n else 2]:
					for tx in [1 if x > 0 else 0, 1 if x < n else 2]:
						known = known and not around[ty * 3 + tx].is_empty()
				var v := 0.0
				if known:
					var a := y * (n + 2) + x
					v = maxf(maxf(over[a], over[a + 1]), maxf(over[a + n + 2], over[a + n + 3])) * scale
				elif (x == 0 or x == n) and (y == 0 or y == n):
					v = most * 0.3
				else:
					var stride := V if x == 0 or x == n else 1
					var at := (y * V + x) * step
					for from: int in [at, at - stride * step]:
						var p := raw.decode_u16(from * 2)
						var q := raw.decode_u16((from + stride * step) * 2)
						for i in range(1, step):
							v = maxf(v, (lerpf(p, q, float(i) / step) - raw.decode_u16((from + stride * i) * 2)) * scale)
				out[(row + y) * 129 + x] = minf(v, most)
		row += n + 1
	var img := Image.create_from_data(129, 253, false, Image.FORMAT_RF, out.to_byte_array())
	img.convert(Image.FORMAT_RH)
	return img


## The most (in the file's units) the two big triangles of a square lie over the samples inside it.
static func _over(h: PackedByteArray, x0: int, y0: int, step: int) -> float:
	const V := 257
	var a := h.decode_u16((y0 * V + x0) * 2)
	var b := h.decode_u16((y0 * V + x0 + step) * 2)
	var c := h.decode_u16(((y0 + step) * V + x0) * 2)
	var d := h.decode_u16(((y0 + step) * V + x0 + step) * 2)
	var most := 0.0
	for j in step + 1:
		var at := ((y0 + j) * V + x0) * 2
		for i in step + 1:
			var z: float
			if j >= i:
				z = a + float((d - c) * i + (c - a) * j) / step
			else:
				z = a + float((b - a) * i + (d - b) * j) / step
			most = maxf(most, z - h.decode_u16(at + i * 2))
	return most


# ---------------------------------------------------------------- objects
func _tiles() -> void:
	for k: String in manifest.tiles:
		var t: Dictionary = _json("%s/tiles/%s.json" % [src, k])
		var by_radius := {}
		for o: Dictionary in t.get("objects", []):
			if str(o.group).begins_with("water") or str(o.group).begins_with("level_objects/Water"):
				o.radius = WATER_RADIUS
			by_radius.get_or_add(int(o.radius), [[], []])[0].append(o)
		for g: Dictionary in t.get("instances", []):
			by_radius.get_or_add(int(g.radius), [[], []])[1].append(g)
		var lights: Array = t.get("lights", [])
		var shops: Array = t.get("shops", [])
		if not lights.is_empty() or not shops.is_empty():
			by_radius.get_or_add(LIGHTS_RADIUS, [[], []])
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
				key += str(mesh_ends[o.mesh]) + str(mesh_tris[o.mesh])
			var here: Array = lights if r == LIGHTS_RADIUS else []
			if not here.is_empty():
				key += JSON.stringify(here)
			var glass: Array = shops if r == LIGHTS_RADIUS else []
			if not glass.is_empty():
				key += JSON.stringify(glass)
			if _stale(file, key.sha256_text()):
				_tile_scene(file, by_radius[r][0], by_radius[r][1], here, glass)
		manifest.tiles[k].radii = radii


func _v3(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


func _level(node: GeometryInstance3D, ends: Array, i: int) -> void:
	node.visibility_range_begin = ends[i - 1] if i > 0 else 0.0
	node.visibility_range_end = ends[i]
	node.visibility_range_end_margin = 0.0
	node.gi_mode = GeometryInstance3D.GI_MODE_DISABLED


const CASTS_FAR := ["buildings"]        # the joined meshes of other groups begin beyond the reach of the sun's shadows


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


## Street lamps as seven numbers each (place in the tile, colour, range), for night_lights.gd.
func _lights(list: Array) -> PackedFloat32Array:
	var out := PackedFloat32Array()
	for l: Dictionary in list:
		var c: Array = l.get("color", [1, 0.8, 0.6])
		out.append_array([l.p[0], l.p[1], l.p[2], c[0], c[1], c[2], l.get("range", 40.0)])
	return out


const FLAT_M := 0.5             # a road piece no higher over the ground than this throws no shadow one sees
var _heights := {}             # tile -> its samples


## No vertex of a mesh is more than FLAT_M over the ground; beyond the zone's ground: not known, so no.
func _lies_flat(file: String, mi: MeshInstance3D) -> bool:
	const V := 257
	var tile := file.get_file()
	var at := Vector2i(int(tile.get_slice("_", 0)), int(tile.get_slice("_", 1)))
	var scale := float(manifest.max_height) / 65535.0
	for s in mi.mesh.get_surface_count():
		for v: Vector3 in mi.mesh.surface_get_arrays(s)[Mesh.ARRAY_VERTEX]:
			var p := mi.transform * v
			var x := p.x / float(manifest.square)
			var y := -p.z / float(manifest.square)
			var t := at + Vector2i(floori(x / (V - 1)), floori(y / (V - 1)))
			var k := "%d_%d" % [t.x, t.y]
			if not _heights.has(k):
				_heights[k] = _terrain_raw(k)
			var raw: PackedByteArray = _heights[k]
			if raw.is_empty():
				return false
			x -= (t.x - at.x) * (V - 1)
			y -= (t.y - at.y) * (V - 1)
			var i := mini(int(x), V - 2)
			var j := mini(int(y), V - 2)
			var fx := x - i
			var fy := y - j
			var h := lerpf(lerpf(raw.decode_u16((j * V + i) * 2), raw.decode_u16((j * V + i + 1) * 2), fx),
					lerpf(raw.decode_u16(((j + 1) * V + i) * 2), raw.decode_u16(((j + 1) * V + i + 1) * 2), fx), fy)
			if p.y > float(manifest.z0) + h * scale + FLAT_M:
				return false
	return true


func _tile_scene(file: String, objects: Array, instances: Array, lights: Array, shops: Array = []) -> void:
	var root := Node3D.new()
	if not shops.is_empty():                       # eight numbers each, for shop_lights.gd
		var all := PackedFloat32Array()
		for w: Array in shops:
			all.append_array(w)
		root.set_meta("shops", all)
	if not lights.is_empty():
		root.set_meta("lights", _lights(lights))
	for o: Dictionary in objects:
		var q: Array = o.get("q", [0, 0, 0, 1])
		var b := Basis(Quaternion(q[0], q[1], q[2], q[3]).normalized()).scaled_local(_v3(o.get("s", [1, 1, 1])))
		var ends: Array = mesh_ends[o.mesh]
		for i in ends.size():
			var mi := MeshInstance3D.new()
			mi.mesh = load("%s/mesh/%s_%d.res" % [dst, o.mesh, i])
			mi.transform = Transform3D(b, _v3(o.p))
			if o.group in NO_SHADOW or o.has("cells") and not o.group in CASTS_FAR:
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_level(mi, ends, i)
			if str(o.group).begins_with("roads/") and not o.has("cells") and _lies_flat(file, mi):
				mi.set_meta("flat", true)
			if i == 0:
				mi.set_meta("id", o.id)
				mi.set_meta("editable", o.get("editable", false))
				if o.get("solid", false):
					_solid(root, mi)
			mi.add_to_group("g_" + str(o.group).get_slice("/", 0), true)
			if o.has("cells"):                         # the last levels of many pieces (godot/export/join_far.py)
				mi.set_meta("cells", int(o.cells))
				mi.set_meta("joined", o.mesh)
				mi.set_meta("half", mi.mesh.get_aabb().size.length() / 2.0)
			if o.has("far"):                           # one of these pieces
				mi.set_meta("far", o.far)
				mi.set_meta("cell", int(o.cell))
				mi.set_meta("mid", _v3(o.mid))
			if (i < ends.size() - 1 or o.has("far")) and InstanceChunk.may_leave(mi.mesh.resource_path):
				# only named: the game reads it when the car comes near, a coarser one stands in for it until then
				if not o.has("far"):
					mi.set_meta("mid", mi.mesh.get_aabb().get_center())
				mi.set_meta("soft", InstanceChunk.own_shaders(mi))
				mi.set_meta("away", mi.mesh.resource_path)
				mi.mesh = null
			mi.name = "o%d" % root.get_child_count()      # the engine's own "@MeshInstance3D@4729" is given again in the running game
			root.add_child(mi)
			mi.owner = root
	for g: Dictionary in instances:
		_instances(root, g)
	var ps := PackedScene.new()
	ps.pack(root)
	_save(ps, file)
	root.free()


## Side of the squares for `n` instances of `tris` triangles in a tile: the biggest with few enough triangles in one, as
## every square is a node and a draw.
static func _side(n: int, tris: int, most: int) -> float:
	for parts: int in [1, 2, 4]:
		if n * tris <= most * parts * parts:
			return 384.0 / parts
	return 48.0


## Repeated things: a node for every detail level and square. Which instances of a node are drawn is decided one by one in
## the shader (InstanceChunk.lod), so the squares can be big, and bigger for the coarse levels.
func _instances(root: Node3D, g: Dictionary) -> void:
	var xf: Array = g.xf
	var cover: bool = g.group == "cover"         # verge grass: tens of thousands, seen only near
	var ends: Array = mesh_ends[g.mesh]
	if cover and g.radius <= 1:
		ends = ends.map(func(e: float) -> float: return COVER_M if e == 0.0 else minf(e, COVER_M))
	var side := 0.0
	for l in ends.size():
		# what can be thrown about needs the same squares in all levels (near_solids.gd)
		if l == 0 or g.group == "forest" or cover:
			side = _side(xf.size(), mesh_tris[g.mesh][l], CHUNK_TRIS)
		var chunks := {}
		for i in xf.size():
			chunks.get_or_add(Vector2i(floori(xf[i][0] / side), floori(xf[i][2] / side)), []).append(i)
		var begin: float = ends[l - 1] if l > 0 else 0.0
		for c: Vector2i in chunks:
			var list: Array = chunks[c]
			# in the middle of its instances: the node's distance goes by it
			var low := _v3(xf[list[0]])
			var high := low
			for n: int in list:
				low = low.min(_v3(xf[n]))
				high = high.max(_v3(xf[n]))
			var mid := (low + high) / 2
			var half := low.distance_to(high) / 2 + 5.0
			var node := InstanceChunk.new()
			node.mesh = load("%s/mesh/%s_%d.res" % [dst, g.mesh, l])
			var buf := PackedFloat32Array()
			var ids := PackedStringArray()
			for n: int in list:
				var v: Array = xf[n]
				var b := Basis(Quaternion(v[3], v[4], v[5], v[6]).normalized()).scaled(Vector3.ONE * v[7])
				var o := _v3(v) - mid
				buf.append_array([b.x.x, b.y.x, b.z.x, o.x, b.x.y, b.y.y, b.z.y, o.y, b.x.z, b.y.z, b.z.z, o.z])
				if l == 0 and g.has("ids"):
					ids.append(g.ids[n])
			node.xf = buf
			node.half = half
			node.position = mid
			if begin > 0.0 or ends[l] > 0.0:
				node.lod = Vector3(begin, ends[l], 12.0 if cover and g.radius <= 1 else 0.0)
			node.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			node.visibility_range_begin = maxf(0.0, begin - half)
			node.visibility_range_end = ends[l] + half if ends[l] > 0.0 else 0.0
			if g.group in NO_SHADOW:
				node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			node.set_meta("level", l)
			if l == 0:
				node.set_meta("ids", ids)
			node.add_to_group("g_" + str(g.group).get_slice("/", 0), true)
			node.name = "o%d" % root.get_child_count()      # the engine's own "@MeshInstance3D@4729" is given again in the running game
			root.add_child(node)
			node.owner = root


# ---------------------------------------------------------------- collision and pck
func _collision() -> void:
	for c: String in manifest.col:
		var file := "col/%s.bin" % c
		if _stale(file, str(manifest.col[c])):
			DirAccess.copy_absolute(src + "/" + file, ProjectSettings.globalize_path(dst + "/" + file))


## <zone>.pck, and <zone>.part1.pck and so on when the zone is bigger than MAX_BYTES. "parts" in the manifest is how many
## there are in all.
func _pack(path: String) -> Error:
	var folder := path.get_base_dir() + "/textures"
	if apart:
		DirAccess.make_dir_recursive_absolute(folder)
	var parts: Array[Array] = [[]]
	var size := 0
	for f: String in now:
		var from := ProjectSettings.globalize_path(_abs(f))
		if apart and f.begins_with("common/"):
			var err := DirAccess.copy_absolute(from, folder + "/" + f.get_file())
			if err != OK:
				return err
			continue
		if "/layer_" in f:                             # it is in its array
			continue
		size += FileAccess.open(from, FileAccess.READ).get_length()
		if size > MAX_BYTES:
			parts.append([])
			size = 0
		parts[-1].append(f)
	manifest.parts = parts.size()
	_write_json(dst + "/manifest.json", manifest)
	parts[0].append("manifest.json")
	for i in parts.size():
		var p := PCKPacker.new()
		var err := p.pck_start(path if i == 0 else "%s.part%d.pck" % [path.get_basename(), i])
		for f: String in parts[i]:
			if err == OK:
				err = p.add_file(_abs(f), ProjectSettings.globalize_path(_abs(f)))
		if err == OK:
			err = p.flush()
		if err != OK:
			return err
	return OK
