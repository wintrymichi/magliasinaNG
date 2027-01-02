extends Node
## The boats in the game: start at a mooring, drive, turn, stop, no way out in deep water, out at the shore, then a car again.
##   godot --headless --fixed-fps 120 --path . res://tests/boat_test.tscn -- --packages=<zones> --spawn=agno [--boat=pesca]
## The zone ti_0_0 (lake of Agno) is enough.

var g: Game
var bad := 0


func _ok(what: String, good: bool) -> void:
	print("%s %s" % ["ok  " if good else "FAIL", what])
	bad += int(not good)


func _steps(n: int) -> void:
	for i in n:
		await get_tree().physics_frame


func _ready() -> void:
	if Garage.of_kind("foot") == null:
		Garage.add(load("res://tests/garage_foot.gd"))
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	var only := Game.option("boat", "")
	for s in Garage.specs():
		if s.kind == "boat" and (only == "" or s.name == BoatKind.named(only).title):
			await _boat(s)
	await g.use_car(CarSpec.compact(), Color.BLUE)
	await _steps(3)
	while g._moving:
		await get_tree().process_frame
	await _steps(360)
	var l := Lake.new(g.world)
	l.look(g.car.global_position)
	_ok("not in the water", l.depth_at(g.car.global_position) < 0.1)
	_ok("a car again, on its wheels", g.ride == null and g.body.visible and g.car.wheels.all(func(w: Tyre) -> bool: return w.contact))
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)


func _boat(s: CarSpec) -> void:
	print("== ", s.name, " | ", s.facts)
	await g.use_car(s, s.paint)
	await _steps(360)
	var b: Boat = g.ride as Boat
	_ok("on board", b != null and b.on and g.car.speed < 1.0)
	if b == null:
		return
	var p := b.physics
	var c := g.car
	var start := WorldOrigin.tile_at(c.global_position)
	print("     %s, tile %s, level %.2f, depth %.1f m" % [b._safe.get("name", ""), start, b.level, b.lake.depth_at(c.global_position)])
	_ok("it floats upright", absf(c.global_position.y - b.level) < 0.6 and c.global_basis.y.y > 0.96 and p.wet > 0.05)
	_ok("water under it", b.lake.depth_at(c.global_position) > 0.8)
	_ok("nobody gets out in deep water, or the shore is near", b.may_leave() == (b.lake.depth_at(c.global_transform * Vector3(-s.hull[0].x / 2 - 0.55, 0.1, 0.1)) < Boat.WADE))
	var from := c.global_position
	var o := WorldOrigin.tile
	p.gas = 1.0
	p.wheel = 0.0
	var top := 0.0
	for i in 10:
		await _steps(120)
		top = maxf(top, p.speed)
		if b.lake.depth_at(c.global_position - c.global_basis.z * p.speed * 5.0) < 1.5 or is_nan(b.lake.depth_at(c.global_position - c.global_basis.z * p.speed * 5.0)):
			p.wheel = 1.0
	_ok("it runs: %.0f km/h" % (top * 3.6), top > 6.0)
	_ok("the engine is heard at %.0f revs" % c.engine.rpm, c.engine.rpm > s.idle)
	_ok("it has gone somewhere", WorldOrigin.tile != o or c.global_position.distance_to(from) > 20.0)
	p.gas = 0.0
	p.wheel = 0.0
	await _steps(120 * 15)
	_ok("without gas it slows down: %.1f km/h" % (p.speed * 3.6), absf(p.speed) < 4.5)
	# at the shore one can get out, and back in
	var shore := _shore(b)
	if shore.is_empty():
		_ok("a shore is found", false)
		return
	print("     shore at tile %s %s yaw %.2f" % [shore.tile, shore.p, shore.yaw])
	g.jump_to(shore)
	await g.ready_to_drive
	var put := g.car.global_position
	await _steps(240)
	print("     put at tile %s %s, drifted %.2f m, yaw %.2f" % [WorldOrigin.tile_at(put), WorldOrigin.local_at(put), put.distance_to(c.global_position), c.global_rotation.y])
	print("     left side %.2f m deep, speed %.2f" % [b.lake.depth_at(c.global_transform * Vector3(-s.hull[0].x / 2 - 0.55, 0.1, 0.1)), c.linear_velocity.length()])
	_ok("at the shore one may leave", b.may_leave())
	_ok("out of the boat", await g.step_out())
	await _steps(120)
	var left: Parked = get_tree().get_first_node_in_group("enterable")
	_ok("the boat lies there", left != null and left.spec.kind == "boat")
	if left:
		await g.step_in(left)
		await _steps(240)
		print("     up %.2f, wet %.2f, depth %.2f, height %.2f" % [c.global_basis.y.y, b.physics.wet, b.lake.depth_at(c.global_position), c.global_position.y - b.level])
		_ok("on board again", g.ride is Boat and g.ride.on and c.global_basis.y.y > 0.9 and b.physics.wet > 0.02)


## A place near here where the left side is over shallow water and the hull still floats.
func _deep(b: Boat, q: Vector3) -> float:
	return NAN if is_nan(b.lake.level_at(q)) or is_nan(g.world.height_at(q)) else b.lake.depth_at(q)      # not there yet is not land


## The hull lies there on water only: no bank under its corners, no wall in it.
func _free(b: Boat, t: Transform3D) -> bool:
	var s := b.spec.hull[0]
	for x: float in [-0.5, 0.5]:
		for z: float in [-0.5, 0.0, 0.5]:
			if not _deep(b, t * (b.spec.hull[1] + Vector3(x * s.x, 0, z * s.z))) > 0.8:
				return false
	var q := PhysicsShapeQueryParameters3D.new()
	q.shape = BoxShape3D.new()
	q.shape.size = s + Vector3(0.1, 0.4, 0.3)
	q.transform = t * Transform3D(Basis(), b.spec.hull[1])
	q.collision_mask = g.car.collision_mask
	q.exclude = [g.car.get_rid()]
	return b.get_world_3d().direct_space_state.intersect_shape(q, 1).is_empty()


## (on waves it drifts some decimetres before it is asked)
func _shore(b: Boat) -> Dictionary:
	var at := g.car.global_position
	for r in range(0, 400, 2):
		for k in 90:
			var a := k * TAU / 90.0
			var q := at + Vector3(cos(a), 0, sin(a)) * r
			if not (_deep(b, q) > 1.4 and _deep(b, q) < 4.0):
				continue
			for y in 16:
				var yaw := y * TAU / 16.0
				var left := Basis(Vector3.UP, yaw) * Vector3(-b.spec.hull[0].x / 2 - 0.55, 0, 0.1)
				if _deep(b, q + left) < 0.95 and _deep(b, q - left) > 1.3 and _free(b, Transform3D(Basis(Vector3.UP, yaw), Vector3(q.x, b.level, q.z))):
					return {"name": "riva", "tile": WorldOrigin.tile_at(q), "p": Vector3(WorldOrigin.local_at(q).x, b.level, WorldOrigin.local_at(q).z), "yaw": yaw, "lake": true}
	return {}
