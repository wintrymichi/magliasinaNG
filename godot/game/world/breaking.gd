class_name Breaking
extends Node3D
## Trees, poles, signs and the rest that stands by the road, each in its way: a trunk snaps at the height of the bumper and
## the tree falls, a steel post bends and is torn off its foot when the blow is hard, a wooden pole splinters, a hedge is
## run flat, a sign flies off.
##
## What a trunk takes before it breaks, from pulling tests on real trees (Dorren and Berger 2006): 38.7 * d^2.31 joules, d the
## diameter in cm, times a factor for the kind of wood. 15 cm: 20 kJ, a car at 20 km/h; 30 cm: 100 kJ, 45 km/h; 60 cm: 500 kJ, 97 km/h.

const TOUGH := {"fir": 0.9, "douglas": 0.9, "spruce": 0.9, "robinia": 1.5, "cypress": 1.0, "larch": 1.1, "aspen": 0.8, "birch": 0.9, "chestnut": 1.1, "oak": 1.35,
		"beech": 1.55, "palm": 0.7}
const LEAF := {"spruce": Color(0.12, 0.20, 0.10), "fir": Color(0.12, 0.20, 0.10), "douglas": Color(0.12, 0.20, 0.10), "cypress": Color(0.13, 0.22, 0.10)}

var d: Destruction
var fallen := 0
var _down: Array[Dictionary] = []      # trees that are falling
var _stumps: Array = []                # not solid while the car stands on them
var _box := BoxShape3D.new()
var _query := PhysicsShapeQueryParameters3D.new()
var _rail_box := BoxShape3D.new()
var _rail_query := PhysicsShapeQueryParameters3D.new()
var _joules := -1.0                    # what an explosion brings to the thing it is at; < 0: the car hits it


func _init(owner_: Destruction) -> void:
	d = owner_
	_box.size = Vector3(1.72, 0.75, 4.0)
	_query.shape = _box
	_query.collision_mask = Car.FIXED
	_rail_box.size = Vector3(9.0, 2.4, 11.0)
	_rail_query.shape = _rail_box
	_rail_query.collision_mask = Car.RAILS


func forget() -> void:
	fallen = 0
	_down.clear()
	_stumps.clear()


func _exit_tree() -> void:
	TreeParts.finish()


func look(dt: float) -> void:
	var car := d.car
	var space := get_world_3d().direct_space_state
	var xf := car.global_transform
	_rail_query.transform = Transform3D(xf.basis, xf * Vector3(0, 0.6, 0))
	var near := []
	for h in space.intersect_shape(_rail_query, 24):
		var b: Node3D = h.collider
		near.append([b.get_meta("e"), b.get_meta("i"), b.global_transform])
	d.rails.press(near, dt)
	_box.size = Vector3(car.half.x * 2.0 + 0.1, 1.5, car.half.z * 2.0 + 0.1) if d.heavy() else Vector3(1.72, 0.75, 4.0)
	_query.transform = Transform3D(xf.basis, xf * Vector3(0, 0.68, 0) + car.linear_velocity * dt * 1.6)
	for h in space.intersect_shape(_query, 8):
		_meet(h.collider)
	_signs(dt)


## The place of the car's outline that is nearest to `p`, and the way from there to the car.
func _touch(p: Vector3) -> Array:
	var xf := d.car.global_transform
	var l := xf.affine_inverse() * p
	var on := Vector3(clampf(l.x, -d.car.half.x, d.car.half.x), 0.55, clampf(l.z, -d.car.half.z, d.car.half.z))
	var out := Vector3(on.x - l.x, 0, on.z - l.z)
	if out.length_squared() < 1e-4:
		# the thing is already inside the outline: the way against the car's motion
		out = -(d.car.linear_velocity * xf.basis)
		out.y = 0.0
	var n := xf.basis * out.normalized()
	return [xf * on, Vector3(n.x, 0, n.z).normalized()]


func _meet(b: Node3D) -> void:
	if not b.has_meta("e") or b.is_queued_for_deletion():
		return
	var e: Dictionary = b.get_meta("e")
	var i: int = b.get_meta("i")
	var name := (e.chunk.mesh as Mesh).resource_path.get_file().get_basename().to_lower()
	var to := _touch(_nearest(b, e, i))
	_break(b, e, i, name, to[0], to[1], d.car.linear_velocity)


