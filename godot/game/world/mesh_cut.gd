class_name MeshCut
## Cuts holes into triangle meshes that are already drawn or driven on: the houses of a tile are one baked mesh, and so are
## the collision cells. A Holder keeps the arrays of one mesh with a grid over it, made once on a worker, so a cut
## touches only a few dozen triangles.

const CELL := 4.0


## A hole: the union of convex prisms, in the axes of the tile `tile` (planes point out of the hole).
class Hole:
	var tile := Vector2i.ZERO
	var prisms: Array[Array] = []        # of Array[Plane]
	var boxes: Array[AABB] = []          # of each prism
	var box := AABB()                    # of all of them
	var way := []                        # planes of the box round the first prism: what the car needs, with few planes
	var floor_y := 0.0                   # flat ground below this stays
	var spares := false                  # the house behind stays: a railing was hit, and the hole reaches through the wall beside it

	func moved(by: Vector3) -> Hole:
		var h := Hole.new()
		h.tile = tile
		h.box = AABB(box.position + by, box.size)
		h.floor_y = floor_y + by.y
		h.spares = spares
		for b in boxes:
			h.boxes.append(AABB(b.position + by, b.size))
		h.way = way.map(func(q: Plane) -> Plane: return Plane(q.normal, q.d + q.normal.dot(by)))
		for p in prisms:
			h.prisms.append(p.map(func(q: Plane) -> Plane: return Plane(q.normal, q.d + q.normal.dot(by))))
		return h

	func has(p: Vector3, skin := 0.0) -> bool:
		return prisms.any(func(planes: Array) -> bool: return planes.all(func(q: Plane) -> bool: return q.distance_to(p) < skin))


