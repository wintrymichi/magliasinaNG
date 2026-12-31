class_name Breaking
extends Node3D
## Trees, poles, signs and the rest that stands by the road, each in its way: a trunk snaps at the height of the bumper and
## the tree falls, a steel post bends and is torn off its foot when the blow is hard, a wooden pole splinters, a hedge is
## run flat, a sign flies off.
##
## What a trunk takes before it breaks, from pulling tests on real trees (Dorren and Berger 2006): 38.7 * d^2.31 joules, d the
## diameter in cm, times a factor for the kind of wood. 15 cm: 20 kJ, a car at 20 km/h; 30 cm: 100 kJ, 45 km/h; 60 cm: 500 kJ, 97 km/h.

const TOUGH := {"fir": 0.9, "douglas": 0.9, "cypress": 1.0, "larch": 1.1, "aspen": 0.8, "birch": 0.9, "chestnut": 1.1, "oak": 1.35,
		"beech": 1.55, "palm": 0.7}
const LEAF := {"fir": Color(0.12, 0.20, 0.10), "douglas": Color(0.12, 0.20, 0.10), "cypress": Color(0.13, 0.22, 0.10)}

var d: Destruction
var fallen := 0
var _box := BoxShape3D.new()
var _query := PhysicsShapeQueryParameters3D.new()
var _rail_box := BoxShape3D.new()
var _rail_query := PhysicsShapeQueryParameters3D.new()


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
	_query.transform = Transform3D(xf.basis, xf * Vector3(0, 0.68, 0) + car.linear_velocity * dt * 1.6)
	for h in space.intersect_shape(_query, 8):
		_meet(h.collider)
	_signs(dt)


## The place of the car's outline that is nearest to `p`, and the way from there to the car.
func _touch(p: Vector3) -> Array:
	var xf := d.car.global_transform
	var l := xf.affine_inverse() * p
	var on := Vector3(clampf(l.x, -0.84, 0.84), 0.55, clampf(l.z, -1.97, 1.97))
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
	var size := NearSolids._xf(e.chunk, i).basis.get_scale().x
	var to := _touch(b.global_position)
	var at: Vector3 = to[0]
	var n: Vector3 = to[1]
	var v := d.car.linear_velocity
	var r: Dictionary = e.rule
	if r.stuff == "leaves":
		if d.strike(at, n, 2500.0, 40.0, "leaves"):
			_flatten(b, e, i, v)
	elif r.kind == "post" and r.stuff == "wood":
		_trunk(b, e, i, name, size, at, n, v)
	elif r.kind == "post":
		_post(b, e, i, size, at, n, v)
	else:
		_thing(b, e, i, name, size, at, n, v)


# ---------------------------------------------------------------- trees and wooden poles
func _trunk(b: Node3D, e: Dictionary, i: int, name: String, size: float, at: Vector3, n: Vector3, v: Vector3) -> void:
	var mesh: Mesh = e.chunk.mesh
	var box := mesh.get_aabb()
	var tall := box.end.y * size
	var tree := not ("pole" in name or "post" in name or "light" in name)
	var radius: float = e.rule.size.x * size if tree else 0.13 * size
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
	if not d.strike(at, n, need, kg * 0.25, "wood"):
		if into > 4.0 and tree and not b.has_meta("shaken"):
			b.set_meta("shaken", true)
			_leaves(b.global_position, tall, box.size.x * size, name, Vector3.ZERO, 0.12)
		return
	var t := b.global_transform
	var scaled := Vector3.ONE * size
	d.solids.hide_one(e, i, "gone")
	b.queue_free()
	var trunk := CylinderShape3D.new()
	trunk.radius = maxf(radius * 0.8, 0.06)
	trunk.height = tall * 0.72
	var rb := d.rubble.body(mesh, trunk, kg, t, Vector3.ZERO)
	(rb.get_child(0) as MeshInstance3D).scale = scaled
	(rb.get_child(0) as MeshInstance3D).visibility_range_end = 0.0
	rb.get_child(1).position.y = trunk.height / 2.0 + 0.35
	if tree:
		# the branches keep the lying trunk off the ground and brake the fall
		var crown := CylinderShape3D.new()
		crown.radius = clampf(box.size.x * size * 0.16, 0.2, 1.1)
		crown.height = tall * 0.4
		var cs := CollisionShape3D.new()
		cs.shape = crown
		cs.position.y = tall * 0.68
		rb.add_child(cs)
		rb.angular_damp = 0.35
		rb.linear_damp = 0.1
	rb.center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	rb.center_of_mass = Vector3(0, tall * (0.42 if tree else 0.5), 0)
	rb.set_meta("stuff", "wood")
	d.rubble.add(rb, false)
	# the bumper takes the foot along; the top stays behind, so the tree comes down over the car when it is fast and
	# falls away from it when it is slow
	var push := v.slide(Vector3.UP) * 0.8
	rb.linear_velocity = push * clampf(6.0 / tall, 0.25, 0.8)
	var axis := Vector3.UP.cross(push.normalized())
	var kick := push.length() / tall
	rb.angular_velocity = axis * (0.45 if kick < 1.0 else -kick * 0.55) + Vector3(randf_range(-0.12, 0.12), 0, randf_range(-0.12, 0.12))
	_stump(t.origin, radius)
	fallen += 1
	var foot := t.origin + Vector3(0, 0.5, 0)
	d.rubble.flakes(foot, push * 0.7 + Vector3(0, 2, 0), Vector3(0.3, 0.4, 0.3), Color(0.78, 0.62, 0.42, 1.0), 0.07)
	if tree:
		_leaves(t.origin, tall, box.size.x * size, name, push * 0.2, 0.17)