## The place of a thing that the car comes to first: a hedge or a railing is longer than the car is wide, and its middle may lie aside.
func _nearest(b: Node3D, e: Dictionary, i: int) -> Vector3:
	var r: Dictionary = e.rule
	if r.kind != "box" or not r.get("size") is Vector3 or maxf(r.size.x, r.size.z) < 1.0:
		return b.global_position
	var half: Vector3 = r.size * NearSolids._xf(e.chunk, i).basis.get_scale().x / 2.0
	var t := b.global_transform.orthonormalized()
	var v := d.car.linear_velocity
	var nose := d.car.global_position + (v.normalized() * d.car.half.z if v.length() > 1.0 else Vector3.ZERO)
	var l := t.affine_inverse() * nose
	return t * Vector3(clampf(l.x, -half.x, half.x), 0.0, clampf(l.z, -half.z, half.z))


## Is it enough? The car loses what it takes; an explosion has it or not.
func _gives(at: Vector3, n: Vector3, energy: float, kg: float, what: String) -> bool:
	if _joules < 0.0:
		return d.strike(at, n, energy, kg, what)
	if _joules < energy:
		return false
	d.broke.emit(what, at, 0.0)
	return true


## An explosion at `at`. False when something there has still to be read: then it is to be called again.
func blast(at: Vector3, radius: float, force: float, later: Array[Callable]) -> bool:
	var all := true
	for q: Array in d.solids.around(at, radius):
		var e: Dictionary = q[0]
		var p: Vector3 = q[2]
		var box: AABB = e.chunk.mesh.get_aabb()
		var near := Vector3(p.x, clampf(at.y, p.y + box.position.y, p.y + box.end.y), p.z)
		var hard := 1.0 - near.distance_to(at) / radius
		if hard <= 0.0:
			continue
		if e.rule.stuff == "wood" and e.rule.kind == "post" and TreeParts.of(d.solids.model_of(e, q[1]).mesh.resource_path).is_empty():
			TreeParts.want(d.solids.model_of(e, q[1]).mesh)
			all = false
			continue
		later.append(_blast_one.bind(e, q[1], at, near, hard, force))
	return all


func _blast_one(e: Dictionary, i: int, from: Vector3, p: Vector3, hard: float, force: float) -> void:
	if not is_instance_valid(e.chunk) or not is_instance_valid(e.tile) or d.solids.broken.get(e.key, {}).get(i) == "gone":
		return
	var way := (p - from).slide(Vector3.UP)
	way = way.normalized() if way.length() > 0.05 else Vector3.RIGHT.rotated(Vector3.UP, randf() * TAU)
	var push := (way * (4.0 + 13.0 * hard) + Vector3(0, 2.0 + 5.0 * hard, 0)) * sqrt(force)
	var b := d.solids.body_of(e, i)
	if b == null:
		return
	if e.rule.get("rail", false):
		d.rails.blast([e, i, b.global_transform], push, hard * sqrt(force))
		return
	if b is RigidBody3D:
		_throw(b, e, i, push)
		return
	_joules = 260000.0 * force * pow(hard, 1.5)
	var name := (e.chunk.mesh as Mesh).resource_path.get_file().get_basename().to_lower()
	_break(b, e, i, name, Vector3(b.global_position.x, p.y, b.global_position.z), -way, push)
	_joules = -1.0


## A loose thing (a bin, a chair) is thrown, and does not go back to its place as those the car pushes do.
func _throw(b: RigidBody3D, e: Dictionary, i: int, push: Vector3) -> void:
	var size := NearSolids._xf(e.chunk, i).basis.get_scale().x
	var mine := b.get_child(0).duplicate() as MeshInstance3D
	var shape := b.get_child(b.get_child_count() - 1) as CollisionShape3D
	var rb := d.rubble.body(mine.mesh, shape.shape, b.mass, b.global_transform, push * clampf(6.0 / sqrt(b.mass), 0.3, 1.3))
	mine.free()
	(rb.get_child(0) as MeshInstance3D).scale = Vector3.ONE * size
	rb.get_child(1).position = shape.position
	rb.angular_velocity = Vector3(randf_range(-5, 5), randf_range(-5, 5), randf_range(-5, 5))
	rb.set_meta("stuff", e.rule.stuff)
	d.solids.hide_one(e, i, "gone")
	d.rubble.add(rb, b.mass < 12.0)
	d.broke.emit(e.rule.stuff, rb.position, 0.0)


