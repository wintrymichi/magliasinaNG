extends SceneTree
## The land beyond the map's edge (world/far_border.res): the far view's ground ends at the national and the sheets' borders, and where the map has a
## bay a mountain cut off there stood in the air. This goes on from the heights and colours of its edge and sinks into the plain. Seen only from 10 km on.
##   godot --headless --path godot/game -s tools/build_far_border.gd -- <folder>/far.pck
## Again only when the far package has other tiles.

const TILE := 384.0
const STEP := 48.0                       # of the far ground's cells of level 2
const FINE := 4                          # squares a side of a tile at the edge; the others have one
const REACH := 16                        # tiles
const PLAIN := 140.0

var _h := {}                             # point (48 m) -> height
var _c := {}                             # -> colour
var _has := {}                           # tiles with ground
var _edge: Array[Vector3] = []           # x and z in tiles, y the height
var _edge_c: Array[Color] = []
var _near := {}                          # square of 8 tiles -> [edge points]
var _noise := FastNoiseLite.new()


func _init() -> void:
	ProjectSettings.load_resource_pack(OS.get_cmdline_user_args()[0], false)
	var m: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://zones/far/manifest.json"))
	for s: String in m.far.ground["2"]:
		var cell := Vector2i(int(s.get_slice("_", 0)), int(s.get_slice("_", 1)))
		var a := (load("res://zones/far/mesh/far.ground.2.%s_0.res" % s) as Mesh).surface_get_arrays(0)
		var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		var col: PackedColorArray = a[Mesh.ARRAY_COLOR]
		var count := {}
		for i in v.size():
			var q := Vector2i(roundi(v[i].x / STEP), roundi(-v[i].z / STEP))
			var p := cell * 32 + q
			if v[i].y > _h.get(p, -INF):              # its skirts lie lower
				_h[p] = v[i].y
				_c[p] = col[i]
			if q.x % 8 != 0 and q.y % 8 != 0:         # inside a tile
				count[Vector2i(p.x >> 3, p.y >> 3)] = true
		_has.merge(count)
	_noise.seed = 7
	_noise.frequency = 1.0 / 9.0
	_noise.fractal_type = FastNoiseLite.FRACTAL_RIDGED
	_noise.fractal_octaves = 4
	# the edge: corners of tiles that have ground beside ones that have none
	var todo := {}
	for t: Vector2i in _has:
		for d: Vector2i in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
			if _has.has(t + d):
				continue
			var p := (t + Vector2i(maxi(d.x, 0), maxi(d.y, 0))) * 8 + Vector2i(4 * absi(d.y), 4 * absi(d.x))
			if _h.has(p):
				_edge.append(Vector3(p.x / 8.0, _h[p], p.y / 8.0))
				_edge_c.append(_c[p])
		if not (_has.has(t + Vector2i.LEFT) and _has.has(t + Vector2i.RIGHT) and _has.has(t + Vector2i.UP) and _has.has(t + Vector2i.DOWN)):
			for y in range(-REACH, REACH + 1):
				for x in range(-REACH, REACH + 1):
					if x * x + y * y <= REACH * REACH and not _has.has(t + Vector2i(x, y)):
						todo[t + Vector2i(x, y)] = true
	for i in _edge.size():
		_near.get_or_add(Vector2i((Vector2(_edge[i].x, _edge[i].z) / 8.0).floor()), []).append(i)
	print("%d tiles with ground, %d points of the edge, %d tiles more" % [_has.size(), _edge.size(), todo.size()])
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var made := {}
	for t: Vector2i in todo:
		var fine := false
		for y in range(-1, 2):
			for x in range(-1, 2):
				fine = fine or _has.has(t + Vector2i(x, y))
		var n := FINE if fine else 1
		for j in n:
			for i in n:
				var k: Array[Vector2i] = []
				for c: Vector2i in [Vector2i(0, 0), Vector2i(0, 1), Vector2i(1, 1), Vector2i(1, 0)]:
					k.append(t * 8 + (Vector2i(i, j) + c) * (8 / n))
				for c: int in [0, 1, 2, 0, 2, 3]:
					if not made.has(k[c]):
						made[k[c]] = _point(k[c])
					st.set_smooth_group(0)
					st.set_color(made[k[c]][1])
					st.add_vertex(Vector3(k[c].x * STEP, made[k[c]][0], -k[c].y * STEP))
	st.index()
	st.generate_normals()
	var out := st.commit(null, Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES * 0)
	print("%d triangles, %s" % [out.surface_get_array_index_len(0) / 3, out.get_aabb()])
	print(ResourceSaver.save(out, "res://world/far_border.res", ResourceSaver.FLAG_COMPRESS))
	quit()


## [height, colour] of a point of the 48 m grid
func _point(p: Vector2i) -> Array:
	if _h.has(p):
		return [_h[p], _c[p]]
	var at := Vector2(p) / 8.0
	var least := INF
	var sum := 0.0
	var h := 0.0
	var c := Color(0, 0, 0)
	var q := Vector2i((at / 8.0).floor())
	for y in range(-3, 4):
		for x in range(-3, 4):
			for i: int in _near.get(q + Vector2i(x, y), []):
				var d := at.distance_to(Vector2(_edge[i].x, _edge[i].z))
				least = minf(least, d)
				var w := 1.0 / pow(maxf(d, 0.05), 3.0)
				sum += w
				h += _edge[i].y * w
				c += _edge_c[i] * w
	if sum == 0.0:
		return [PLAIN, Color(0.37, 0.45, 0.30)]
	h /= sum
	var out := clampf(least / REACH, 0.0, 1.0)
	var high := maxf(h - PLAIN, 0.0)
	var down := 1.0 - smoothstep(0.05, 1.0, out)
	h = PLAIN + high * down * (1.0 + _noise.get_noise_2dv(at) * 0.45 * smoothstep(0.0, 0.2, out))
	c = Color(c.r / sum, c.g / sum, c.b / sum)
	# no lake goes on (far.gdshader knows water by its green), and lower down there are woods
	return [h, c.lerp(Color(0.29, 0.37, 0.24), 0.25 + 0.6 * smoothstep(0.0, 0.3, out) * (1.0 - smoothstep(1300.0, 1900.0, h)))]
