class_name NearSolids
extends Node3D
## Collision of what stands in the instances of the tiles (trees, lamps, guard rails, rocks, street furniture), only
## round the car. BeamNG gives them collision by itself, so they are not in the collision cells.
##
## Light things (bins, chairs, pallets...) become rigid bodies that the car can throw about; far from the car they are
## back in their place. Their collision layers are in car.gd: the wheels do not see them.

const RADIUS := 34.0
const MORE := 14.0             ## a body is taken away only this much farther out
const LOOSE_KG := {"chair": 4.0, "umbrella": 9.0, "table": 14.0, "trashbag": 8.0, "metal_bin": 12.0, "dustbin": 16.0,
		"sorting_bin": 25.0, "pallet": 20.0, "drum": 22.0, "bench": 38.0, "planter": 70.0, "tree_pot": 110.0, "dumpster": 190.0}

var world: TicinoWorld
var car: Car
var bodies := {}               # chunk -> {number of the instance: body}
var _tiles := {}               # tile node -> its things: [{chunk, lods, rule}]
var _rules := {}               # mesh -> {kind, ...}, {} when it has no collision
var _shapes := {}
var broken := {}               # key of an entry -> {instance: "gone" or "bent"}, kept when the tile goes
var _thinner := {}             # tile node -> squares whose flat trees are to be made anew
var _dark: Array[Array] = []    # lamps that are out: [tile, place in it]
var _changed := {}             # chunks to draw anew
var aim := Vector3.INF          ## a second place where things have bodies: what the jet aims at (Destruction.watch)
var _at := Vector3.INF
var _wait := 0.0


func _init(w: TicinoWorld, c: Car) -> void:
	world = w
	car = c
	WorldOrigin.shifted.connect(_on_shifted)


func _on_shifted(delta: Vector3) -> void:
	_at += delta
	if aim != Vector3.INF:
		aim += delta
	for chunk: Variant in bodies:
		for b: PhysicsBody3D in bodies[chunk].values():
			var t := b.global_transform
			t.origin += delta
			b.global_transform = t
			PhysicsServer3D.body_set_state(b.get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM, t)


func _physics_process(dt: float) -> void:
	_wait -= dt
	var p := car.global_position
	if _wait > 0.0 and p.distance_squared_to(_at) < 36.0:
		return
	_wait = 0.4                 # tiles come and go also while the car stands
	_at = p
	_scan(p, p + car.linear_velocity * 0.6)


func _scan(a: Vector3, b: Vector3) -> void:
	for t: Variant in _tiles.keys():
		if not is_instance_valid(t) or t.is_queued_for_deletion():
			for e: Dictionary in _tiles[t]:
				_drop(e.chunk)
			_tiles.erase(t)
	if _dark:
		_lamps_out()
	for k: String in world.loaded:
		if not k.begins_with("objects"):
			continue
		var n: Node3D = world.loaded[k]
		var d := n.position + Vector3(192, 0, -192) - a
		var q := n.position + Vector3(192, 0, -192) - aim
		if maxf(absf(d.x), absf(d.z)) > 192.0 + 90.0 and (aim == Vector3.INF or maxf(absf(q.x), absf(q.z)) > 192.0 + 40.0):
			if _tiles.has(n):
				for e: Dictionary in _tiles[n]:
					if bodies.has(e.chunk):
						_near(e, n.position + e.chunk.position, a, b)      # takes away what stood where the jet aimed before
			continue
		if not _tiles.has(n):
			_tiles[n] = _things(n)
		for e: Dictionary in _tiles[n]:
			_near(e, n.position + e.chunk.position, a, b)


## What stands within `m` of a place, wherever the car is: [[entry, number of the instance, its place]].
func around(at: Vector3, m: float) -> Array:
	var out := []
	for k: String in world.loaded:
		if not k.begins_with("objects"):
			continue
		var n: Node3D = world.loaded[k]
		var d := n.position + Vector3(192, 0, -192) - at
		if maxf(absf(d.x), absf(d.z)) > 192.0 + 40.0 + m:
			continue
		if not _tiles.has(n):
			_tiles[n] = _things(n)
		for e: Dictionary in _tiles[n]:
			var l: Vector3 = at - n.position - e.chunk.position
			if Vector2(l.x, l.z).length() > e.chunk.half + m + 2.0:
				continue
			var xf: PackedFloat32Array = e.chunk.xf
			var gone: Dictionary = broken.get(e.key, {})
			for i in xf.size() / 12:
				var x := xf[i * 12 + 3] - l.x
				var z := xf[i * 12 + 11] - l.z
				if x * x + z * z < m * m and gone.get(i) != "gone" and not nothing(xf, i):
					out.append([e, i, n.position + e.chunk.position + _xf(e.chunk, i).origin])
	return out