func _break(b: Node3D, e: Dictionary, i: int, name: String, at: Vector3, n: Vector3, v: Vector3) -> void:
	var size := NearSolids._xf(e.chunk, i).basis.get_scale().x
	var r: Dictionary = e.rule
	if r.stuff == "leaves":
		if _gives(at, n, 2500.0, 40.0, "leaves"):
			_flatten(b, e, i, v)
	elif r.kind == "post" and r.stuff == "wood":
		_trunk(b, e, i, name, size, at, n, v)
	elif r.kind == "post":
		_post(b, e, i, size, at, n, v)
	else:
		_thing(b, e, i, name, size, at, n, v)


# ---------------------------------------------------------------- trees and wooden poles
func _trunk(b: Node3D, e: Dictionary, i: int, name: String, size: float, at: Vector3, n: Vector3, v: Vector3) -> void:
	var model := d.solids.model_of(e, i)
	var path: String = model.mesh.resource_path
	var parts := TreeParts.of(path)
	if model.seed >= 0.0:
		name = path.get_file().to_lower()
		size = model.basis.get_scale().y
	var box: AABB = model.mesh.get_aabb()
	var tall := box.end.y * size
	var wide := box.size.x * size
	var tree := not ("pole" in name or "post" in name or "light" in name)
	var radius: float = e.rule.size.x * NearSolids._xf(e.chunk, i).basis.get_scale().x if tree else 0.13 * size
	if tree and parts:
		radius = clampf(parts.thick[mini(4, parts.thick.size() - 1)] * size, 0.04, 0.6)
	var tough := 1.2
	for k: String in TOUGH:
		if k in name:
			tough = TOUGH[k]
			break
	if not tree:
		tough = 0.6                          # dry wood
	var need := tough * 38.7 * pow(radius * 200.0, 2.31)
	var kg := clampf(PI * radius * radius * tall * 0.5 * (900.0 if tree else 600.0) * 1.25, 15.0, 6000.0)
	var into := -v.dot(n)
	# a model that is not taken apart yet holds
	if parts.is_empty() or not _gives(at, n, need, kg * 0.25, "wood"):
		TreeParts.want(model.mesh)
		if into > 4.0 and tree and not b.has_meta("shaken"):
			b.set_meta("shaken", true)
			_leaves(b.global_position, tall, wide, name, Vector3.ZERO, 0.12)
		return
	var foot := b.global_position
	d.solids.hide_one(e, i, "gone")
	b.queue_free()
	fallen += 1
	_snap(parts, model, foot, size, kg, clampf(at.y - foot.y, 0.35, 0.9), tree, name, v)
	var push := v.slide(Vector3.UP) * 0.8
	var where := foot + Vector3(0, 0.55, 0)
	var room := Vector3(radius, 0.3, radius)
	d.rubble.flakes(where, push * 0.6 + Vector3(0, 2.2, 0), room, Color(0.80, 0.64, 0.43, 1.0), 0.09)
	d.rubble.flakes(where, push * 0.3 + Vector3(0, 1.4, 0), room * 1.4, Color(0.33, 0.27, 0.21, 1.0), 0.06)
	if tree:
		_leaves(foot, tall, wide, name, push * 0.2, 0.17)


