class_name MapGround
extends RefCounted
## What the minimap is painted with: ground, roads and houses, a tile of 384 m at a time, made on a worker thread and kept as one picture and two
## meshes, so that a frame only moves them (a thousand lines given to a CanvasItem are drawn anew in every frame).
##
##   ground   out of the terrain the game drives on: meadow and wood from its layers, shade from its normals, water where it lies under a lake
##   roads    MapRoads
##   roofs    ui/map/roofs.bin, every house's outline in the colour of its roof (godot/export/map/roofs.py)
## Under it, for what is not read yet and for the height a jet flies at, the whole map at 24 m a pixel, and only its larger roads
## (ui/map/ground.bin, godot/export/map/ground.py; the lakes are in there too).

const TILE := 384.0
const N := 129                           ## samples of a tile's side in its picture, 3 m apart, the last ones the neighbour's first
const FAR_PX := 256                      ## of a far tile, without its border
const MEADOWS := ["Grass", "GardenGrass", "GrassVerge", "GardenGrassVerge", "Moss", "Bank"]
const RELIEF := 1.25

var roads: MapRoads
var file_of := Callable()                ## tile -> [path of its terrain, its layers' kinds (kinds_of)], [] where there is none
var near := {}                           ## Vector2i -> [ground texture, roads, roofs], null where there is nothing
var far := {}                            ## Vector2i (column, row from the north) -> [texture, large roads]
var far_m := 24.0
var _far_from := Vector2.ZERO            # the north-west corner, map metres
var _far_at := {}
var _bytes := PackedByteArray()          # ground.bin
var _first := 0
var _lakes := PackedFloat32Array()
var _roofs := PackedByteArray()
var _roof_at := {}
var _ready := false
var _task := -1
var _job := []
var _made := []


## 1 meadow, 2 wood, 0 neither, for the number of each layer of a zone.
static func kinds_of(layers: Array) -> PackedByteArray:
	var out := PackedByteArray()
	for l: Dictionary in layers:
		var n: String = l.name
		out.append(2 if "Forest" in n or "Wood" in n else 1 if n in MEADOWS else 0)
	return out


func far_rect(t: Vector2i) -> Rect2:
	var s := FAR_PX * far_m
	return Rect2(_far_from.x + t.x * s, -_far_from.y + t.y * s, s, s)


## Takes what the worker has made and gives it the next tile round `mid` (map metres). True when there is something new to draw.
func run(mid: Vector2, reach: float, close: bool) -> bool:
	var new := false
	if _task >= 0:
		if not WorkerThreadPool.is_task_completed(_task):
			return false
		WorkerThreadPool.wait_for_task_completion(_task)
		_task = -1
		if _job:
			_take()
			new = true
	elif not _ready and _job.is_empty() and _bytes.is_empty():
		_task = WorkerThreadPool.add_task(_load, false, "minimap: files")
		return false
	_job = []
	if not _ready or not roads.ready():
		return new
	new = _forget(mid, reach, close) or new
	_job = _next(mid, reach, close)
	if _job:
		_task = WorkerThreadPool.add_task(_make.bind(_job), false, "minimap: a tile")
	return new


func busy() -> bool:
	return _task >= 0 or not _ready


func finish() -> void:
	if _task >= 0:
		WorkerThreadPool.wait_for_task_completion(_task)
		_task = -1


func _forget(mid: Vector2, reach: float, close: bool) -> bool:
	var gone := false
	for t: Vector2i in near.keys():
		if not close or _away(Rect2(Vector2(t) * TILE, Vector2.ONE * TILE), mid) > reach + TILE * 1.5:
			gone = near.erase(t) or gone
	for t: Vector2i in far.keys():
		if _away(far_rect(t), Vector2(mid.x, -mid.y)) > reach + FAR_PX * far_m:
			gone = far.erase(t) or gone
	return gone


static func _away(r: Rect2, p: Vector2) -> float:
	return p.distance_to(p.clamp(r.position, r.end))


## The nearest tile that is wanted and not there; the far ones first, there are few of them.
func _next(mid: Vector2, reach: float, close: bool) -> Array:
	var best := reach
	var out := []
	var q := Vector2(mid.x, -mid.y)
	for t: Vector2i in _far_at:
		var d := _away(far_rect(t), q)
		if d < best and not far.has(t):
			best = d
			out = [t, true]
	if out or not close:
		return out
	best = reach + 60.0
	for y in range(floori((mid.y - best) / TILE), floori((mid.y + best) / TILE) + 1):
		for x in range(floori((mid.x - best) / TILE), floori((mid.x + best) / TILE) + 1):
			var t := Vector2i(x, y)
			var d := _away(Rect2(Vector2(t) * TILE, Vector2.ONE * TILE), mid)
			if d < best and not near.has(t):
				best = d
				out = [t, false, file_of.call(t) if file_of.is_valid() else []]
	return out