## The body of an instance, made if the car is too far away for it to have one.
func body_of(e: Dictionary, i: int) -> PhysicsBody3D:
	if bodies.has(e.chunk) and bodies[e.chunk].has(i):
		return bodies[e.chunk][i]
	if e.rule.kind == "hull" and not e.rule.has("points"):
		return null
	var b := _make(e, i, (e.tile as Node3D).position + e.chunk.position)
	bodies.get_or_add(e.chunk, {})[i] = b
	return b


## The things with collision of one tile.
func _things(tile: Node3D) -> Array:
	var out := []
	var last := {}
	var at: Vector2i = tile.get_meta("job").at if tile.has_meta("job") else Vector2i.ZERO
	for c in tile.get_children():
		if c is not InstanceChunk or c.is_in_group("g_cover") or c.mesh == null:
			continue
		if c.get_meta("level", 0) > 0:
			if last:
				last.mates.append(c)
			# a coarser level of the one before
			if last and last.chunk.position == c.position and last.chunk.xf.size() == c.xf.size():
				last.lods.append(c)
			continue
		var key := "%d_%d|%s|%s" % [at.x, at.y, c.mesh.resource_path.get_file(), c.position.snapped(Vector3.ONE * 0.1)]
		last = {"chunk": c, "lods": [c], "mates": [], "rule": _rule(c.mesh), "key": key, "tile": tile}
		if last.rule:
			out.append(last)
	for e: Dictionary in out:
		for i: int in broken.get(e.key, {}):
			_hide(e, i)
	return out


## An instance is not drawn any more, now and when its tile comes back. "gone": it has no body either.
func hide_one(e: Dictionary, i: int, how: String) -> void:
	broken.get_or_add(e.key, {})[i] = how
	_hide(e, i)
	if how == "gone" and bodies.has(e.chunk) and bodies[e.chunk].has(i):
		var b: Node = bodies[e.chunk][i]
		bodies[e.chunk].erase(i)
		b.queue_free()


## The coarser levels may be in other squares: the instance is found there by its place.
func _hide(e: Dictionary, i: int) -> void:
	var chunk: InstanceChunk = e.chunk
	var p := chunk.position + _xf(chunk, i).origin
	_draw(chunk, i, false)
	for c: InstanceChunk in e.mates:
		if not is_instance_valid(c) or c.position.distance_to(p) > c.half + 1.0:
			continue
		for k in c.xf.size() / 12:
			var o := p - c.position
			if absf(c.xf[k * 12 + 3] - o.x) < 0.02 and absf(c.xf[k * 12 + 11] - o.z) < 0.02:
				_draw(c, k, false)


## MultiMesh.set_instance_transform() first fetches the whole buffer back from the graphics card, which takes 28 ms. So the
## chunk gets a new MultiMesh, made from its own list, at the end of the frame.
func _draw(c: InstanceChunk, i: int, shown: bool) -> void:
	if c.get("silent"):
		if not shown:
			_fell(c, i)
		return
	var hidden: Dictionary = c.get_meta("hidden", {})
	if hidden.has(i) != shown:
		return
	if shown:
		hidden.erase(i)
	else:
		hidden[i] = true
	c.set_meta("hidden", hidden)
	if _changed.is_empty():
		_redraw.call_deferred()
	_changed[c] = true


func _redraw() -> void:
	for c: Variant in _changed:
		if not is_instance_valid(c):
			continue
		var n := InstanceChunk.new()
		for p in c.get_script().get_script_property_list():
			if p.usage & PROPERTY_USAGE_SCRIPT_VARIABLE:
				n.set(p.name, c.get(p.name))
		var xf: PackedFloat32Array = c.xf.duplicate()
		for i: int in c.get_meta("hidden"):
			for k in [0, 1, 2, 4, 5, 6, 8, 9, 10]:
				xf[i * 12 + k] = 0.0
		n.xf = xf
		n.waits = false
		c.waits = false                      # with a gap it stays on the card (ChunkRange)
		n.build()
		c.multimesh = n.multimesh
		n.free()
	_changed.clear()


