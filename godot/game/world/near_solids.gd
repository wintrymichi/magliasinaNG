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
var _at := Vector3.INF
var _wait := 0.0


func _init(w: TicinoWorld, c: Car) -> void:
	world = w
	car = c
	WorldOrigin.shifted.connect(_on_shifted)


func _on_shifted(delta: Vector3) -> void:
	_at += delta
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
	for k: String in world.loaded:
		if not k.begins_with("objects"):
			continue
		var n: Node3D = world.loaded[k]
		var d := n.position + Vector3(192, 0, -192) - a
		if maxf(absf(d.x), absf(d.z)) > 192.0 + 90.0:
			continue
		if not _tiles.has(n):
			_tiles[n] = _things(n)
		for e: Dictionary in _tiles[n]:
			_near(e, n.position + e.chunk.position, a, b)


## The things with collision of one tile.
func _things(tile: Node3D) -> Array:
	var out := []
	var last := {}
	for c in tile.get_children():
		if c is not InstanceChunk or c.is_in_group("g_cover") or c.mesh == null:
			continue
		if c.get_meta("level", 0) > 0:
			# a coarser level of the one before
			if last and last.chunk.position == c.position and last.chunk.xf.size() == c.xf.size():
				last.lods.append(c)
			continue
		last = {"chunk": c, "lods": [c], "rule": _rule(c.mesh)}
		if last.rule:
			out.append(last)
	return out


func _near(e: Dictionary, at: Vector3, a: Vector3, b: Vector3) -> void:
	var chunk: InstanceChunk = e.chunk
	var have: Dictionary = bodies.get(chunk, {})
	var far := chunk.half + RADIUS + MORE
	if have.is_empty() and Vector2(at.x - a.x, at.z - a.z).length_squared() > far * far:
		return
	var xf := chunk.xf
	var la := a - at
	var lb := b - at
	for i in xf.size() / 12:
		var x := xf[i * 12 + 3]
		var z := xf[i * 12 + 11]
		var d2 := minf((x - la.x) * (x - la.x) + (z - la.z) * (z - la.z), (x - lb.x) * (x - lb.x) + (z - lb.z) * (z - lb.z))
		if not have.has(i):
			if d2 < RADIUS * RADIUS:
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
			l.multimesh.set_instance_transform(i, _xf(l, i))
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
		rb.collision_mask = Car.GROUND | Car.LOOSE | Car.FIXED
		rb.angular_damp = 0.6
		rb.sleeping = true       # it stays as it was placed until something touches it
		var mi := MeshInstance3D.new()
		mi.mesh = e.chunk.mesh
		mi.scale = Vector3.ONE * size
		rb.add_child(mi)
		for l: InstanceChunk in e.lods:
			l.multimesh.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ZERO), t.origin))
		b = rb
	else:
		b = StaticBody3D.new()
		b.collision_layer = Car.FIXED
		b.collision_mask = 0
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
		if not r.has("points"):
			r.points = (mesh.create_convex_shape(true, true) as ConvexPolygonShape3D).points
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
	var r := rule_for(mesh.resource_path.get_file().get_basename(), mesh.get_aabb())
	_rules[mesh] = r
	return r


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
	if "guardrail" in n:
		return {"kind": "box", "size": box.size.max(Vector3.ONE * 0.12), "mid": box.get_center(), "stuff": "metal"}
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