## The main thread: what the worker has counted becomes a picture and meshes.
func _take() -> void:
	var got := []
	got.append(ImageTexture.create_from_image(_made[0]) if _made[0] else null)
	for i in range(1, _made.size()):
		var a: Array = _made[i]
		if a.is_empty():
			got.append(null)
			continue
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {},
				Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
		got.append(m)
	(far if _job[1] else near)[_job[0]] = got
	_made = []


# ---------------------------------------------------------------- the worker
func _load() -> void:
	var b := FileAccess.get_file_as_bytes("res://ui/map/ground.bin")
	if b.slice(0, 4).get_string_from_ascii() != "MGRD" or b.decode_s32(4) != 1:
		push_error("ground.bin is missing or of another version")
		_bytes = PackedByteArray([0])
		return
	var n := b.decode_s32(8)
	_lakes = b.slice(12, 12 + n * 20).to_float32_array()
	var at := 12 + n * 20
	_far_from = Vector2(b.decode_float(at), b.decode_float(at + 4))
	far_m = b.decode_float(at + 8)
	n = b.decode_s32(at + 12)
	at += 16
	for i in n:
		_far_at[Vector2i(b.decode_s16(at), b.decode_s16(at + 2))] = Vector2i(b.decode_s32(at + 4), b.decode_s32(at + 8))
		at += 12
	_first = at
	_bytes = b
	var f := FileAccess.open("res://ui/map/roofs.bin", FileAccess.READ)
	if f:
		var size := f.get_32()
		var r := f.get_buffer(f.get_length() - 4).decompress(size, FileAccess.COMPRESSION_GZIP)
		if r.size() == size and r.slice(0, 4).get_string_from_ascii() == "MROF" and r.decode_s32(4) == 1:
			n = r.decode_s32(8)
			for i in n:
				_roof_at[Vector2i(r.decode_s16(12 + i * 8), r.decode_s16(14 + i * 8))] = 12 + n * 8 + r.decode_s32(16 + i * 8)
			_roofs = r
	_ready = true


func _make(job: Array) -> void:
	var t: Vector2i = job[0]
	if job[1]:
		var w: Vector2i = _far_at[t]
		var im := Image.new()
		im.load_webp_from_buffer(_bytes.slice(_first + w.x, _first + w.x + w.y))
		im.convert(Image.FORMAT_L8)
		var r := far_rect(t)
		_made = [im, _road_mesh(Rect2(r.position.x, -r.end.y, r.size.x, r.size.y), 2)]
		return
	var ground: Image = null
	if job[2]:
		var d := ResourceLoader.load(job[2][0], "", ResourceLoader.CACHE_MODE_REUSE) as TerrainTileData
		if d:
			ground = _ground(d, job[2][1], Vector2(t) * TILE)
	_made = [ground, _road_mesh(Rect2(Vector2(t) * TILE, Vector2.ONE * TILE), 0), _roof_mesh(t)]


func _ground(d: TerrainTileData, kinds: PackedByteArray, corner: Vector2) -> Image:
	var out := PackedByteArray()
	out.resize(N * N * 4)
	var h := d.heights
	var l := d.layers.get_data()
	var green := PackedByteArray()                        # a layer's number -> what a quarter of a sample gets
	var wood := PackedByteArray()
	green.resize(256)
	wood.resize(256)
	for i in kinds.size():
		green[i] = 63 if kinds[i] == 1 else 0
		wood[i] = 63 if kinds[i] == 2 else 0
	var wet := []                                         # the lakes that reach in here
	for i in range(0, _lakes.size(), 5):
		if _lakes[i] <= corner.x + TILE and _lakes[i + 2] >= corner.x and _lakes[i + 1] <= corner.y + TILE and _lakes[i + 3] >= corner.y \
				and _lakes[i + 4] > d.low:
			wet.append([Rect2(_lakes[i], _lakes[i + 1], _lakes[i + 2] - _lakes[i], _lakes[i + 3] - _lakes[i + 1]).grow(0.01), _lakes[i + 4]])
	for j in N:
		var to := (N - 1 - j) * N                         # north up
		for i in N:
			var k := j * 2 * 257 + i * 2
			var q := j * 2 * 258 + i * 2
			var a := l[q]
			var b := l[q + 1]
			var c := l[q + 258]
			var e := l[q + 259]
			out[to + i] = green[a] + green[b] + green[c] + green[e]
			out[to + i + N * N] = wood[a] + wood[b] + wood[c] + wood[e]
			# 6 m to each side: the slope, not every furrow
			var i0 := maxi(i * 2 - 4, 0)
			var i1 := mini(i * 2 + 4, 256)
			var j0 := maxi(j * 2 - 4, 0)
			var j1 := mini(j * 2 + 4, 256)
			var dx := (h[j * 2 * 257 + i1] - h[j * 2 * 257 + i0]) / ((i1 - i0) * 1.5)
			var dy := (h[j1 * 257 + i * 2] - h[j0 * 257 + i * 2]) / ((j1 - j0) * 1.5)
			var light := (dx * 0.5 - dy * 0.5 + 0.7071) / sqrt(1.0 + dx * dx + dy * dy)
			out[to + i + N * N * 3] = int(clampf(0.5 + (light - 0.7071) * RELIEF, 0.0, 1.0) * 255.0)
			if wet:
				var deep := -1.0
				var p := corner + Vector2(i, j) * 3.0
				for w: Array in wet:
					if w[0].has_point(p):
						deep = maxf(deep, w[1] - h[k])
				out[to + i + N * N * 2] = int(clampf(127.5 + deep * 90.0, 0.0, 255.0))
	return Image.create_from_data(N, N * 4, false, Image.FORMAT_L8, out)