# ---------------------------------------------------------------- the game's own trees (world/tree_library.gd)
## They are drawn in the place of a tile's simple ones, whose chunks are kept, `silent`, for the collision. This works with and
## without that file.
static var _library: Variant = null

static func library() -> Variant:
	if _library == null and ResourceLoader.exists("res://world/tree_library.gd"):
		_library = load("res://world/tree_library.gd")
	return _library


## What is really drawn for an instance: {mesh, basis, seed}; seed < 0: an ordinary mesh.
func model_of(e: Dictionary, i: int) -> Dictionary:
	var c: InstanceChunk = e.chunk
	if c.get("silent"):
		var q := _row_of(c, i)
		if q:
			var r: PackedFloat32Array = q[2]
			var a: int = q[3]
			return {"mesh": library().meshes[int(r[a + 13])][0], "seed": r[a + 12],
					"basis": Basis(Vector3(r[a], r[a + 4], r[a + 8]), Vector3(r[a + 1], r[a + 5], r[a + 9]), Vector3(r[a + 2], r[a + 6], r[a + 10]))}
	return {"mesh": c.mesh, "basis": _xf(c, i).basis, "seed": -1.0}


## [tile node, square, its rows, where in them] of the tree that stands for an instance, or [].
func _row_of(c: InstanceChunk, i: int) -> Array:
	var n := c.get_parent()
	if n == null or not n.has_meta("trees"):
		return []
	var p := c.position + _xf(c, i).origin
	var side: float = library().CELL
	var k := Vector2i(floori(p.x / side), floori(p.z / side))
	var all: Dictionary = n.get_meta("trees")
	if not all.has(k):
		return []
	var rows: PackedFloat32Array = all[k][0]
	for a in range(0, rows.size(), library().FLOATS):
		if absf(rows[a + 3] - p.x) < 0.02 and absf(rows[a + 11] - p.z) < 0.02:
			return [n, k, rows, a]
	return []


## Such a tree is gone: out of the list of the near ones, and out of the flat pictures.
func _fell(c: InstanceChunk, i: int) -> void:
	var q := _row_of(c, i)
	if q.is_empty():
		return
	var n: Node3D = q[0]
	var rows: PackedFloat32Array = q[2]
	var x := rows[q[3] + 3]
	var z := rows[q[3] + 11]
	# a worker may be reading the old lists
	var all: Dictionary = (n.get_meta("trees") as Dictionary).duplicate()
	all[q[1]] = [rows.slice(0, q[3]) + rows.slice(q[3] + int(library().FLOATS))]
	n.set_meta("trees", all)
	if _thinner.is_empty():
		_thin_far.call_deferred()
	var far: float = library().FAR_SIDE
	_thinner.get_or_add(n, {})[Vector2i(floori(x / far), floori(z / far))] = true


func _thin_far() -> void:
	world.get("trees").changed()
	for n: Variant in _thinner:
		if is_instance_valid(n):
			for k: Vector2i in _thinner[n]:
				WorkerThreadPool.add_task(_far_again.bind(n.get_instance_id(), n.get_meta("trees"), k, n.get_meta("fill", {}).get(k, [PackedFloat32Array()])[0]))
	_thinner.clear()


## Worker: the flat pictures of a square, without the trees that are gone.
func _far_again(id: int, all: Dictionary, k: Vector2i, fill: PackedFloat32Array) -> void:
	var far: float = library().FAR_SIDE
	var rows := PackedFloat32Array()
	var w: int = library().FLOATS
	for c: Vector2i in all:
		var r: PackedFloat32Array = all[c][0]
		for a in range(0, r.size(), w):
			if floori(r[a + 3] / far) == k.x and floori(r[a + 11] / far) == k.y:
				rows.append_array(r.slice(a, a + w))
	rows.append_array(fill)                  # the crowns that only fill the wood from afar stay
	_far_there.call_deferred(id, k, library()._far_node([rows]) if rows else null)


