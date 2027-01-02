class_name Collapse
extends Node3D
## A part of a house comes down when too little still carries it: storeys and roof over the place fall, dust rises, a pile stays. Every
## hole in a wall on the ground floor takes some of what carries (weaken()); a car needs four near each other, a shell two, and a
## vehicle as heavy as a tank takes it all with one.
##
## The houses are hollow shells, so the cut gets inner walls with the edges of the floors (_fit).

const NEAR_M := 6.0                     ## holes so close together weaken the same part
const APART_M := 4.6                    ## between the middles of two parts that fall
const LOOKS_M := 260.0                  ## farther off nothing flies, the house is just shorter
const PIECES := 22
const TRIES := 25

var d: Destruction
var stats := {"fallen": 0, "worst_ms": 0.0}
var _weak: Array[Dictionary] = []       # {tile, at, load}
var _down: Array[Dictionary] = []       # {tile, at, r}: what has fallen
var _piles: Array[Dictionary] = []      # {tile, at, nodes}
var _falling: Array[Dictionary] = []    # {body, colour, side, n, roof, age, fast}


func _init(owner_: Destruction) -> void:
	d = owner_


func forget() -> void:
	_weak.clear()
	_down.clear()
	_piles.clear()
	_falling.clear()


## A hole at `c` (scene, on the floor) in a wall that looks along `n`. load 1: nothing else is needed.
func weaken(c: Vector3, n: Vector3, load: float, wait: float, colour: Color) -> void:
	if load <= 0.0 or _fallen_at(c - n * 2.9, APART_M):
		return
	var tile := WorldOrigin.tile_at(c)
	var at := c - WorldOrigin.to_scene(tile)
	var sum := load
	for w in _weak:
		if (w.at + WorldOrigin.to_scene(w.tile)).distance_to(c) < NEAR_M:
			sum += w.load
	_weak.append({"tile": tile, "at": at, "load": load})
	if _weak.size() > 60:
		_weak.pop_front()
	if sum < 1.0:
		return
	var p := c - n * 2.9
	_down.append({"tile": WorldOrigin.tile_at(p), "at": p - WorldOrigin.to_scene(WorldOrigin.tile_at(p)), "r": 0.0})
	d.rubble.dust(c + Vector3(0, 2.6, 0), Vector3(0, -1, 0), Vector3(1.6, 0.3, 1.6), Color(0.74, 0.70, 0.64, 0.4), 1.0)      # it trickles first
	d._soon.append([wait, _look.bind(tile, at, n, colour, 0)])


func _fallen_at(p: Vector3, m: float) -> bool:
	for q in _down:
		var a: Vector3 = q.at + WorldOrigin.to_scene(q.tile) - p
		if Vector2(a.x, a.z).length() < m and absf(a.y) < 6.0:
			return true
	return false


func _look(tile: Vector2i, at: Vector3, n: Vector3, colour: Color, tries: int) -> void:
	var zero := WorldOrigin.to_scene(tile)
	var c := at + zero
	var side := n.cross(Vector3.UP).normalized()
	var mid := c - n * 2.9
	var box := AABB(mid, Vector3.ZERO).grow(6.4)
	box.position.y = c.y - 1.0
	box.size.y = 40.0
	for h in d._near(box):
		if not h.solid and not h.coarse and not h.ready and not h.away() and h.node.is_in_group("g_buildings"):
			d._urgent[h] = true
			if tries < TRIES:
				d._soon.append([0.12, _look.bind(tile, at, n, colour, tries + 1)])
			return
	var houses := d._houses(box)
	var found := {}
	var dice := randi()
	var task := WorkerThreadPool.add_task(func() -> void: _fit(Destruction._faces_of(houses, box), mid, zero, side, n, dice, found))
	d._fits.append([task, func() -> void:
		if found:
			d._later.append(_fall.bind(tile, mid - zero, side, n, colour, found))])


