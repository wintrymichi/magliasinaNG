extends Node
## Collision round the car: what there is, and a drive into a tree, a lamp and a bin.
##   godot --headless --fixed-fps 120 --path godot/game res://tests/solids_test.tscn -- --packages=<f> --spawn=magliaso

var g: Game
var fails := 0


func _ready() -> void:
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	g.destruction.on = false                 # how things hold; tests/destruction_test.gd: how they break
	for i in 120:
		await get_tree().physics_frame
	var worst := 0
	for i in 40:
		var t0 := Time.get_ticks_usec()
		g.solids._scan(g.car.global_position, g.car.global_position)
		worst = maxi(worst, Time.get_ticks_usec() - t0)
	print("a scan takes up to %.2f ms" % (worst / 1000.0))
	var kinds := {}
	for t: Variant in g.solids._tiles:
		for e: Dictionary in g.solids._tiles[t]:
			var k := "%s %s" % [e.rule.stuff, "loose" if e.rule.has("kg") else e.rule.kind]
			kinds[k] = kinds.get(k, 0) + e.chunk.xf.size() / 12
	print("things in the tiles here: ", kinds)
	await _drive_into("tree_", "wood")
	await _drive_into("light_single", "metal")
	await _drive_into("metal_bin", "metal")
	print("FAILED: %d" % fails if fails else "all passed")
	get_tree().quit(1 if fails else 0)


## Puts the car 7 m from the nearest `what` with free ground round it, and lets it roll into it at 36 km/h.
func _drive_into(what: String, stuff: String) -> void:
	var best := INF
	var at := Vector3.ZERO
	var loose := false
	for t: Variant in g.solids._tiles:
		for e: Dictionary in g.solids._tiles[t]:
			if what in e.chunk.mesh.resource_path:
				for i in e.chunk.xf.size() / 12:
					var p: Vector3 = t.position + e.chunk.position + NearSolids._xf(e.chunk, i).origin
					if p.distance_to(g.car.global_position) < best:
						best = p.distance_to(g.car.global_position)
						at = p
						loose = e.rule.has("kg")
	if best == INF:
		print("no %s here" % what)
		return
	var space := g.get_world_3d().direct_space_state
	var done := false
	for k in 16:
		var a := TAU * k / 16.0
		var dir := Vector3(-sin(a), 0, -cos(a))
		var q := PhysicsRayQueryParameters3D.create(at + Vector3(0, 1.0, 0) - dir * 9.5, at + Vector3(0, 1.0, 0) - dir * 0.8, 1)
		if space.intersect_ray(q):
			continue
		var down := PhysicsRayQueryParameters3D.create(at - dir * 7.0 + Vector3(0, 3, 0), at - dir * 7.0 - Vector3(0, 4, 0), 1)
		var h := space.intersect_ray(down)
		if h.is_empty() or absf(h.position.y - at.y) > 0.6 or h.normal.y < 0.97:
			continue
		g.car.place(h.position + Vector3(0, 0.03, 0), a)
		g.solids._scan(at, at)
		await get_tree().physics_frame
		await get_tree().physics_frame
		g.car.linear_velocity = dir * 10.0
		for w in g.car.wheels:
			w.spin = 10.0 / w.radius
		var hit := 0.0
		var on := ""
		for i in 150:
			await get_tree().physics_frame
			if g.car.hit > hit and g.car.hit_on and g.car.hit_on.has_meta("stuff"):
				hit = g.car.hit
				on = g.car.hit_on.get_meta("stuff")
		if on == "":
			continue
		var ok := on == stuff and (hit < 4.0 if loose else hit > 3.0)
		fails += 0 if ok else 1
		print("%s into %s: %s, change of speed %.2f m/s, car now %.1f m/s, upright %.2f" % ["ok  " if ok else "FAIL", what, on, hit,
				g.car.speed, g.car.global_basis.y.y])
		done = true
		break
	if not done:
		fails += 1
		print("FAIL no hit on ", what)