## The trunk is off its foot: the stump stays, the rest falls in one piece, until it hits something (_crack).
func _snap(parts: Dictionary, model: Dictionary, at: Vector3, size: float, kg: float, high: float, tree: bool, name: String, v: Vector3) -> void:
	var foot: Dictionary = parts.feet[0]
	for f: Dictionary in parts.feet:
		if absf(f.y * size - high) < absf(foot.y * size - high):
			foot = f
	var basis: Basis = model.basis
	var turned := basis.orthonormalized()
	var stump := StaticBody3D.new()
	stump.collision_layer = 0
	stump.collision_mask = 0
	stump.set_meta("stuff", "wood")
	for part in [foot.stump.mesh, foot.stump.cap]:
		if part:
			stump.add_child(_drawn(part, foot.stump.on if part == foot.stump.mesh else [], model, size))
	var post := CylinderShape3D.new()
	post.radius = maxf(parts.thick[1] * size, 0.05)
	post.height = foot.y * size + 0.4
	var cs := CollisionShape3D.new()
	cs.shape = post
	cs.position.y = post.height / 2.0 - 0.4
	stump.add_child(cs)
	var tile := WorldOrigin.tile_at(at)
	stump.transform = Transform3D(turned, at - WorldOrigin.to_scene(tile))
	d.rubble.lay(stump, tile)
	_stumps.append(stump)

	var logs := []
	var weight := 0.0
	for k: int in parts.logs.size():
		var l: Dictionary = parts.logs[k]
		var low: float = foot.y if k == 0 else l.low
		var draw := [[l.mesh, l.on], [l.cap, []]]
		if k == 0:
			draw += [[foot.log.mesh, foot.log.on], [foot.log.cap, []]]
		var nodes: Array[Node3D] = []
		for q: Array in draw:
			if q[0] and q[0].get_surface_count() > 0:
				nodes.append(_drawn(q[0], q[1], model, size))
		var a := TreeParts.axis(parts, low) * size
		var z := TreeParts.axis(parts, l.high) * size
		var r := TreeParts.thick(parts, (low + l.high) / 2.0) * size
		var log := CylinderShape3D.new()
		log.radius = clampf(r, 0.05, 0.6)
		log.height = maxf(a.distance_to(z), 0.2)
		nodes.append(_shape(log, a, z))
		var part := r * r * log.height
		if tree and k > 0:
			# the twigs keep the lying trunk off the ground and brake the fall
			var crown := CylinderShape3D.new()
			crown.radius = clampf(parts.wide * size * (0.13 if k == 1 else 0.10), 0.15, 0.9)
			crown.height = log.height * 0.7
			nodes.append(_shape(crown, a.lerp(z, 0.2), z))
			part *= 1.6
		weight += part
		logs.append({"nodes": nodes, "from": a, "to": z, "part": part, "boughs": []})
	for q: Dictionary in parts.boughs:
		logs[q.log].boughs.append({"node": _drawn(q.mesh, q.on, model, size), "from": q.foot * size, "to": q.tip * size})
	var rb := _joined(logs, kg, weight, Transform3D(turned, at))
	# the bumper takes the foot along; the top stays behind, so the tree comes down over the car when it is fast and
	# falls away from it when it is slow
	var tall: float = parts.tall * size
	var push := v.slide(Vector3.UP) * 0.8
	rb.linear_velocity = push * clampf(6.0 / tall, 0.25, 0.8)
	var kick := push.length() / tall
	rb.angular_velocity = Vector3.UP.cross(push.normalized()) * (0.45 if kick < 1.0 else -kick * 0.55) + Vector3(randf_range(-0.12, 0.12), 0, randf_range(-0.12, 0.12))
	_down.append({"body": rb, "logs": logs, "kg": kg, "weight": weight, "tree": tree, "name": name, "size": size, "wide": parts.wide * size, "tip": Vector3.INF, "age": 0.0})


## One body of logs that still hang together. Its zero stays at the foot of the tree.
func _joined(logs: Array, kg: float, weight: float, at: Transform3D) -> RigidBody3D:
	var rb := RigidBody3D.new()
	var mid := Vector3.ZERO
	var part := 0.0
	for l: Dictionary in logs:
		mid += (l.from + l.to) / 2.0 * l.part
		part += l.part
		for c: Node3D in l.nodes:
			_hang(c, rb)
		for q: Dictionary in l.boughs:
			_hang(q.node, rb)
	rb.mass = maxf(kg * part / weight, 4.0)
	rb.transform = at
	rb.center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	rb.center_of_mass = mid / part
	rb.angular_damp = 0.35
	rb.linear_damp = 0.1
	rb.set_meta("stuff", "wood")
	d.rubble.add(rb, false)
	return rb