## Worker. What falls, seen from above, as a convex outline that ends at the walls of this house; inner walls where the cut runs through it.
static func _fit(faces: PackedVector3Array, mid: Vector3, zero: Vector3, side: Vector3, n: Vector3, dice: int, found: Dictionary) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = dice
	var low := mid + Vector3(0, 1.2, 0)
	var over := Destruction._roof_over(faces, low)
	if over == INF:
		return                               # the yard, a shed's open side
	var m := Vector3(mid.x, mid.y + clampf((over + 1.2) * 0.6, 1.2, 4.0), mid.z)
	var flat := PackedVector2Array()
	const ROUND := 14
	for i in ROUND:
		var a := TAU * (i + rng.randf_range(-0.25, 0.25)) / ROUND
		var r := Vector2(cos(a), sin(a))
		r = r / pow(pow(absf(r.x), 3.0) + pow(absf(r.y), 3.0), 1.0 / 3.0) * rng.randf_range(0.92, 1.06) * Vector2(3.5, 3.6)
		var way := side * r.x + n * r.y
		var far := way.length()
		way /= far
		var t := Destruction._to_house(faces, m, m + way * (far + 0.8))
		if t < INF:
			# the outer wall goes with its eaves and balconies; a neighbour's house stays
			far = t + 1.5 if Destruction._roof_over(faces, m + way * (t + 0.7)) == INF else maxf(t - 0.1, 0.3)
		flat.append(Vector2(way.dot(side), way.dot(n)) * far)
	flat = Geometry2D.convex_hull(flat)          # closed: the last is the first
	if flat.size() < 5:
		return
	# the heights of the roof along the outline, every half metre
	var spots := PackedVector3Array()
	var tops := PackedFloat32Array()
	var tall := over + 1.2
	for i in flat.size() - 1:
		var steps := maxi(ceili(flat[i].distance_to(flat[i + 1]) / 0.6), 1)
		for k in steps:
			var f := flat[i].lerp(flat[i + 1], float(k) / steps)
			var q := low + side * f.x + n * f.y
			var t := Destruction._roof_over(faces, q)
			if t < INF and Destruction._to_house(faces, m, Vector3(q.x, m.y, q.z)) < m.distance_to(Vector3(q.x, m.y, q.z)) - 0.15:
				t = INF                          # under a roof, but of another house
			spots.append(Vector3(q.x, mid.y, q.z))
			tops.append(t + 1.2)
			if t < INF:
				tall = maxf(tall, t + 1.2)
	for i in faces.size():                       # the ridge and a chimney over the middle
		var f := faces[i] - mid
		if f.y > tall and f.y < tall + 4.0 and Geometry2D.is_point_in_polygon(Vector2(f.dot(side), f.dot(n)), flat):
			tall = f.y
	tall += 0.5
	var planes: Array = [Plane(Vector3.UP, (mid.y + tall) - zero.y), Plane(Vector3.DOWN, -(mid.y - zero.y + 0.12))]
	var box := AABB(mid - zero, Vector3.ZERO)
	var outline := PackedVector2Array()
	for i in flat.size() - 1:
		var a := mid - zero + side * flat[i].x + n * flat[i].y
		var b := mid - zero + side * flat[i + 1].x + n * flat[i + 1].y
		var out := (b - a).cross(Vector3.UP).normalized()
		if out.dot(a - (mid - zero)) < 0.0:
			out = -out
		planes.append(Plane(out, out.dot(a)))
		box = box.expand(a).expand(a + Vector3(0, tall, 0))
		outline.append(Vector2(a.x, a.z))
	# inner walls and the edges of the floors
	var walls: Array[SurfaceTool] = [Rubble._tool(), Rubble._tool(), Rubble._tool()]
	var broken := Rubble._tool()
	var solid := PackedVector3Array()
	var some := false
	var juts := PackedFloat32Array()
	for i in spots.size():
		juts.append(rng.randf_range(0.15, 0.75))
	for i in spots.size():
		var j := (i + 1) % spots.size()
		if tops[i] == INF or tops[j] == INF:
			continue
		some = true
		var a := spots[i] - zero
		var b := spots[j] - zero
		var ua := Vector3(0, tops[i] - 0.05, 0)
		var ub := Vector3(0, tops[j] - 0.05, 0)
		var eye := mid - zero
		eye.y = a.y + 1.0
		var foot := 0.0
		for k in 12:
			var head := foot + Destruction.STOREY
			if minf(ua.y, ub.y) - head < 0.6:
				Destruction._facing(walls[k % 3], a + Vector3(0, foot, 0), b + Vector3(0, foot, 0), b + ub, a + ua, eye, 1.6)
				break
			Destruction._facing(walls[k % 3], a + Vector3(0, foot, 0), b + Vector3(0, foot, 0), b + Vector3(0, head, 0), a + Vector3(0, head, 0), eye, 1.6)
			foot = head
		solid.append_array([a, b, b + ub, a, b + ub, a + ua])
		var ia := (mid - zero - a).slide(Vector3.UP).normalized() * juts[i]
		var ib := (mid - zero - b).slide(Vector3.UP).normalized() * juts[j]
		var y := Destruction.STOREY
		while y < minf(tops[i], tops[j]) - 0.6:
			var u := Vector3(0, y, 0)
			var thick := Vector3(0, -0.24, 0)
			Destruction._facing(broken, a + u, b + u, b + ib + u, a + ia + u, eye + Vector3(0, 90, 0), 1.6)
			Destruction._facing(broken, a + u + thick, b + u + thick, b + ib + u + thick, a + ia + u + thick, eye - Vector3(0, 90, 0), 1.6)
			Destruction._facing(broken, a + ia + u, b + ib + u, b + ib + u + thick, a + ia + u + thick, eye, 1.6)
			y += Destruction.STOREY
	found.planes = planes
	found.box = box
	found.outline = outline
	found.tall = tall
	found.floor_y = mid.y - zero.y
	if some:
		found.walls = []
		for w in walls:
			var q := w.commit_to_arrays()
			if q[Mesh.ARRAY_VERTEX] != null and not q[Mesh.ARRAY_VERTEX].is_empty():
				w.generate_tangents()
				found.walls.append(w.commit_to_arrays())
		found.solid = solid
		var e := broken.commit_to_arrays()
		if e[Mesh.ARRAY_VERTEX] != null and not e[Mesh.ARRAY_VERTEX].is_empty():
			broken.generate_tangents()
			found.broken = broken.commit_to_arrays()


