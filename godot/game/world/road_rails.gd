class_name RoadRails
## The guard rails and railings that the game brings along (res://rails, modelled by godot/rails/make_rails.py). A package says where
## a piece stands; its own simple mesh is not drawn. The pieces keep their places and numbers, so what goes by them (solids, bending,
## parting) works as before. Packages need nothing for it.

## Part of the file's name in a package -> the model, longest first.
const MODELS := {"guardrails_basic_end_ccw": "guardrail_end_ccw", "guardrails_basic_end_cw": "guardrail_end_cw", "guardrails_basic": "guardrail",
		"railing_bars": "railing_bars", "railing_pipes": "railing_pipes"}
const SPANS := [0.0, 28.0, 90.0, 0.0]          ## m: where each level begins; the last one has no end
const PAINT := {"railing_bars": Color(0.60, 0.62, 0.64)}          ## a greyer, older zinc

const PITCH := {"guardrail": 2.8, "railing_bars": 2.0, "railing_pipes": 2.0}          ## m from one piece of a row to the next

static var _meshes := {}                       # model -> [mesh of every level]
static var _off := Game.option("rails") == "old"          # to compare


## On the main thread, before the map loads.
static func setup() -> void:
	if _off or not _meshes.is_empty():
		return
	for model: String in MODELS.values():
		var mat := material(PAINT.get(model, Color(0.90, 0.91, 0.92)))
		var levels := []
		for l in SPANS.size() - 1:
			var m: Mesh = load("res://rails/mesh/%s_%d.res" % [model, l])
			m.surface_set_material(0, mat)
			levels.append(m)
		_meshes[model] = levels


static func material(tint: Color) -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/world_opaque.gdshader")
	mat.set_shader_parameter("albedo_tex", load("res://rails/zinc_albedo.png"))
	mat.set_shader_parameter("orm_tex", load("res://rails/zinc_orm.png"))
	mat.set_shader_parameter("has_orm", true)
	mat.set_shader_parameter("vertex_colour", true)
	mat.set_shader_parameter("roughness_k", 1.0)
	mat.set_shader_parameter("metallic_k", 1.0)
	mat.set_shader_parameter("tint", tint)
	return mat


static func model_of(path: String) -> String:
	var n := path.get_file()
	for k: String in MODELS:
		if k in n:
			return MODELS[k]
	return ""


## On a worker thread, before the tile is in the scene. The coarser levels follow their chunk: NearSolids tells them by that.
static func fit(root: Node) -> void:
	if _meshes.is_empty():
		return
	join(root)
	for n in root.get_children():
		var c := n as InstanceChunk
		if c == null or c.mesh == null:
			continue
		var model := model_of(c.mesh.resource_path)
		if model == "":
			continue
		if c.get_meta("level", 0) > 0:
			root.remove_child(c)
			c.free()
			continue
		var before: InstanceChunk = c
		for l in SPANS.size() - 1:
			var d := c
			if l > 0:
				d = InstanceChunk.new()
				d.xf = c.xf
				d.half = c.half
				d.position = c.position
				d.gi_mode = c.gi_mode
				d.cast_shadow = c.cast_shadow
				d.set_meta("level", l)
				for g in c.get_groups():
					d.add_to_group(g)
				before.add_sibling(TreeLibrary.named(d))
				before = d
			d.mesh = _meshes[model][l]
			d.lod = Vector3(SPANS[l], SPANS[l + 1], 0.0)
			d.visibility_range_begin = maxf(0.0, SPANS[l] - c.half)
			d.visibility_range_end = SPANS[l + 1] + c.half if SPANS[l + 1] > 0.0 else 0.0


## The packages lay every piece by its own ground, so on a slope or a bend the ends of two neighbours stand up to half a metre apart, like
## stairs. Here each piece goes from the middle of one joint to the middle of the next. Rows are not followed over a tile's edge.
static func join(root: Node) -> void:
	var rows := {}                              # pitch -> [[chunk, number, middle, way, across]]
	for n in root.get_children():
		var c := n as InstanceChunk
		if c == null or c.mesh == null or c.get_meta("level", 0) > 0:
			continue
		var pitch: float = PITCH.get(model_of(c.mesh.resource_path), 0.0)
		if pitch > 0.0:
			for i in c.xf.size() / 12:
				var x := NearSolids._xf(c, i)
				rows.get_or_add(pitch, []).append([c, i, c.position + x.origin, x.basis.x.normalized(), x.basis.z.normalized(), x.basis.get_scale().x])
	for pitch: float in rows:
		var all: Array = rows[pitch]
		var cells := {}
		for k in all.size():
			cells.get_or_add(Vector2i(floori(all[k][2].x / 2.0), floori(all[k][2].z / 2.0)), []).append(k)
		var from := {}                          # piece -> the joint at its beginning, and at its end
		var to := {}
		var next := {}
		for k in all.size():
			var a: Array = all[k]
			var at: Vector3 = a[2] + a[3] * pitch
			var best := -1
			var far := 0.9
			for i in range(-1, 2):
				for j in range(-1, 2):
					for o: int in cells.get(Vector2i(floori(at.x / 2.0) + i, floori(at.z / 2.0) + j), []):
						var d: float = at.distance_to(all[o][2])
						if o != k and d < far and a[3].dot(all[o][3]) > 0.7:
							far = d
							best = o
			if best >= 0 and not from.has(best):
				var b: Array = all[best]
				var mid: Vector3 = (a[2] + a[3] * pitch * 0.5 + b[2] - b[3] * pitch * 0.5) * 0.5
				to[k] = mid
				from[best] = mid
				next[k] = best
		# a step of the ground becomes a slope over some pieces
		for turn in 3:
			var high := {}
			for k: int in next:
				var p: Vector3 = from.get(k, to[k])
				var q: Vector3 = to.get(next[k], to[k])
				high[k] = (p.y + 2.0 * to[k].y + q.y) * 0.25
			for k: int in high:
				to[k].y = high[k]
				from[next[k]] = to[k]
		for k in all.size():
			if not from.has(k) and not to.has(k):
				continue
			var a: Array = all[k]
			var p: Vector3 = from.get(k, a[2] - a[3] * pitch * 0.5)
			var q: Vector3 = to.get(k, a[2] + a[3] * pitch * 0.5)
			var x := (q - p).normalized()
			var y: Vector3 = a[4].cross(x).normalized()
			var z := x.cross(y)
			var c: InstanceChunk = a[0]
			var o := (p + q) * 0.5 - c.position
			var s: float = a[5]
			var row := [x.x * s, y.x * s, z.x * s, o.x, x.y * s, y.y * s, z.y * s, o.y, x.z * s, y.z * s, z.z * s, o.z]
			for i in 12:
				c.xf[a[1] * 12 + i] = row[i]