static func _hang(n: Node, on: Node) -> void:
	if n.get_parent():
		n.get_parent().remove_child(n)
	on.add_child(n)


static func _shape(s: Shape3D, a: Vector3, b: Vector3) -> CollisionShape3D:
	var cs := CollisionShape3D.new()
	cs.shape = s
	cs.transform = Transform3D(Basis(Quaternion(Vector3.UP, (b - a).normalized())), (a + b) / 2.0)
	return cs


## A piece of a model as a node. The game's own trees are drawn by shaders that take their numbers from a MultiMesh.
func _drawn(mesh: ArrayMesh, on: Array, model: Dictionary, size: float) -> Node3D:
	if model.seed < 0.0 or on.is_empty():
		var mi := MeshInstance3D.new()
		mi.mesh = mesh
		mi.scale = Vector3.ONE * size
		if on.is_empty():
			mi.visibility_range_end = 120.0
		return mi
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_custom_data = true
	m.mesh = mesh
	m.instance_count = 1
	m.buffer = PackedFloat32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, model.seed, 0.0, 1e6, 0.0])
	var mm := MultiMeshInstance3D.new()
	mm.multimesh = m
	mm.scale = Vector3.ONE * size
	return mm


func _physics_process(dt: float) -> void:
	TreeParts.torn = d.rubble.wood
	TreeParts.begin()
	for i in range(_stumps.size() - 1, -1, -1):
		var s: Variant = _stumps[i]
		if not is_instance_valid(s):
			_stumps.remove_at(i)
		elif s.global_position.distance_squared_to(d.car.global_position) > 16.0:
			s.collision_layer = Car.LOOSE
			_stumps.remove_at(i)
	for i in range(_down.size() - 1, -1, -1):
		var t := _down[i]
		if not is_instance_valid(t.body) or t.body.is_queued_for_deletion():
			_down.remove_at(i)
			continue
		var rb: RigidBody3D = t.body
		t.age += dt
		var top: Vector3 = rb.global_transform * (t.logs[-1].to as Vector3) - rb.global_transform * rb.center_of_mass
		var tip := rb.linear_velocity + rb.angular_velocity.cross(top)
		var was: Vector3 = t.tip
		t.tip = tip
		if was != Vector3.INF and t.age > 0.12 and was.distance_to(tip) > 2.2:
			_down.remove_at(i)
			_crack(t, was)


## A falling tree has hit something: the trunk parts at its weak places and some boughs come off.
func _crack(t: Dictionary, tip: Vector3) -> void:
	var rb: RigidBody3D = t.body
	var at := rb.global_transform
	var com := at * rb.center_of_mass
	var v := rb.linear_velocity
	var w := rb.angular_velocity
	d.rubble.drop(rb)
	var groups := [[t.logs[0]]]
	for k in range(1, t.logs.size()):
		if k == 1 and t.logs.size() == 2 or randf() < 0.85:
			groups.append([t.logs[k]])
		else:
			groups[-1].append(t.logs[k])
	var small: Color = Color(0.80, 0.64, 0.43, 1.0)
	for g: Array in groups:
		for l: Dictionary in g:
			for q: Dictionary in l.boughs.duplicate():
				if randf() < 0.6:
					l.boughs.erase(q)
					var long: float = q.from.distance_to(q.to)
					var c := CylinderShape3D.new()
					c.radius = clampf(long * 0.05, 0.05, 0.2)
					c.height = long * 0.75
					var bough := {"nodes": [q.node, _shape(c, q.from, q.to.lerp(q.from, 0.2))], "from": q.from, "to": q.to, "part": 1.0, "boughs": []}
					_loose([bough], clampf(long * long * 3.0, 5.0, 60.0), 1.0, at, com, v, w, 1.6)
		if g != groups[0]:
			var p: Vector3 = at * (g[0].from as Vector3)
			d.rubble.flakes(p, v * 0.4 + Vector3(0, 1.8, 0), Vector3(0.25, 0.2, 0.25), small, 0.07)
		_loose(g, t.kg, t.weight, at, com, v, w, 0.7)
	if t.tree:
		var mid: Vector3 = at * ((t.logs[-1].from + t.logs[-1].to) / 2.0)
		_leaves(mid - Vector3(0, t.wide * 0.4, 0), t.wide, t.wide, t.name, Vector3(0, 0.8, 0), 0.17)
	d.sound_at("wood", com, clampf(tip.length() / 9.0, 0.3, 1.2))