func _fall(tile: Vector2i, mid: Vector3, side: Vector3, n: Vector3, colour: Color, f: Dictionary) -> void:
	var t0 := Time.get_ticks_usec()
	var zero := WorldOrigin.to_scene(tile)
	var at := mid + zero
	var hole := MeshCut.Hole.new()
	hole.tile = tile
	hole.prisms.append(f.planes)
	hole.boxes.append(f.box)
	hole.box = f.box
	hole.way = f.planes
	hole.floor_y = f.floor_y + 0.1
	_clear(tile, f)
	var cam := get_viewport().get_camera_3d()
	var seen := cam != null and cam.global_position.distance_to(at) < LOOKS_M
	var out := d._bare(Vector3(0, -1, 0), Vector3.INF)
	out.fall = {"n": n, "side": side, "ground": f.floor_y, "colour": colour, "left": PIECES if seen else 0}
	d.cut(hole, out, true)
	d._later.append(_line.bind(tile, mid, side, n, colour, f))
	stats.fallen += 1
	d.broke.emit("wall", at, 0.0)
	d.sound_at("stone", at + Vector3(0, 2, 0), 4.0)
	var tall: float = f.tall
	d.rubble.dust(at + Vector3(0, tall * 0.7, 0), Vector3(0, -3, 0), Vector3(3, tall * 0.25, 3), Color(0.74, 0.70, 0.64, 0.5), 2.6)
	var s := sqrt(tall / 4.9)
	d._soon.append([s * 0.55, func() -> void:
		var p := mid + WorldOrigin.to_scene(tile)
		d.sound_at("stone", p, 5.0)
		if d.billows:
			d.billows.cloud(p + Vector3(0, 0.8, 0), clampf(tall * 0.75, 4.0, 9.0), Color(0.66, 0.61, 0.54, 0.75), 5.5, 0.05, 1.0)
		d.rubble.dust(p + Vector3(0, 0.8, 0), n * 4.0, Vector3(3, 0.6, 3), Color(0.72, 0.68, 0.62, 0.5), 3.0)])
	d._soon.append([s * 0.8, _pile.bind(tile, mid, side, n, f)])
	SlowFrames.note("collapse, begins", t0)
	stats.worst_ms = maxf(stats.worst_ms, (Time.get_ticks_usec() - t0) / 1000.0)


