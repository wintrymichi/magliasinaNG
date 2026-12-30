@tool
class_name MngGround
extends MeshInstance3D
## The ground of an opened tile: the game's own shader, with heights that can be changed.

const N := 257
const STEP := 1.5

@export_storage var now: PackedFloat32Array        ## metres, rows from the south
@export_storage var was: PackedFloat32Array
@export_storage var zone_dir := ""
@export_storage var key := ""
@export_storage var layer_list: Array = []

var _tex: ImageTexture
var _nor: ImageTexture
var _roads := PackedByteArray()          ## 1: a sample that carries a road or a pavement


func setup(dir: String, tile: String, layers: Array) -> void:
	zone_dir = dir
	key = tile
	layer_list = layers
	now = load("%s/terrain/%s.res" % [dir, tile]).get("heights")
	was = now.duplicate()


func _enter_tree() -> void:
	if material_override == null and now.size() == N * N:
		_look()


func _look() -> void:
	mesh = _grid()
	# the picture of the ground is not kept in the scene file: it is made from the package
	var d: Resource = load("%s/terrain/%s.res" % [zone_dir, key])
	var m := ShaderMaterial.new()
	m.resource_local_to_scene = true
	m.shader = load("res://shaders/terrain.gdshader")
	var tint := PackedColorArray()
	var rep := PackedFloat32Array()
	var rough := PackedFloat32Array()
	tint.resize(32)
	rep.resize(32)
	rough.resize(32)
	for i in mini(layer_list.size(), 32):
		var mat: ShaderMaterial = load("%s/materials/%s.res" % [zone_dir, str(layer_list[i].material).validate_filename()])
		tint[i] = mat.get_shader_parameter("tint")
		rough[i] = mat.get_shader_parameter("roughness_k")
		rep[i] = roundf(384.0 / float(layer_list[i].get("world_m", 6.0)))
	var arr := Texture2DArray.new()
	var imgs: Array[Image] = []
	imgs.assign(load(zone_dir + "/terrain/layers.res").get("images"))
	arr.create_from_images(imgs)
	_tex = ImageTexture.create_from_image(_image())
	_nor = ImageTexture.create_from_image(_normals())
	var par := {"albedo": arr, "layer_tint": tint, "layer_repeat": rep, "layer_rough": rough, "heights": _tex, "normals": _nor,
			"layers": ImageTexture.create_from_image(d.get("layers"))}
	for k: String in par:
		m.set_shader_parameter(k, par[k])
	material_override = m
	_box()


func _image() -> Image:
	return Image.create_from_data(N, N, false, Image.FORMAT_RF, now.to_byte_array())


func _normals() -> Image:
	var b := PackedFloat32Array()
	b.resize(N * N * 2)
	for j in N:
		for i in N:
			var k := j * N + i
			var a := now[k - 1 if i > 0 else k]
			var c := now[k + 1 if i < N - 1 else k]
			var s := now[k - N if j > 0 else k]
			var n := now[k + N if j < N - 1 else k]
			var v := Vector3((a - c) / (2 * STEP), 1.0, (n - s) / (2 * STEP)).normalized()
			b[k * 2] = v.x
			b[k * 2 + 1] = v.z
	return Image.create_from_data(N, N, false, Image.FORMAT_RGF, b.to_byte_array())


func _box() -> void:
	var lo := INF
	var hi := -INF
	for h in now:
		lo = minf(lo, h)
		hi = maxf(hi, h)
	custom_aabb = AABB(Vector3(0, lo - 1, -384), Vector3(384, hi - lo + 2, 384))


static func _grid() -> ArrayMesh:
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	var idx := PackedInt32Array()
	for j in N:
		for i in N:
			v.append(Vector3(i * STEP, 0, -j * STEP))
			uv.append(Vector2(i / 256.0, j / 256.0))
			if i < N - 1 and j < N - 1:
				var a := j * N + i
				idx.append_array([a, a + N, a + 1, a + 1, a + N, a + N + 1])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return m


func set_heights(h: PackedFloat32Array) -> void:
	now = h
	if _tex != null:
		_tex.update(_image())
		_nor.update(_normals())
		_box()


## The altitude at x metres east and n metres north of the corner; NAN outside the tile.
func height_at(x: float, n: float) -> float:
	if x < 0 or n < 0 or x > 384 or n > 384:
		return NAN
	var fx := minf(x / STEP, 255.9999)
	var fy := minf(n / STEP, 255.9999)
	var k := int(fy) * N + int(fx)
	fx = fposmod(fx, 1.0)
	fy = fposmod(fy, 1.0)
	return lerpf(lerpf(now[k], now[k + 1], fx), lerpf(now[k + N], now[k + N + 1], fx), fy)