## The arrays of one mesh, or the faces of one collision body.
class Holder:
	const GROUND := ["mp_island", "mp_island_top", "mp_island_kerb"]
	const PART_M := 16.0
	const PIECE_M := 16.0
	const NO_AREA := 2e-12               # Jolt's own limit is 1e-12
	var node: Node3D                     # MeshInstance3D, or the CollisionShape3D of a body
	var surfaces: Array[Array] = []      # Mesh arrays; for a body only vertices and indices
	var mats: Array[Material] = []
	var kinds := PackedStringArray()     # name of each material
	var rows := PackedInt32Array()       # its row in the zone's table of materials, -1: a material by itself
	var many: Array = []                 # the surfaces of many materials of the mesh as it came (build_pack.gd, "parts")
	var grid := {}                       # Vector2i -> Array of surface << 24 | triangle
	var ready := false
	var box := AABB()                    # of a body, in its own axes
	var boxed := false
	var path := ""                       # of the mesh as it came
	var solid := false                   # collision
	var parts: Array[Dictionary] = []    # with `split`: the things in a mesh of many small ones
	var squares := {}                    # with `split`: square of PART_M -> its parts; one that flew off has "gone"
	var split := false
	var pieces: Array[Holder] = []       # of a body: itself in small parts, made by the worker (Destruction._apart)
	var gone := false                    # a body that its parts have taken the place of
	var drawn := false                   # the node has our mesh, with the holes
	var small := {}                      # with `split`: triangles of the things that fly off as a whole; holes leave them alone
	var coarse := false                  # a level for afar: only explosions cut it
	var shown := 0                       # ms, when it last got a new mesh

	## Levels has taken its mesh off the graphics card. It comes back when the car is near, see Destruction._came.
	func away() -> bool:
		return not solid and node.mesh == null

	## Main thread; quick. The arrays of a packaged mesh are read from its file by index().
	func read() -> void:
		if solid:
			var f: PackedVector3Array = (node.shape as ConcavePolygonShape3D).get_faces()
			var a := []
			a.resize(Mesh.ARRAY_MAX)
			a[Mesh.ARRAY_VERTEX] = f
			surfaces = [a]
			kinds = ["col"]
			return
		var m: ArrayMesh = node.mesh
		path = m.resource_path
		many = m.get_meta("parts", [])
		for s in m.get_surface_count():
			var real := m.surface_get_material(s)
			var over: Material = node.get_surface_override_material(s) if node is MeshInstance3D else null
			var parts_of: PackedInt32Array = many[s] if s < many.size() else PackedInt32Array()
			if parts_of.is_empty():
				mats.append(over if over else real)
				kinds.append(real.resource_path.get_file().get_basename() if real else "")
				rows.append(-1)
				continue
			var names: PackedStringArray = (real as ShaderMaterial).get_shader_parameter("table").get_meta("names")
			for i in range(0, parts_of.size(), 3):
				mats.append(over if over else real)
				kinds.append(names[parts_of[i]])
				rows.append(parts_of[i])

	## Any thread.
	func index() -> void:
		if surfaces.is_empty():
			var came := MeshFile.read(path)
			for s in came.size():
				if s < many.size() and not many[s].is_empty():
					surfaces.append_array(MeshFile.by_material(came[s], many[s]))
				else:
					surfaces.append(came[s])
		for a in surfaces:
			if a[Mesh.ARRAY_INDEX] == null:
				a[Mesh.ARRAY_INDEX] = PackedInt32Array(range(a[Mesh.ARRAY_VERTEX].size()))
		for s in surfaces.size():
			var v: PackedVector3Array = surfaces[s][Mesh.ARRAY_VERTEX]
			var ix: PackedInt32Array = surfaces[s][Mesh.ARRAY_INDEX]
			for t in ix.size() / 3:
				_put(s, t, v[ix[t * 3]], v[ix[t * 3 + 1]], v[ix[t * 3 + 2]])
		if split:
			_find_parts()
		ready = true

	## Any thread, after read(). A body of a cell has a thousand triangles, and Jolt makes the whole shape anew after every cut. In
	## parts of PIECE_M only those are made anew that the hole meets. What lies flat stays one part: wheels and floors would
	## feel a joint.
	func index_apart() -> void:
		index()
		var v: PackedVector3Array = surfaces[0][Mesh.ARRAY_VERTEX]
		if v.size() < 3 * 150:
			return
		var by := {}
		for i in range(0, v.size(), 3):
			var n := (v[i + 2] - v[i]).cross(v[i + 1] - v[i])
			if n.length_squared() < NO_AREA:
				continue                     # Jolt throws them out, and refuses a shape that has no others
			var m := (v[i] + v[i + 1] + v[i + 2]) / 3.0
			var k := Vector2i(floori(m.x / PIECE_M), floori(m.z / PIECE_M)) if absf(n.y) < 0.6 * n.length() else Vector2i(1 << 20, 0)
			if not by.has(k):
				by[k] = PackedVector3Array()
			by[k].append_array(PackedVector3Array([v[i], v[i + 1], v[i + 2]]))
		for f: PackedVector3Array in by.values():
			var h := Holder.new()
			h.solid = true
			h.kinds = kinds
			var a := []
			a.resize(Mesh.ARRAY_MAX)
			a[Mesh.ARRAY_VERTEX] = f
			h.surfaces = [a]
			h.box = Destruction.box_of(f)
			h.boxed = true
			h.index()
			pieces.append(h)

	func _put(s: int, t: int, a: Vector3, b: Vector3, c: Vector3) -> void:
		var x0 := floori(minf(a.x, minf(b.x, c.x)) / CELL)
		var x1 := floori(maxf(a.x, maxf(b.x, c.x)) / CELL)
		var z0 := floori(minf(a.z, minf(b.z, c.z)) / CELL)
		var z1 := floori(maxf(a.z, maxf(b.z, c.z)) / CELL)
		for x in range(x0, x1 + 1):
			for z in range(z0, z1 + 1):
				var k := Vector2i(x, z)
				if not grid.has(k):
					grid[k] = []
				grid[k].append(s << 24 | t)

	## The triangles whose box meets `box`: {surface << 24 | triangle: true}.
	func near(box: AABB) -> Dictionary:
		var out := {}
		var e := box.end
		for x in range(floori(box.position.x / CELL), floori(e.x / CELL) + 1):
			for z in range(floori(box.position.z / CELL), floori(e.z / CELL) + 1):
				for k: int in grid.get(Vector2i(x, z), []):
					if out.has(k) or small.has(k):
						continue
					var p := corners(k)
					if p[0] == p[1] or minf(p[0].x, minf(p[1].x, p[2].x)) > e.x or maxf(p[0].x, maxf(p[1].x, p[2].x)) < box.position.x \
							or minf(p[0].z, minf(p[1].z, p[2].z)) > e.z or maxf(p[0].z, maxf(p[1].z, p[2].z)) < box.position.z \
							or minf(p[0].y, minf(p[1].y, p[2].y)) > e.y or maxf(p[0].y, maxf(p[1].y, p[2].y)) < box.position.y:
						continue
					out[k] = true
		return out

	func corners(k: int) -> PackedVector3Array:
		var a: Array = surfaces[k >> 24]
		var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		var t := (k & 0xffffff) * 3
		return PackedVector3Array([v[ix[t]], v[ix[t + 1]], v[ix[t + 2]]])

	## A thing is what touches or nearly touches: triangles joined by boxes that overlap when grown by 12 cm.
	func _find_parts() -> void:
		var boxes: Array[AABB] = []
		var tris: Array[Array] = []
		for s in surfaces.size():
			if kinds[s] in GROUND:                # the island itself: it joined its posts to one thing, and it stays
				for t in surfaces[s][Mesh.ARRAY_INDEX].size() / 3:
					small[s << 24 | t] = true
				continue
			for t in surfaces[s][Mesh.ARRAY_INDEX].size() / 3:
				var c := corners(s << 24 | t)
				var b := AABB(c[0], Vector3.ZERO).expand(c[1]).expand(c[2]).grow(0.06)
				var mine: Array = [s << 24 | t]
				var i := 0
				while i < boxes.size():
					if boxes[i].intersects(b):
						b = b.merge(boxes[i])
						mine.append_array(tris[i])
						boxes[i] = boxes[-1]
						boxes.pop_back()
						tris[i] = tris[-1]
						tris.pop_back()
						i = 0                    # it has grown: look at all of them again
					else:
						i += 1
				boxes.append(b)
				tris.append(mine)
		for i in boxes.size():
			var part := {"box": boxes[i].grow(-0.06), "tris": tris[i]}
			if not MeshCut.flies(part.box.size):
				continue                         # a shop, a shelter, a long railing: holes are cut into it as into a house
			parts.append(part)
			for k: int in tris[i]:
				small[k] = true
			for k in _squares(part.box):
				squares.get_or_add(k, []).append(part)

	static func _squares(b: AABB) -> Array[Vector2i]:
		var out: Array[Vector2i] = []
		for x in range(floori(b.position.x / PART_M), floori(b.end.x / PART_M) + 1):
			for z in range(floori(b.position.z / PART_M), floori(b.end.z / PART_M) + 1):
				out.append(Vector2i(x, z))
		return out

	## The things that may touch the box (in the mesh's own axes).
	func parts_near(b: AABB) -> Array[Dictionary]:
		var out: Array[Dictionary] = []
		for k in _squares(b):
			for part: Dictionary in squares.get(k, []):
				if not part.has("gone") and b.intersects(part.box) and not out.any(func(q: Dictionary) -> bool: return is_same(q, part)):
					out.append(part)
		return out

	## Cuts the hole (in the mesh's own axes). Returns what came out: [{kind, poly, normal, colour, edges}], edges being
	## the sides that lie on the border of the hole.
	func cut(h: Hole) -> Array[Dictionary]:
		var out: Array[Dictionary] = []
		for k: int in near(h.box):
			cut_triangle(k, h, out)
		return out

	## One triangle that near() gave. After each the arrays are whole, so a cut may go on in the next frame.
	func cut_triangle(k: int, h: Hole, out: Array[Dictionary]) -> void:
		var s := k >> 24
		var a: Array = surfaces[s]
		var c := corners(k)
		if c[0] == c[1]:
			return
		if h.spares:
			if solid and MeshCut.area([[c[0]], [c[1]], [c[2]]]) > 2.5 or not solid and (Destruction._is_wall(kinds[s]) or "roof" in kinds[s] or "openings" in kinds[s]):
				return
		var n := (c[2] - c[0]).cross(c[1] - c[0]).normalized()      # clockwise seen from outside
		var high := maxf(c[0].y, maxf(c[1].y, c[2].y))
		if absf(n.y) > 0.6 and high < h.floor_y + 0.4:
			# ground or a floor; but the top of a low wall is narrow, and alone in the air it would stop the car
			var long := maxf(c[0].distance_to(c[1]), maxf(c[1].distance_to(c[2]), c[2].distance_to(c[0])))
			if high < h.floor_y + 0.1 or (c[2] - c[0]).cross(c[1] - c[0]).length() / long > 0.5:
				return
		var box := AABB(c[0], Vector3.ZERO).expand(c[1]).expand(c[2]).grow(0.001)
		var t := (k & 0xffffff) * 3
		var keep: Array[Array] = []
		var hit := false
		# the car's way through is enough for the collision; the ragged border is only seen
		for i in 1 if solid else h.prisms.size():
			if not h.boxes[i].intersects(box):
				continue
			var planes: Array = h.way if solid and h.way else h.prisms[i]
			if keep.is_empty() and not hit:
				if MeshCut.misses(c, planes):
					continue
				var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
				keep = [[_vertex(a, ix[t]), _vertex(a, ix[t + 1]), _vertex(a, ix[t + 2])]]
			var next: Array[Array] = []
			for poly in keep:
				var parts_of := MeshCut.split_poly(poly, planes)
				if parts_of.is_empty():
					next.append(poly)
					continue
				hit = true
				next.append_array(parts_of[1])
				out.append({} if solid else _piece(parts_of[0], planes, h, n, s))      # of a body it only counts that something went
			keep = next
		if not hit:
			return
		_drop(a, t)
		for poly in keep:
			_add(s, poly)

	## Takes the triangle that begins at index `t` out: its corners become one. The array is taken out of `a` before the
	## writing: while two hold it, every write copies all of it (a mesh has 100,000 numbers).
	func _drop(a: Array, t: int) -> void:
		if solid:                              # the corners themselves: then the body takes the list as it is
			var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
			a[Mesh.ARRAY_VERTEX] = null
			v[t + 1] = v[t]
			v[t + 2] = v[t]
			a[Mesh.ARRAY_VERTEX] = v
			return
		var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		a[Mesh.ARRAY_INDEX] = null
		ix[t + 1] = ix[t]
		ix[t + 2] = ix[t]
		a[Mesh.ARRAY_INDEX] = ix

	func _piece(poly: Array, planes: Array, h: Hole, n: Vector3, s: int) -> Dictionary:
		var p := PackedVector3Array(poly.map(func(v: Array) -> Vector3: return v[0]))
		var edges: Array[Array] = []
		for i in p.size():
			var u := p[i]
			var w := p[(i + 1) % p.size()]
			if u.distance_squared_to(w) < 1e-5:
				continue
			for q: Plane in planes:
				if absf(q.distance_to(u)) < 2e-3 and absf(q.distance_to(w)) < 2e-3:
					if not h.has((u + w) / 2.0, -4e-3):
						edges.append([u, w, q.normal])
					break
		return {"kind": kinds[s], "poly": p, "normal": n, "colour": poly[0][3] if poly[0][3] != null else Color.WHITE, "edges": edges, "verts": poly, "s": s}

	## What came out of a hole as a mesh of its own with its zero at `zero`: [{verts, s}] of cut().
	func made(bits: Array, zero: Vector3) -> ArrayMesh:
		var by := {}
		for b: Dictionary in bits:
			by.get_or_add(b.s, []).append(b.verts)
		var m := ArrayMesh.new()
		for s: int in by:
			var part := Holder.new()
			var b := []
			b.resize(Mesh.ARRAY_MAX)
			for j in Mesh.ARRAY_MAX:
				if surfaces[s][j] != null:
					b[j] = surfaces[s][j].slice(0, 0)
			part.surfaces = [b]
			for poly: Array in by[s]:
				part._add(0, poly.map(func(v: Array) -> Array:
					var w := v.duplicate()
					w[0] -= zero
					return w))
			if not b[Mesh.ARRAY_INDEX].is_empty():
				_draw(m, b, s)
		return m

	func _vertex(a: Array, i: int) -> Array:
		var tg: Variant = null
		if a[Mesh.ARRAY_TANGENT] != null:
			var f: PackedFloat32Array = a[Mesh.ARRAY_TANGENT]
			tg = Vector4(f[i * 4], f[i * 4 + 1], f[i * 4 + 2], f[i * 4 + 3])
		return [a[Mesh.ARRAY_VERTEX][i], a[Mesh.ARRAY_NORMAL][i] if a[Mesh.ARRAY_NORMAL] != null else null,
				a[Mesh.ARRAY_TEX_UV][i] if a[Mesh.ARRAY_TEX_UV] != null else null,
				a[Mesh.ARRAY_COLOR][i] if a[Mesh.ARRAY_COLOR] != null else null, tg,
				a[Mesh.ARRAY_TEX_UV2][i] if a[Mesh.ARRAY_TEX_UV2] != null else null]

	func _add(s: int, poly: Array) -> void:
		var a: Array = surfaces[s]
		if solid:                              # three corners for every triangle, in order
			var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
			var ids: PackedInt32Array = a[Mesh.ARRAY_INDEX]
			a[Mesh.ARRAY_VERTEX] = null
			a[Mesh.ARRAY_INDEX] = null
			for i in range(1, poly.size() - 1):
				for p: Vector3 in [poly[0][0], poly[i][0], poly[i + 1][0]]:
					ids.append(v.size())
					v.append(p)
				_put(s, v.size() / 3 - 1, poly[0][0], poly[i][0], poly[i + 1][0])
			a[Mesh.ARRAY_VERTEX] = v
			a[Mesh.ARRAY_INDEX] = ids
			return
		var first: int = a[Mesh.ARRAY_VERTEX].size()
		const AT := [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_TEX_UV, Mesh.ARRAY_COLOR, Mesh.ARRAY_TANGENT, Mesh.ARRAY_TEX_UV2]
		for j in AT.size():
			if a[AT[j]] == null:
				continue
			var arr: Variant = a[AT[j]]
			a[AT[j]] = null                     # as in cut()
			for p: Array in poly:
				if j == 4:
					arr.append_array(PackedFloat32Array([p[4].x, p[4].y, p[4].z, p[4].w]))
				else:
					arr.append(p[j])
			a[AT[j]] = arr
		var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		a[Mesh.ARRAY_INDEX] = null
		for i in range(1, poly.size() - 1):
			ix.append_array(PackedInt32Array([first, first + i, first + i + 1]))
			_put(s, ix.size() / 3 - 1, poly[0][0], poly[i][0], poly[i + 1][0])
		a[Mesh.ARRAY_INDEX] = ix

	## Takes triangles out and gives them back as a mesh of their own with its zero at `zero`.
	func take(tris: Array, zero: Vector3) -> ArrayMesh:
		var by := {}
		for k: int in tris:
			by.get_or_add(k >> 24, []).append((k & 0xffffff) * 3)
		var m := ArrayMesh.new()
		for s: int in by:
			var a: Array = surfaces[s]
			var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
			var part := Holder.new()
			var b := []
			b.resize(Mesh.ARRAY_MAX)
			for j in Mesh.ARRAY_MAX:
				if a[j] != null:
					b[j] = a[j].slice(0, 0)
			part.surfaces = [b]
			for t: int in by[s]:
				if ix[t] == ix[t + 1]:
					continue
				var tri := [_vertex(a, ix[t]), _vertex(a, ix[t + 1]), _vertex(a, ix[t + 2])]
				for p: Array in tri:
					p[0] -= zero
				part._add(0, tri)
				ix[t + 1] = ix[t]              # one copy for all of them: `a` still has the old one
				ix[t + 2] = ix[t]
			a[Mesh.ARRAY_INDEX] = ix
			if part.surfaces[0][Mesh.ARRAY_INDEX].is_empty():
				continue
			_draw(m, part.surfaces[0], s)
		return m

	## Shows what is left. Main thread.
	func show() -> void:
		if not is_instance_valid(node):
			return
		if solid:
			var f: PackedVector3Array = surfaces[0][Mesh.ARRAY_VERTEX]
			var some := false
			for t in range(0, f.size(), 3):
				if (f[t + 1] - f[t]).cross(f[t + 2] - f[t]).length_squared() > NO_AREA:
					some = true
					break
			if not some:
				node.disabled = true
				return
			var shape := ConcavePolygonShape3D.new()       # the old one may be shared
			shape.backface_collision = (node.shape as ConcavePolygonShape3D).backface_collision
			shape.set_faces(f)
			node.shape = shape
			return
		var m := ArrayMesh.new()
		if node is MeshInstance3D:
			for s in node.get_surface_override_material_count():
				node.set_surface_override_material(s, null)       # they are in the new mesh, whose surfaces may be fewer
		for s in surfaces.size():
			if surfaces[s][Mesh.ARRAY_INDEX].is_empty():
				continue
			_draw(m, surfaces[s], s)
		node.mesh = m
		drawn = true

	func _draw(m: ArrayMesh, a: Array, s: int) -> void:
		if s < rows.size() and rows[s] >= 0:
			a = a.duplicate()
			var row := PackedInt32Array()
			row.resize(a[Mesh.ARRAY_VERTEX].size())
			row.fill(rows[s])
			a[Mesh.ARRAY_CUSTOM0] = row.to_byte_array()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, MeshFile.flags(a))
		m.surface_set_material(m.get_surface_count() - 1, mats[s])

	## The colour that surface `s` gives its picture.
	func tint(s: int) -> Color:
		var m := mats[s] as ShaderMaterial
		if m and rows[s] >= 0:
			var n: PackedFloat32Array = m.get_shader_parameter("table").get_meta("numbers")
			return Color(n[rows[s] * 20], n[rows[s] * 20 + 1], n[rows[s] * 20 + 2]).linear_to_srgb()
		var t: Variant = m.get_shader_parameter("tint") if m else null
		return t if t is Color else Color.WHITE