## Attics and floors of upper storeys that were made there go with it.
func _clear(tile: Vector2i, f: Dictionary) -> void:
	var zero := WorldOrigin.to_scene(tile)
	var inside := func(p: Vector3) -> bool: return Geometry2D.is_point_in_polygon(Vector2(p.x - zero.x, p.z - zero.z), f.outline)
	for i in range(d._attics.size() - 1, -1, -1):
		var a: Dictionary = d._attics[i]
		if not is_instance_valid(a.node):
			d._attics.remove_at(i)
		elif inside.call(a.at + WorldOrigin.to_scene(a.tile)):
			a.node.queue_free()
			d._attics.remove_at(i)
	# a pile on a floor that now falls does not stay in the air. Parts overlap, so its edge counts too
	var mid: Vector3 = f.box.get_center() + zero
	for i in range(_piles.size() - 1, -1, -1):
		var q := _piles[i]
		var p: Vector3 = q.at + WorldOrigin.to_scene(q.tile)
		if p.y > zero.y + f.floor_y + 1.2 and (inside.call(p) or Vector2(p.x - mid.x, p.z - mid.z).length() < 5.5):
			for n: Node in q.nodes:
				if is_instance_valid(n):
					n.queue_free()
			q.nodes.clear()                  # its body may still be to come (_carries)
			q.gone = true
			_piles.remove_at(i)
			d.rubble.dust(p, Vector3(0, -3, 0), Vector3(2.5, 0.5, 2.5), Color(0.74, 0.70, 0.64, 0.5), 2.2)
	for r in d._rooms:
		var p: Vector3 = r.at + WorldOrigin.to_scene(r.tile) if r.has("fb") else Vector3.INF
		if p != Vector3.INF and p.y - r.half.y > zero.y + f.floor_y + 1.0 and inside.call(p) and is_instance_valid(r.fb):
			r.fb.collision_layer = Destruction.ONLY_SIGHT


## The cut walls of the house, seen from the gap.
func _line(tile: Vector2i, mid: Vector3, side: Vector3, n: Vector3, colour: Color, f: Dictionary) -> void:
	if not f.has("walls"):
		return
	var t0 := Time.get_ticks_usec()
	var m := ArrayMesh.new()
	for a: Array in f.walls:
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
		var k := m.get_surface_count() - 1
		m.surface_set_material(k, d.rubble.tinted([Color(0.93, 0.91, 0.87), Color(0.86, 0.90, 0.91), Color(0.94, 0.87, 0.76)][k], 1.3))
	if f.has("broken"):
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, f.broken)
		m.surface_set_material(m.get_surface_count() - 1, d.rubble.brick)
	var mi := MeshInstance3D.new()
	mi.mesh = m
	mi.visibility_range_end = 900.0
	var b := StaticBody3D.new()
	b.set_meta("stuff", "stone")
	b.set_meta("room", true)
	var cs := CollisionShape3D.new()
	var shape := ConcavePolygonShape3D.new()
	shape.backface_collision = true
	shape.set_faces(f.solid)
	cs.shape = shape
	b.add_child(cs)
	var pad := d.rubble.pad(tile)
	pad.add_child(mi)
	pad.add_child(b)
	# a later hole goes through these walls too. No place counts as inside this "room"
	var room := {"tile": tile, "at": mid, "side": side, "n": n, "half": Vector3.ZERO, "holders": []}
	for node: Node3D in [mi, cs]:
		var h := MeshCut.Holder.new()
		h.node = node
		h.solid = node == cs
		node.set_meta("tile", tile)
		h.read()
		if not h.solid:
			var arrays: Array[Array] = []
			arrays.assign(f.walls)
			if f.has("broken"):
				arrays.append(f.broken)
			h.surfaces = arrays
		h.index()
		room.holders.append(h)
	d._rooms.append(room)
	SlowFrames.note("collapse, inner walls", t0)
	stats.worst_ms = maxf(stats.worst_ms, (Time.get_ticks_usec() - t0) / 1000.0)