## Where a ray (in the tile's own axes) meets the ground, or null.
func hit(from: Vector3, dir: Vector3) -> Variant:
	var last := 0.0
	var t := 0.0
	while t < 6000.0:
		var p := from + dir * t
		var h := height_at(p.x, -p.z)
		if not is_nan(h):
			if p.y <= h:
				for i in 12:
					var mid := (last + t) / 2
					var q := from + dir * mid
					var g := height_at(q.x, -q.z)
					if not is_nan(g) and q.y <= g:
						t = mid
					else:
						last = mid
				return from + dir * t
			last = t
			t += clampf((p.y - h) * 0.4, 0.4, 20.0)
		else:
			last = t
			t += 4.0
	return null


## The samples a road stands on. A road is a surface of its own a little over the ground: ground raised there comes through
## the asphalt (seen in BeamNG on 2026-12-30: grass on half of a road beside a raised meadow), so the brush leaves them alone.
func roads() -> PackedByteArray:
	if _roads.size() == N * N:
		return _roads
	_roads.resize(N * N)
	var fixed := get_parent().get_node_or_null("Fissi_della_pipeline") if get_parent() else null
	for n: Node in (fixed.get_children() if fixed else []):
		var id := str(n.get_meta("mng_id", ""))
		if n is MeshInstance3D and n.mesh and ("/roads/road_m" in id or "/roads/sidewalks" in id):
			var f: PackedVector3Array = n.mesh.get_faces()
			for k in range(0, f.size(), 3):
				_road(n.transform * f[k], n.transform * f[k + 1], n.transform * f[k + 2])
	return _roads


## Every cell a triangle passes over, looked at every half cell, with its four corners.
func _road(a: Vector3, b: Vector3, c: Vector3) -> void:
	if maxf(a.x, maxf(b.x, c.x)) < 0 or minf(a.x, minf(b.x, c.x)) > 384 or minf(a.z, minf(b.z, c.z)) > 0 or maxf(a.z, maxf(b.z, c.z)) < -384:
		return
	var n := ceili(maxf(a.distance_to(b), maxf(b.distance_to(c), c.distance_to(a))) / (STEP / 2)) + 1
	for u in n + 1:
		for v in n + 1 - u:
			var p := a + (b - a) * (float(u) / n) + (c - a) * (float(v) / n)
			var i := floori(p.x / STEP)
			var j := floori(-p.z / STEP)
			if i >= 0 and j >= 0 and i < N - 1 and j < N - 1:
				var k := j * N + i
				_roads[k] = 1
				_roads[k + 1] = 1
				_roads[k + N] = 1
				_roads[k + N + 1] = 1


## How far the lowest ground under a box lies below its foot (positive: it hangs), and the highest above it.
func under(box: AABB) -> Vector2:
	var lo := INF
	var hi := -INF
	for v in 9:
		for u in 9:
			var h := height_at(box.position.x + box.size.x * u / 8.0, -(box.position.z + box.size.z * v / 8.0))
			if not is_nan(h):
				lo = minf(lo, h)
				hi = maxf(hi, h)
	return Vector2.ZERO if lo == INF else Vector2(box.position.y - lo, hi - box.position.y)


enum Mode { RAISE, LOWER, FLATTEN, SMOOTH }


## One touch of the brush at a place of the tile: full strength to 60 % of the radius, then fading. from: the heights the
## stroke began with, done: {sample: strength it had already}. Returns the new heights.
func brush(at: Vector3, radius: float, metres: float, mode: Mode, from: PackedFloat32Array, done: Dictionary) -> PackedFloat32Array:
	var out := now.duplicate()
	var level := height_at(clampf(at.x, 0, 384), clampf(-at.z, 0, 384)) if not done.has("level") else float(done.level)
	done.level = level
	var road := roads()
	for j in range(maxi(0, ceili((-at.z - radius) / STEP)), mini(N - 1, floori((-at.z + radius) / STEP)) + 1):
		for i in range(maxi(0, ceili((at.x - radius) / STEP)), mini(N - 1, floori((at.x + radius) / STEP)) + 1):
			var d := Vector2(i * STEP - at.x, j * STEP + at.z).length()
			if d > radius:
				continue
			var k := j * N + i
			if road[k]:
				done.road = true
				continue
			var w := 1.0 - smoothstep(radius * 0.6, radius, d)
			if w <= done.get(k, 0.0):
				continue
			done[k] = w
			match mode:
				Mode.RAISE:
					out[k] = from[k] + metres * w
				Mode.LOWER:
					out[k] = from[k] - metres * w
				Mode.FLATTEN:
					out[k] = lerpf(from[k], level, w)
				Mode.SMOOTH:
					var s := 0.0
					var n := 0
					for b in [-1, 0, 1]:
						for a in [-1, 0, 1]:
							if i + a >= 0 and i + a < N and j + b >= 0 and j + b < N:
								s += from[(j + b) * N + i + a]
								n += 1
					out[k] = lerpf(from[k], s / n, w)
	return out


## What changed, for the draft: samples east (i) and north (j) of the corner and their metres.
func changes() -> Dictionary:
	var out := {"i": [], "j": [], "was": [], "now": []}
	for k in now.size():
		if absf(now[k] - was[k]) > 0.02:
			out.i.append(k % N)
			out.j.append(k / N)
			out.was.append(was[k])
			out.now.append(now[k])
	return out