## The roads of class `least` and above as in shaders/mini_roads.gdshader; the small ones first, the large ones lie over them.
func _road_mesh(r: Rect2, least: int) -> Array:
	var v := PackedVector2Array()
	var uv := PackedVector2Array()
	var more := PackedFloat32Array()
	var index := PackedInt32Array()
	for p: Array in roads.pieces(r, least):
		var a := Vector2(p[0].x - r.position.x, r.position.y - p[0].y)
		var b := Vector2(p[1].x - r.position.x, r.position.y - p[1].y)
		var long := a.distance_to(b)
		if long < 0.05:
			continue
		var d := (b - a) / long
		var n := v.size()
		for s: float in [-1.0, 1.0]:
			v.append(a)
			uv.append(Vector2(0.0, long))
			more.append_array(PackedFloat32Array([d.x, d.y, s, p[2]]))
		for s: float in [-1.0, 1.0]:
			v.append(b)
			uv.append(Vector2(long, long))
			more.append_array(PackedFloat32Array([d.x, d.y, s, p[2]]))
		index.append_array(PackedInt32Array([n, n + 1, n + 2, n + 2, n + 1, n + 3]))
	if v.is_empty():
		return []
	var out := []
	out.resize(Mesh.ARRAY_MAX)
	out[Mesh.ARRAY_VERTEX] = v
	out[Mesh.ARRAY_TEX_UV] = uv
	out[Mesh.ARRAY_CUSTOM0] = more
	out[Mesh.ARRAY_INDEX] = index
	return out


func _roof_mesh(t: Vector2i) -> Array:
	var at: int = _roof_at.get(t, -1)
	if at < 0:
		return []
	var v := PackedVector2Array()
	var col := PackedColorArray()
	var more := PackedFloat32Array()
	var index := PackedInt32Array()
	var count := _roofs.decode_u16(at)
	at += 2
	for i in count:
		var c := Color8(_roofs[at], _roofs[at + 1], _roofs[at + 2])
		var p := PackedVector2Array()
		p.resize(_roofs[at + 3])
		at += 4
		for j in p.size():
			p[j] = Vector2(_roofs.decode_s16(at) * 0.25, -_roofs.decode_s16(at + 2) * 0.25)
			at += 4
		var tri := Geometry2D.triangulate_polygon(p)
		var n := p.size()
		var first := v.size()
		for j in tri:
			index.append(first + j)
		var area := 0.0
		for j in n:
			area += p[j - 1].cross(p[j])
		var side := 1.0 if area > 0.0 else -1.0
		var ins := PackedFloat32Array()
		var outs := PackedFloat32Array()
		for j in n:
			var a := (p[j] - p[j - 1]).normalized()
			var b := (p[(j + 1) % n] - p[j]).normalized()
			var way := Vector2(a.y + b.y, -a.x - b.x) * side
			way *= 0.5 / maxf(way.length_squared() * 0.5, 0.35)      # half a pixel from both walls, a sharp corner not for ever
			ins.append_array(PackedFloat32Array([-way.x, -way.y, 1.0, 0.0]))
			outs.append_array(PackedFloat32Array([way.x, way.y, 0.0, 0.0]))
			col.append(c)
			var k := (j + 1) % n
			index.append_array(PackedInt32Array([first + j, first + k, first + n + j, first + n + j, first + k, first + n + k]))
		for j in n:
			col.append(c)
		v.append_array(p)
		v.append_array(p)
		more.append_array(ins)
		more.append_array(outs)
	if index.is_empty():
		return []
	var out := []
	out.resize(Mesh.ARRAY_MAX)
	out[Mesh.ARRAY_VERTEX] = v
	out[Mesh.ARRAY_COLOR] = col
	out[Mesh.ARRAY_CUSTOM0] = more
	out[Mesh.ARRAY_INDEX] = index
	return out