## Is a thing of this size torn off as a whole: a sign, a pole, a bin; not a kiosk or ten metres of fence.
static func flies(size: Vector3) -> bool:
	if size.x < 0.0 or size.y < 0.0 or size.z < 0.0 or size.x > 9.0 or size.z > 9.0:
		return false
	return minf(size.x, size.z) < 1.2 and maxf(size.x, size.z) < 4.5 or size.x < 2.5 and size.z < 2.5


## All of these points lie outside one of the planes.
static func misses(points: PackedVector3Array, planes: Array) -> bool:
	for q: Plane in planes:
		var out := true
		for p in points:
			if q.distance_to(p) <= 0.0:
				out = false
				break
		if out:
			return true
	return false


## [the part inside all planes, [the parts outside]], or [] when nothing is inside. A corner is an array of values.
static func split_poly(poly: Array, planes: Array) -> Array:
	var out: Array[Array] = []
	for q: Plane in planes:
		var ins := []
		var outs := []
		for i in poly.size():
			var a: Array = poly[i]
			var b: Array = poly[(i + 1) % poly.size()]
			var da := q.distance_to(a[0])
			var db := q.distance_to(b[0])
			(outs if da > 0.0 else ins).append(a)
			if (da > 0.0) != (db > 0.0):
				var m := _between(a, b, da / (da - db))
				ins.append(m)
				outs.append(m)
		if ins.size() < 3:
			return []
		if outs.size() >= 3:
			out.append(outs)
		poly = ins
	return [poly, out] if area(poly) > 1e-5 else []


static func _between(a: Array, b: Array, t: float) -> Array:
	var out := []
	for i in a.size():
		out.append(null if a[i] == null else a[i] + (b[i] - a[i]) * t)
	return out


static func area(poly: Array) -> float:
	var s := Vector3.ZERO
	for i in range(1, poly.size() - 1):
		s += (poly[i][0] - poly[0][0]).cross(poly[i + 1][0] - poly[0][0])
	return s.length() / 2.0