func _far_there(id: int, k: Vector2i, now: MultiMeshInstance3D) -> void:
	var n := instance_from_id(id) as Node3D if is_instance_id_valid(id) else null
	if n == null or n.is_queued_for_deletion():
		if now:
			now.free()
		return
	var far: float = library().FAR_SIDE
	for c in n.get_children():
		if c is MultiMeshInstance3D and c.material_override and c.material_override == library().far_material:
			var m: Vector3 = c.custom_aabb.get_center()
			if floori(m.x / far) == k.x and floori(m.z / far) == k.y:
				c.queue_free()
	if now:
		n.add_child(library().named(now))


## The street lamp at `p` (scene) is broken: its light goes, also when its tile comes back.
func lamp_out(p: Vector3) -> void:
	_dark.append([WorldOrigin.tile_at(p), WorldOrigin.local_at(p)])
	_lamps_out()


func _lamps_out() -> void:
	for k: String in world.loaded:
		var n: Node3D = world.loaded[k]
		if not n.has_meta("lights") or n.get_meta("dark", 0) == _dark.size():
			continue
		n.set_meta("dark", _dark.size())
		var a: PackedFloat32Array = n.get_meta("lights")
		var left := PackedFloat32Array()
		for i in range(0, a.size(), 7):
			var here := n.position + Vector3(a[i], a[i + 1], a[i + 2])
			var on := true
			for q: Array in _dark:
				var d := here - WorldOrigin.to_scene(q[0], q[1])
				on = on and Vector2(d.x, d.z).length() > 2.6
			if on:
				left.append_array(a.slice(i, i + 7))
		if left.size() != a.size():
			n.set_meta("lights", left)
			var h := n.get_node_or_null("Halos")
			if h:
				h.name = "Old"
				h.queue_free()


## A tree too high up, which TreeLibrary made as small as a point: no size, no body.
static func nothing(xf: PackedFloat32Array, i: int) -> bool:
	return xf[i * 12 + 1] == 0.0 and xf[i * 12 + 5] == 0.0 and xf[i * 12 + 9] == 0.0


func _near(e: Dictionary, at: Vector3, a: Vector3, b: Vector3) -> void:
	var chunk: InstanceChunk = e.chunk
	var have: Dictionary = bodies.get(chunk, {})
	var far := chunk.half + RADIUS + MORE
	var lc := aim - at if aim != Vector3.INF else Vector3.INF
	if have.is_empty() and Vector2(at.x - a.x, at.z - a.z).length_squared() > far * far and (aim == Vector3.INF or Vector2(lc.x, lc.z).length_squared() > far * far):
		return
	var xf := chunk.xf
	var gone: Dictionary = broken.get(e.key, {})
	var la := a - at
	var lb := b - at
	for i in xf.size() / 12:
		var x := xf[i * 12 + 3]
		var z := xf[i * 12 + 11]
		var d2 := minf((x - la.x) * (x - la.x) + (z - la.z) * (z - la.z), (x - lb.x) * (x - lb.x) + (z - lb.z) * (z - lb.z))
		if aim != Vector3.INF:
			d2 = minf(d2, (x - lc.x) * (x - lc.x) + (z - lc.z) * (z - lc.z))
		if not have.has(i):
			# a stone's hull is worked out by a worker: it stands a frame or two later
			if d2 < RADIUS * RADIUS and gone.get(i) != "gone" and not nothing(xf, i) and not (e.rule.kind == "hull" and not e.rule.has("points")):
				have[i] = _make(e, i, at)
		elif d2 > (RADIUS + MORE) * (RADIUS + MORE):
			_free(e.lods, have[i], i)
			have.erase(i)
	if have.is_empty():
		bodies.erase(chunk)
	else:
		bodies[chunk] = have


func _drop(chunk: Variant) -> void:
	if bodies.has(chunk):
		for b: PhysicsBody3D in bodies[chunk].values():
			b.queue_free()
		bodies.erase(chunk)


func _free(lods: Array, b: PhysicsBody3D, i: int) -> void:
	if b is RigidBody3D:
		for l: InstanceChunk in lods:
			_draw(l, i, true)
	b.queue_free()


static func _xf(c: InstanceChunk, i: int) -> Transform3D:
	var f := c.xf.slice(i * 12, i * 12 + 12)
	return Transform3D(Basis(Vector3(f[0], f[4], f[8]), Vector3(f[1], f[5], f[9]), Vector3(f[2], f[6], f[10])),
			Vector3(f[3], f[7], f[11]))