## What was cut out of a mesh, in pieces of a storey's size that fall. Called by Destruction._cut_some.
func pieces(h: MeshCut.Holder, bits: Array[Dictionary], to: Vector3, fall: Dictionary) -> void:
	if fall.left <= 0 or h.node.has_meta("tile"):
		return
	var by := {}
	for b in bits:
		var m: Vector3 = b.poly[0]
		for p: Vector3 in b.poly:
			m = m.max(p)
		by.get_or_add(Vector3i((m / Vector3(2.6, 2.9, 2.6)).floor()), []).append(b)
	var groups := by.values()
	groups.sort_custom(func(a: Array, b: Array) -> bool: return a.size() > b.size())
	for g: Array in groups:
		if fall.left <= 0:
			return
		fall.left -= 1
		d._later.append(_piece.bind(h, g, to, fall))


func _piece(h: MeshCut.Holder, bits: Array, to: Vector3, fall: Dictionary) -> void:
	if not is_instance_valid(h.node):
		return
	var box := AABB(bits[0].poly[0], Vector3.ZERO)
	var size := 0.0
	for b: Dictionary in bits:
		size += Destruction._area(b.poly)
		for p: Vector3 in b.poly:
			box = box.expand(p)
	if size < 0.3:
		return
	var mid := box.get_center()
	var mesh := h.made(bits, mid)
	if mesh.get_surface_count() == 0:
		return
	var shape := BoxShape3D.new()
	shape.size = (box.size * 0.6).max(Vector3.ONE * 0.15)
	# the higher, the later: the lower storey gives way first
	var high: float = mid.y - to.y - fall.ground
	var rb := d.rubble.body(mesh, shape, clampf(size * 12.0, 10.0, 90.0), Transform3D(Basis.IDENTITY, mid + h.node.global_position),
			Vector3(0, -2.5 / maxf(high * 0.4, 1.0), 0) + fall.n * randf_range(-0.5, 0.9))
	rb.angular_velocity = Vector3(randf_range(-0.9, 0.9), randf_range(-0.3, 0.3), randf_range(-0.9, 0.9))
	rb.set_meta("stuff", "stone")
	rb.set_meta("size", 0.3)
	d.rubble.add(rb, true)
	_falling.append({"body": rb, "colour": fall.colour, "side": fall.side, "n": fall.n,
			"roof": Destruction.stuff_of(bits[0].kind) != "wall", "age": 0.0, "fast": 0.0})


## A piece that lands breaks up: a slab of wall has no thickness, lumps and bricks have.
func _physics_process(dt: float) -> void:
	for i in range(_falling.size() - 1, -1, -1):
		var f := _falling[i]
		if not is_instance_valid(f.body) or f.body.is_queued_for_deletion() or f.body.get_parent() == null:
			_falling.remove_at(i)
			continue
		f.age += dt
		var v: float = -f.body.linear_velocity.y
		f.fast = maxf(f.fast, v)
		if f.age < 0.25 or v > f.fast * 0.6 and f.age < 4.0:
			continue
		_falling.remove_at(i)
		if f.roof and randf() < 0.45:
			continue                             # tiles and sheets lie as they fell
		var at: Vector3 = f.body.global_position
		d.rubble.drop(f.body)
		d._later.append(d.rubble.wall.bind(at, f.side, f.n, Vector2(1.0, 0.6), Vector3(0, -1, 0), f.colour, 2, 2))
		if i % 4 == 0:
			d.rubble.dust(at, Vector3.ZERO, Vector3(1.2, 0.5, 1.2), Color(0.74, 0.70, 0.64, 0.45), 1.8)


