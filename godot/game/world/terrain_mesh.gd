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
			# clockwise from above; the diagonal is the one of Jolt's height field
			idx.append_array([a, a + n + 1, a + 1, a + 1, a + n + 1, a + n + 2])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_TEX_UV] = uv
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	_grids[step] = m
	return m


## A shape for the tile's body and its transform from the tile's corner. Holes are per square in the map and per
## vertex in a height field, so a tile with holes gets triangles.
static func collider(d: TerrainTileData) -> CollisionShape3D:
	var cs := CollisionShape3D.new()
	if d.has_holes:
		var lay := d.layers.get_data()
		var f := PackedVector3Array()
		for j in 256:
			for i in 256:
				if lay[(j + 1) * 258 + i + 1] == 255:
					continue
				var a := Vector3(i * 1.5, d.heights[j * 257 + i], -j * 1.5)
				var b := Vector3(i * 1.5 + 1.5, d.heights[j * 257 + i + 1], -j * 1.5)
				var c := Vector3(i * 1.5, d.heights[j * 257 + 257 + i], -j * 1.5 - 1.5)
				var e := Vector3(i * 1.5 + 1.5, d.heights[j * 257 + 258 + i], -j * 1.5 - 1.5)
				f.append_array([a, c, b, b, c, e])
		var s := ConcavePolygonShape3D.new()
		s.set_faces(f)
		cs.shape = s
		return cs
	# the height field's grid has a step of 1: scale everything by 1.5
	var h := PackedFloat32Array()
	for j in range(256, -1, -1):
		h.append_array(d.heights.slice(j * 257, j * 257 + 257))
	for i in h.size():
		h[i] /= 1.5
	var hs := HeightMapShape3D.new()
	hs.map_width = 257
	hs.map_depth = 257
	hs.map_data = h
	cs.shape = hs
	cs.scale = Vector3.ONE * 1.5
	cs.position = Vector3(192, 0, -192)
	return cs