func _leaves(at: Vector3, tall: float, wide: float, name: String, push: Vector3, size: float) -> void:
	var c := Color(0.24, 0.33, 0.12)
	for k: String in LEAF:
		if k in name:
			c = LEAF[k]
	d.rubble.flakes(at + Vector3(0, tall * 0.6, 0), push, Vector3(wide * 0.35, tall * 0.28, wide * 0.35), Color(c, 1.0), size, true)


## What stays in the ground: a short trunk with an uneven, light top.
func _stump(at: Vector3, radius: float) -> void:
	var st := Rubble._tool()
	var top := Rubble._tool()
	const N := 10
	var low := []
	var high := []
	for i in N:
		var a := TAU * i / N
		var p := Vector3(cos(a), 0, sin(a)) * radius
		low.append(p * 1.15 - Vector3(0, 0.3, 0))
		high.append(p + Vector3(0, 0.30 + randf_range(0.0, 0.7) * minf(radius, 0.25), 0))
	var c := Vector3(0, 0.30, 0)
	for i in N:
		var j := (i + 1) % N
		Destruction._facing(st, low[i], low[j], high[j], high[i], (low[i] + low[j]) * 3.0 + Vector3(0, 0.3, 0), 0.8)
		var q := [c, high[i], high[j]]
		if (q[2] - q[0]).cross(q[1] - q[0]).y < 0.0:
			q = [c, high[j], high[i]]
		Rubble._tri(top, q[0], q[1], q[2], 1.0)
	var m := Rubble._commit(st, null)
	m = Rubble._commit(top, m)
	m.surface_set_material(0, _bark())
	m.surface_set_material(1, d.rubble.wood)
	var mi := MeshInstance3D.new()
	mi.mesh = m
	mi.visibility_range_end = 150.0
	var tile := WorldOrigin.tile_at(at)
	mi.position = at - WorldOrigin.to_scene(tile)
	d.rubble.lay(mi, tile)


var _bark_mat: ShaderMaterial
func _bark() -> ShaderMaterial:
	if _bark_mat == null:
		_bark_mat = d.rubble.wood.duplicate()
		_bark_mat.set_shader_parameter("tint", Color(0.30, 0.25, 0.20))
	return _bark_mat


# ---------------------------------------------------------------- steel posts
func _post(b: Node3D, e: Dictionary, i: int, size: float, at: Vector3, n: Vector3, v: Vector3) -> void:
	var mesh: Mesh = e.chunk.mesh
	var tall := mesh.get_aabb().end.y * size
	var need := 34000.0 * clampf(tall / 8.0, 0.3, 1.2)
	var kg := 13.0 * tall
	var into := -v.dot(n)
	if not d.strike(at, n, need, kg * 0.4, "metal"):
		var spent := 0.5 * d.car.mass * into * into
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
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
		out.surface_set_material(s, mesh.surface_get_material(s))
	return out


# ---------------------------------------------------------------- hedges and the rest
func _flatten(b: Node3D, e: Dictionary, i: int, v: Vector3) -> void:
	var t := b.global_transform
	d.solids.hide_one(e, i, "gone")
	b.queue_free()
	var mesh: Mesh = e.chunk.mesh
	var size := NearSolids._xf(e.chunk, i).basis.get_scale().x
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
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
	if not d.strike(at, n, 2500.0 + kg * (12.0 if stone else 45.0), kg, e.rule.stuff):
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
	for t: Variant in d._holders:
		if not is_instance_valid(t):
			continue
		for h: MeshCut.Holder in d._holders[t]:
			if not h.split or not h.ready or not is_instance_valid(h.node):
				continue
			var zero := h.node.global_position
			for k in range(h.parts.size() - 1, -1, -1):
				var part := h.parts[k]
				var box: AABB = part.box
				if box.size.x < 0.0 or box.size.y < 0.0 or box.size.z < 0.0:
					continue                        # a part without a triangle left
				if not me.intersects(AABB(box.position + zero, box.size)) or box.size.x > 9.0 or box.size.z > 9.0:
					continue
				var mid := box.get_center() + zero
				var l := xf.affine_inverse() * (mid - v * dt * 1.6)
				var reach := minf(maxf(box.size.x, box.size.z) / 2.0, 0.5)
				if absf(l.x) > 0.84 + reach or absf(l.z) > 1.97 + reach:
					continue
				if box.position.y + zero.y > xf.origin.y + 1.2:
					continue                     # it hangs higher than the car
				var to := _touch(mid)
				if not d.strike(to[0], to[1], 700.0, 22.0, "metal"):
					continue
				_sign_off(h, k, v)


func _sign_off(h: MeshCut.Holder, k: int, v: Vector3) -> void:
	var part := h.parts[k]
	h.parts.remove_at(k)
	var box: AABB = part.box
	var mid := box.get_center()
	var mesh := h.take(part.tris, mid)
	h.show()
	var zero := h.node.global_position
	d.cut_box(AABB(box.position + zero, box.size).grow(0.08), h.path)
	if mesh.get_surface_count() == 0:
		return
	var shape := BoxShape3D.new()
	shape.size = box.size.max(Vector3.ONE * 0.08)
	var kg := clampf(box.size.length() * 9.0, 4.0, 60.0)
	var rb := d.rubble.body(mesh, shape, kg, Transform3D(Basis.IDENTITY, mid + zero), v * 0.75 + Vector3(0, 1.5, 0))
	rb.angular_velocity = Vector3.UP.cross(v.normalized()) * -minf(v.length() * 0.35, 6.0) + Vector3(0, randf_range(-2, 2), 0)
	rb.set_meta("stuff", "metal")
	d.rubble.add(rb, kg < 12.0)