## The pile over the whole place, higher in the middle and with a foot before the house. Wheels and tracks climb it.
func _pile(tile: Vector2i, mid: Vector3, side: Vector3, n: Vector3, f: Dictionary) -> void:
	var t0 := Time.get_ticks_usec()
	const RINGS := 7
	const ROUND := 24
	var zero := WorldOrigin.to_scene(tile)
	var high := clampf(0.16 * float(f.tall), 0.7, 1.7)
	var reach := PackedFloat32Array()
	for i in ROUND:
		var a := TAU * i / ROUND
		var way := side * cos(a) + n * sin(a)
		var far := 5.2
		for k: int in range(2, f.planes.size()):
			var q: Plane = f.planes[k]
			var along := q.normal.dot(way)
			if along > 0.05:
				far = minf(far, (q.d - q.normal.dot(mid)) / along)
		reach.append(far * randf_range(0.88, 1.0))
	var mean := 0.0
	for far in reach:
		mean += far / ROUND
	high = minf(high, 0.3 * mean)            # what slides lies flatter than it is wide
	var rough := PackedFloat32Array()
	for i in ROUND:
		rough.append(randf_range(0.82, 1.12))
	var top := PackedVector3Array()
	for r in RINGS + 1:
		for i in ROUND:
			var a := TAU * i / ROUND
			var k := float(r) / RINGS
			var p := mid + (side * cos(a) + n * sin(a)) * reach[i] * k
			var g := d._ground(p + zero, 1.0)
			p.y = (g - zero.y if g != -INF and absf(g - zero.y - mid.y) < 1.2 else mid.y)
			p.y += -0.08 if r == RINGS else high * pow(1.0 - k * k, 1.3) * lerpf(1.0, (rough[i] + rough[(i + 1) % ROUND]) / 2.0 * randf_range(0.9, 1.08), minf(k * 2.0, 1.0)) + 0.04
			top.append(p)
	var st := Rubble._tool()
	var solid := PackedVector3Array()
	for r in RINGS:
		for i in ROUND:
			var j := (i + 1) % ROUND
			var q := [top[0], top[ROUND + j], top[ROUND + i]] if r == 0 else [top[r * ROUND + i], top[r * ROUND + j], top[(r + 1) * ROUND + j], top[(r + 1) * ROUND + i]]
			if (q[2] - q[0]).cross(q[1] - q[0]).y < 0.0:
				q.reverse()
			if r == 0:
				Rubble._tri(st, q[0], q[1], q[2], 1.6)
				solid.append_array(q)
			else:
				Rubble.quad(st, q[0], q[1], q[2], q[3], 1.6)
				solid.append_array([q[0], q[1], q[2], q[0], q[2], q[3]])
	var mi := MeshInstance3D.new()
	mi.mesh = Rubble._commit(st, null)
	mi.material_override = d.rubble.heap
	mi.visibility_range_end = 500.0
	d.rubble.pad(tile).add_child(mi)
	mi.position.y = -high
	mi.create_tween().tween_property(mi, "position:y", 0.0, 0.5).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	var pile := {"tile": tile, "at": mid, "nodes": [mi], "gone": false}
	_piles.append(pile)
	_carries(tile, mid, solid, pile, 0)
	SlowFrames.note("collapse, pile", t0)
	stats.worst_ms = maxf(stats.worst_ms, (Time.get_ticks_usec() - t0) / 1000.0)


## The pile becomes solid when the car is off it: it would be thrown into the air.
func _carries(tile: Vector2i, mid: Vector3, solid: PackedVector3Array, pile: Dictionary, tries: int) -> void:
	if pile.gone:
		return
	var off := d.car.global_position - mid - WorldOrigin.to_scene(tile)
	if Vector2(off.x, off.z).length() < 6.0 + d.car.half.z and absf(off.y) < 20.0:
		if tries < 600:
			d._soon.append([0.5, _carries.bind(tile, mid, solid, pile, tries + 1)])
		return
	var b := StaticBody3D.new()
	b.set_meta("stuff", "stone")
	var cs := CollisionShape3D.new()
	var shape := ConcavePolygonShape3D.new()
	shape.backface_collision = true
	shape.set_faces(solid)
	cs.shape = shape
	b.add_child(cs)
	d.rubble.pad(tile).add_child(b)
	pile.nodes.append(b)