func _loose(logs: Array, kg: float, weight: float, at: Transform3D, com: Vector3, v: Vector3, w: Vector3, wild: float) -> void:
	var rb := _joined(logs, kg, weight, at)
	rb.linear_velocity = v + w.cross(at * rb.center_of_mass - com) + Vector3(randf_range(-1, 1), randf_range(0, 0.8), randf_range(-1, 1)) * wild
	rb.angular_velocity = w * 0.6 + Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)) * wild


func _leaves(at: Vector3, tall: float, wide: float, name: String, push: Vector3, size: float) -> void:
	var c := Color(0.24, 0.33, 0.12)
	for k: String in LEAF:
		if k in name:
			c = LEAF[k]
	d.rubble.flakes(at + Vector3(0, tall * 0.6, 0), push, Vector3(wide * 0.35, tall * 0.28, wide * 0.35), Color(c, 1.0), size, true)


# ---------------------------------------------------------------- steel posts
func _post(b: Node3D, e: Dictionary, i: int, size: float, at: Vector3, n: Vector3, v: Vector3) -> void:
	var mesh: Mesh = e.chunk.mesh
	var tall := mesh.get_aabb().end.y * size
	var need := 34000.0 * clampf(tall / 8.0, 0.3, 1.2)
	var kg := 13.0 * tall
	var into := -v.dot(n)
	if not _gives(at, n, need, kg * 0.4, "metal"):
		var spent := 0.5 * d.car.mass * into * into if _joules < 0.0 else _joules
		if into > 2.5 and spent > need * 0.15 and not b.has_meta("bent"):
			b.set_meta("bent", true)
			_lean(b, e, i, size, -n, clampf(spent / need, 0.0, 1.0) * 0.55)
		return
	var t := b.global_transform
	d.solids.hide_one(e, i, "gone")
	d.solids.lamp_out(t.origin)
	b.queue_free()
	var pole := CylinderShape3D.new()
	pole.radius = 0.09
	pole.height = tall * 0.96
	var push := v.slide(Vector3.UP)
	var rb := d.rubble.body(_lean_mesh(mesh, t.basis.orthonormalized().inverse() * push.normalized(), 0.35, size), pole, kg, t, push * 0.45)
	(rb.get_child(0) as MeshInstance3D).scale = Vector3.ONE * size
	(rb.get_child(0) as MeshInstance3D).visibility_range_end = 0.0
	rb.get_child(1).position.y = tall / 2.0
	rb.center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	rb.center_of_mass = Vector3(0, tall * 0.45, 0)
	rb.angular_velocity = -Vector3.UP.cross(push.normalized()) * minf(push.length() * 1.1 / tall, 5.0)
	rb.set_meta("stuff", "metal")
	d.rubble.add(rb, false)
	fallen += 1
	d.rubble.flakes(t.origin + Vector3(0, 0.3, 0), push * 0.4 + Vector3(0, 2, 0), Vector3(0.3, 0.2, 0.3), Color(0.42, 0.40, 0.38, 1.0), 0.05)


## The post stays, bent away from the car.
func _lean(b: Node3D, e: Dictionary, i: int, size: float, to: Vector3, angle: float) -> void:
	d.solids.hide_one(e, i, "bent")
	var t := b.global_transform
	var mi := MeshInstance3D.new()
	mi.mesh = _lean_mesh(e.chunk.mesh, t.basis.orthonormalized().inverse() * to, angle, size)
	var tile := WorldOrigin.tile_at(t.origin)
	mi.transform = Transform3D(t.basis.orthonormalized().scaled(Vector3.ONE * size), t.origin - WorldOrigin.to_scene(tile))
	d.rubble.lay(mi, tile)