func _make(e: Dictionary, i: int, at: Vector3) -> PhysicsBody3D:
	var t := _xf(e.chunk, i)
	var size := t.basis.get_scale().x
	var r: Dictionary = e.rule
	var b: PhysicsBody3D
	if r.has("kg"):
		var rb := RigidBody3D.new()
		rb.mass = r.kg * size * size * size
		rb.collision_layer = Car.LOOSE
		rb.collision_mask = Car.GROUND | Car.LOOSE | Car.FIXED | Car.RAILS
		rb.angular_damp = 0.6
		rb.sleeping = true       # it stays as it was placed until something touches it
		var mi := MeshInstance3D.new()
		mi.mesh = e.chunk.mesh
		mi.scale = Vector3.ONE * size
		rb.add_child(mi)
		for l: InstanceChunk in e.lods:
			_draw(l, i, false)
		b = rb
	else:
		b = StaticBody3D.new()
		b.collision_layer = Car.RAILS if r.get("rail", false) else Car.FIXED
		b.set_meta("e", e)
		b.set_meta("i", i)
		b.collision_mask = 0
		if r.stuff == "wood" and r.kind == "post":
			TreeParts.want(model_of(e, i).mesh)
	b.set_meta("stuff", r.stuff)
	var cs := CollisionShape3D.new()
	cs.shape = _shape(e.chunk.mesh, r, snappedf(size, 0.05))
	cs.position = r.mid * size
	b.add_child(cs)
	b.transform = Transform3D(t.basis.orthonormalized(), at + t.origin)
	add_child(b)
	return b


func _shape(mesh: Mesh, r: Dictionary, size: float) -> Shape3D:
	var k := [mesh, size]
	if _shapes.has(k):
		return _shapes[k]
	var s: Shape3D
	if r.kind == "hull":
		s = ConvexPolygonShape3D.new()
		var p := PackedVector3Array()
		for v: Vector3 in r.points:
			p.append(v * size)
		s.points = p
	elif r.kind == "post":
		s = CylinderShape3D.new()
		s.radius = r.size.x * size
		s.height = r.size.y * size
	else:
		s = BoxShape3D.new()
		s.size = r.size * size
	_shapes[k] = s
	return s


## What to do with a mesh, from its name and its size.
func _rule(mesh: Mesh) -> Dictionary:
	if _rules.has(mesh):
		return _rules[mesh]
	var file := mesh.resource_path.get_file().get_basename()
	var near := RoadPlants.near() if RoadPlants.HEDGE in file else null
	var r := rule_for(file, (near if near else mesh).get_aabb())
	_rules[mesh] = r
	# what bends when it is hit: its triangles must be there then, and the disk may be slow
	if r.get("rail", false) or r.get("kind") == "post" and r.stuff == "metal":
		WorkerThreadPool.add_task(MeshFile.kept.bind(mesh.resource_path))
	if r.get("kind") == "hull":
		var path := mesh.resource_path
		var box := mesh.get_aabb()
		WorkerThreadPool.add_task(func() -> void:
			var p := _outermost(MeshFile.read(path), box)
			(func() -> void: r.points = p).call_deferred())
	return r


## Worker: the points of a mesh that lie farthest out in many directions, enough for the hull of a stone. create_convex_shape()
## takes up to 170 ms on the main thread, and first fetches the mesh back from the graphics card.
static func _outermost(surfaces: Array, box: AABB) -> PackedVector3Array:
	var out := PackedVector3Array()
	var all := PackedVector3Array()
	for s: Array in surfaces:
		if s:
			all.append_array(s[Mesh.ARRAY_VERTEX])
	if all.size() < 4:
		for i in 8:
			out.append(box.get_endpoint(i))
		return out
	const WAYS := 42
	var ways: Array[Vector3] = [Vector3.UP, Vector3.DOWN, Vector3.LEFT, Vector3.RIGHT, Vector3.FORWARD, Vector3.BACK]
	for i in WAYS:
		var y := 1.0 - 2.0 * (i + 0.5) / WAYS
		var a := i * 2.399963
		ways.append(Vector3(cos(a) * sqrt(1.0 - y * y), y, sin(a) * sqrt(1.0 - y * y)))
	for way in ways:
		var best := all[0]
		var most := best.dot(way)
		for v in all:
			var d := v.dot(way)
			if d > most:
				most = d
				best = v
		if not best in out:
			out.append(best)
	return out


