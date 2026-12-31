class_name TerrainMesh
## The flat grids all terrain tiles share, one per detail level, and the collision of a tile.

const STEPS: Array[int] = [1, 2, 4, 8, 16, 32]

static var _grids := {}


static func grid(step: int) -> ArrayMesh:
	if _grids.has(step):
		return _grids[step]
	var n := 256 / step
	var v := PackedVector3Array()
	var uv := PackedVector2Array()
	for j in n + 1:
		for i in n + 1:
			v.append(Vector3(i * step * 1.5, 0, -j * step * 1.5))
			uv.append(Vector2(float(i) / n, float(j) / n))
	var idx := PackedInt32Array()
	for j in n:
		for i in n:
			var a := j * (n + 1) + i
			# clockwise from above; the diagonal goes to the north-east, as in Jolt's height field
			idx.append_array([a, a + n + 1, a + n + 2, a, a + n + 2, a + 1])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	_grids[step] = m
	return m


## Adds bodies with the ground's shapes to the tile's node: 4 x 4 height fields, as one of the whole tile takes 10 ms to
## add. In a height field a hole is a vertex
## without a height, which opens the four squares round it; on the map it is one square. The squares opened too much are
## closed with triangles. (All in triangles, 131,000 of them, a tile stopped the game for 0.14 s.)
static func add_colliders(node: Node3D, d: TerrainTileData) -> void:
	# the height field's grid has a step of 1: scale everything by 1.5
	var h := PackedFloat32Array()
	for j in range(256, -1, -1):
		h.append_array(d.heights.slice(j * 257, j * 257 + 257))
	for i in h.size():
		h[i] /= 1.5
	if d.has_holes:
		var lay := d.layers.get_data()
		var holes := {}
		var near := {}
		for j in 256:
			var row := lay.slice((j + 1) * 258 + 1, (j + 1) * 258 + 257)
			var i := row.find(255)
			while i >= 0:
				holes[Vector2i(i, j)] = true
				i = row.find(255, i + 1)
		for c: Vector2i in holes:
			for y in 2:
				for x in 2:
					h[(256 - c.y - y) * 257 + c.x + x] = NAN
			for y in range(-1, 2):
				for x in range(-1, 2):
					var q := c + Vector2i(x, y)
					if q.x >= 0 and q.y >= 0 and q.x < 256 and q.y < 256 and not holes.has(q):
						near[q] = true
		var f := PackedVector3Array()
		for q: Vector2i in near:
			var k := q.y * 257 + q.x
			var a := Vector3(q.x * 1.5, d.heights[k], -q.y * 1.5)
			var b := Vector3(q.x * 1.5 + 1.5, d.heights[k + 1], -q.y * 1.5)
			var c := Vector3(q.x * 1.5, d.heights[k + 257], -q.y * 1.5 - 1.5)
			var e := Vector3(q.x * 1.5 + 1.5, d.heights[k + 258], -q.y * 1.5 - 1.5)
			f.append_array([a, c, e, a, e, b])
		if not f.is_empty():
			var s := ConcavePolygonShape3D.new()
			s.set_faces(f)
			_body(node, d, s)
	for y in 4:
		for x in 4:
			var part := PackedFloat32Array()
			for j in 65:
				var from := (y * 64 + j) * 257 + x * 64
				part.append_array(h.slice(from, from + 65))
			var hs := HeightMapShape3D.new()
			hs.map_width = 65
			hs.map_depth = 65
			hs.map_data = part
			_body(node, d, hs, 1.5, Vector3(48 + 96 * x, 0, -384 + 48 + 96 * y))


static func _body(node: Node3D, d: TerrainTileData, shape: Shape3D, scale := 1.0, at := Vector3.ZERO) -> void:
	var cs := CollisionShape3D.new()
	cs.shape = shape
	cs.scale = Vector3.ONE * scale
	cs.position = at
	var b := StaticBody3D.new()
	b.set_meta("terrain", d)
	b.add_child(cs)
	node.add_child(b)