## The mesh bent by `angle` between the foot and the height of a bumper.
static func _lean_mesh(mesh: Mesh, to: Vector3, angle: float, size: float) -> ArrayMesh:
	var out := ArrayMesh.new()
	var axis := Vector3.UP.cross(Vector3(to.x, 0, to.z).normalized()).normalized()
	var pivot := Vector3(0, 0.45 / size, 0)
	for s in mesh.get_surface_count():
		var a: Array = MeshFile.kept(mesh.resource_path)[s].duplicate()
		var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		var nr: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
		for k in v.size():
			var r := Basis(axis, angle * smoothstep(0.05, 0.9, v[k].y * size))
			v[k] = pivot + r * (v[k] - pivot)
			nr[k] = r * nr[k]
		a[Mesh.ARRAY_VERTEX] = v
		a[Mesh.ARRAY_NORMAL] = nr
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, MeshFile.flags(a))
		out.surface_set_material(s, mesh.surface_get_material(s))
	return out


# ---------------------------------------------------------------- hedges and the rest
func _flatten(b: Node3D, e: Dictionary, i: int, v: Vector3) -> void:
	var t := b.global_transform
	d.solids.hide_one(e, i, "gone")
	b.queue_free()
	var mesh: Mesh = RoadPlants.near() if e.chunk.kinds else e.chunk.mesh
	var size := NearSolids._xf(e.chunk, i).basis.get_scale().x
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	if e.chunk.kinds:
		mi.set_instance_shader_parameter("run", e.chunk.kinds[i])
	# run over: low, and laid over in the car's direction
	var lie := t.basis.orthonormalized().scaled(Vector3(size, size * 0.32, size))
	var tile := WorldOrigin.tile_at(t.origin)
	var way := v.slide(Vector3.UP).normalized()
	mi.transform = Transform3D(Basis(Vector3.UP.cross(way).normalized(), 0.18) * lie, t.origin + way * 0.25 - WorldOrigin.to_scene(tile))
	mi.visibility_range_end = 300.0
	d.rubble.lay(mi, tile)
	_leaves(t.origin, 1.2, 2.5, "cypress", v * 0.3, 0.12)


## Bus stops, hydrants, pumps, boulders: torn out of the ground as a whole.
func _thing(b: Node3D, e: Dictionary, i: int, name: String, size: float, at: Vector3, n: Vector3, v: Vector3) -> void:
	var mesh: Mesh = e.chunk.mesh
	var box := mesh.get_aabb()
	var volume := box.size.x * box.size.y * box.size.z * size * size * size
	var stone: bool = e.rule.stuff == "stone"
	var kg := clampf(volume * (1300.0 if stone else 90.0), 25.0, 1e6)
	if kg > 1500.0:
		return                               # rock: that is a wall
	if not _gives(at, n, 2500.0 + kg * (12.0 if stone else 45.0), kg, e.rule.stuff):
		return
	var t := b.global_transform
	d.solids.hide_one(e, i, "gone")
	b.queue_free()
	var shape: Shape3D = b.get_child(0).shape
	var rb := d.rubble.body(mesh, shape, kg, t, v * 0.8 + Vector3(0, 1.0, 0))
	(rb.get_child(0) as MeshInstance3D).scale = Vector3.ONE * size
	rb.get_child(1).position = b.get_child(0).position
	rb.angular_velocity = Vector3(randf_range(-2, 2), randf_range(-2, 2), randf_range(-2, 2))
	rb.set_meta("stuff", e.rule.stuff)
	d.rubble.add(rb, false)