static func rule_for(file: String, box: AABB) -> Dictionary:
	var n := file.to_lower()
	var tall := box.end.y
	var square := _of_a_square(n, box)
	if square:
		return square if square["size"] != null else {}
	for k: String in LOOSE_KG:
		if k in n:
			return {"kind": "box", "size": box.size.max(Vector3.ONE * 0.08), "mid": box.get_center(), "kg": LOOSE_KG[k],
					"stuff": "metal" if k in ["metal_bin", "drum", "dumpster"] else ("wood" if k in ["pallet", "bench", "table"] else "plastic")}
	if "far_" in n or "bush" in n and not "tree" in n or "cover" in n or "grass" in n or "fern" in n or "ivy" in n or "mirror" in n:
		return {}
	if "hedge" in n:
		return {"kind": "box", "size": Vector3(box.size.x, box.size.y, box.size.z * 0.5), "mid": box.get_center(), "stuff": "leaves"}
	if "rock" in n or "boulder" in n:
		return {"kind": "hull", "mid": Vector3.ZERO, "stuff": "stone"}
	for k in ["tree", "palm", "oak", "cypress", "pine", "fir", "beech", "aspen", "birch", "larch", "chestnut"]:
		if k in n:
			# the trunks of our trees: about 1/60 of the height
			return {"kind": "post", "size": Vector2(clampf(tall * 0.0165, 0.06, 0.40), 3.0), "mid": Vector3(0, 1.3, 0), "stuff": "wood"}
	for k in ["light", "lamp", "pole", "post"]:
		if k in n and tall > 2.0:
			return {"kind": "post", "size": Vector2(0.11, 3.0), "mid": Vector3(0, 1.4, 0), "stuff": "wood" if "wood" in n else "metal"}
	if "railing_" in n:                  # thin bars: they give much earlier than a beam made to stop cars
		return {"kind": "box", "size": box.size.max(Vector3.ONE * 0.12), "mid": box.get_center(), "stuff": "metal", "rail": true, "give": 0.35}
	if "guardrail" in n:
		return {"kind": "box", "size": box.size.max(Vector3.ONE * 0.12), "mid": box.get_center(), "stuff": "metal", "rail": true}
	if maxf(box.size.x, box.size.z) > 4.5 or tall < 0.25:
		return {}
	return {"kind": "box", "size": box.size.max(Vector3.ONE * 0.08), "mid": box.get_center(), "stuff": "metal"}


## of a square: [the box a car runs into, m (0: the whole mesh), what it is made of, kg (0: it does not move)]
const SQUARE := {"fountain": [0.0, 0.0, 0.0, "stone", 0.0], "bench_granite": [0.0, 0.0, 0.0, "stone", 420.0], "bollard": [0.0, 0.0, 0.0, "stone", 0.0],
		"planter": [0.0, 0.0, 0.0, "stone", 480.0], "tree_pot_tub": [1.35, 0.62, 1.35, "plastic", 520.0], "tree_pot": [0.62, 0.55, 0.62, "stone", 120.0],
		"umbrella": [0.5, 2.4, 0.5, "metal", 45.0], "bike_rack": [0.0, 0.0, 0.0, "metal", 0.0], "noticeboard": [0.0, 0.0, 0.0, "metal", 60.0]}


## The things of the squares (beamng/pipeline/piazze.py): their names hold "tree", "table", ... but not their weight, and a crown or a
## parasol is not where the car runs into it. {} for any other mesh, a rule without a size for one without collision.
static func _of_a_square(n: String, box: AABB) -> Dictionary:
	if not "prop_piazza_" in n:
		return {}
	var what := n.get_slice("prop_piazza_", 1)
	for k: String in SQUARE:
		if what.begins_with(k):
			var r: Array = SQUARE[k]
			var size := Vector3(r[0], r[1], r[2]) if r[0] > 0.0 else box.size
			var rule := {"kind": "box", "size": size, "mid": Vector3(0, size.y / 2, 0) if r[0] > 0.0 else box.get_center(), "stuff": r[3]}
			if r[4] > 0.0:
				rule.kg = r[4]
			return rule
	return {"size": null} if what.begins_with("tree_ring") else {}