# ---------------------------------------------------------------- signs: many small things in one mesh
func _signs(dt: float) -> void:
	var xf := d.car.global_transform
	var me := AABB(xf * Vector3(0, 0.7, 0), Vector3.ZERO).grow(2.3)
	var v := d.car.linear_velocity
	for h in d.signs:
		if not h.ready or not is_instance_valid(h.node):
			continue
		var zero := h.node.global_position
		for part in h.parts_near(AABB(me.position - zero, me.size)):
			var box: AABB = part.box
			# the place of it that is nearest to the car: a low wall of four metres is met far from its middle
			var p := (xf.origin + v.normalized() * d.car.half.z * 0.6).clamp(box.position + zero, box.end + zero)
			var l := xf.affine_inverse() * (p - v * dt * 1.6)
			if absf(l.x) > d.car.half.x + 0.1 or absf(l.z) > d.car.half.z + 0.1:
				continue
			if box.position.y + zero.y > xf.origin.y + 1.2:
				continue                     # it hangs higher than the car
			var to := _touch(p)
			if (to[1] as Vector3).dot(v) > -1.0:
				to[1] = -v.slide(Vector3.UP).normalized()          # it stands beside the nose: the way the car goes counts
			var stuff := Destruction.stuff_of(h.kinds[part.tris[0] >> 24])
			var need := 700.0 + 1500.0 * maxf(box.size.length() - 3.0, 0.0)
			if stuff in ["wall", "stone"]:
				need = maxf(need, d.J_M2[stuff] * minf(maxf(box.size.x, box.size.z), 2.5) * minf(box.size.y, 2.2))
			if not d.strike(to[0], to[1], need, 22.0, stuff if stuff != "roof" else "stone"):
				continue
			_sign_off(h, part, v)


const FOOT_M := 0.4                     ## an island's post stands 30 cm in the island (islands.py), whose ground stays


func _disc_off(h: MeshCut.Holder, tris: Array, v: Vector3) -> void:
	var c := h.corners(tris[0])
	var box := AABB(c[0], Vector3.ZERO)
	for k: int in tris:
		for p in h.corners(k):
			box = box.expand(p)
	var mesh := h.take(tris, box.get_center())
	if mesh.get_surface_count() == 0:
		return
	var shape := BoxShape3D.new()
	shape.size = box.size.max(Vector3.ONE * 0.06)
	var rb := d.rubble.body(mesh, shape, 4.0, Transform3D(Basis.IDENTITY, box.get_center() + h.node.global_position), v * 0.9 + Vector3(randf_range(-1, 1), 3.5, randf_range(-1, 1)))
	rb.angular_velocity = Vector3(randf_range(-6, 6), randf_range(-4, 4), randf_range(-6, 6))
	rb.set_meta("stuff", "metal")
	rb.set_meta("size", box.size[box.size.min_axis_index()])
	d.rubble.add(rb, true)


func _sign_off(h: MeshCut.Holder, part: Dictionary, v: Vector3) -> void:
	part.gone = true
	var box: AABB = part.box
	var mid := box.get_center()
	var zero := h.node.global_position
	var hit := AABB(box.position + zero, box.size).grow(0.08)
	# the disc of an island's post comes off it
	var disc := (part.tris as Array).filter(func(k: int) -> bool: return h.kinds[k >> 24].begins_with("mp_island_233"))
	if not disc.is_empty():
		_disc_off(h, disc, v)
		hit = AABB(hit.position + Vector3(0, FOOT_M, 0), hit.size - Vector3(0, FOOT_M, 0))
	var mesh := h.take(part.tris, mid)
	h.show()
	d.cut_box(hit, h.path, mid + zero)
	if mesh.get_surface_count() == 0:
		return
	var shape := BoxShape3D.new()
	shape.size = box.size.max(Vector3.ONE * 0.08)
	var kg := clampf(box.size.length() * 9.0, 4.0, 60.0)
	var rb := d.rubble.body(mesh, shape, kg, Transform3D(Basis.IDENTITY, mid + zero), v * 0.75 + Vector3(0, 1.5, 0))
	if not disc.is_empty():                  # its foot is still in the ground of the island: solid there, the post would stay stuck in it
		var foot := FOOT_M + 0.12
		shape.size.y = maxf(box.size.y - foot, 0.2)
		rb.get_child(1).position.y = foot / 2.0
	rb.angular_velocity = Vector3.UP.cross(v.normalized()) * -minf(v.length() * 0.35, 6.0) + Vector3(0, randf_range(-2, 2), 0)
	var stuff := Destruction.stuff_of(h.kinds[part.tris[0] >> 24])
	rb.set_meta("stuff", stuff if not stuff in ["wall", "roof"] else "stone")
	d.rubble.add(rb, kg < 12.0)
