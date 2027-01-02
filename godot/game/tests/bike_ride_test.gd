extends Node
## A motorbike in the real game: gets on it, rides, falls, gets up, gets off and on again, and goes back to a car.
##   godot --headless --fixed-fps 120 --path . res://tests/bike_ride_test.tscn -- --packages=<zones> [--bike=Gekko] [--spawn=magliaso] [--shots=<folder>]

var g: Game
var bad := 0
var shots := Game.option("shots")


func _ok(what: String, good: bool) -> void:
	print("%s %s" % ["ok  " if good else "FAIL", what])
	bad += int(not good)


func _steps(n: int) -> void:
	for i in n:
		await get_tree().physics_frame


func _shot(n: String) -> void:
	if shots == "":
		return
	RenderingServer.render_loop_enabled = true
	for i in 4:
		await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/ride_%s.png" % [shots, n])
	RenderingServer.render_loop_enabled = false       # only the pictures are drawn; needs --fixed-fps


func _ready() -> void:
	if Garage.of_kind("foot") == null:
		Garage.add(load("res://tests/garage_foot.gd"))
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	if shots:
		RenderingServer.render_loop_enabled = false
	var s: CarSpec = null
	for x in Garage.specs():
		if x.kind == "bike" and Game.option("bike", "Gekko").to_lower() in x.name.to_lower():
			s = x
	await g.use_car(s, s.paint)
	await _steps(240)
	var r: BikeRide = g.ride
	var c := g.car
	_ok("on the bike, upright", r.on and r.body.visible and not g.body.visible and c.global_basis.y.y > 0.97 and r.mover.wheels[0].contact and r.mover.wheels[2].contact)
	_ok("it stands (%.3f m/s)" % c.linear_velocity.length(), c.linear_velocity.length() < 0.05)
	_ok("walls can break, and the speedometer is there", g.destruction.on == (Driving.get_option("breaking") == 1) and not g.hud.only_words)
	await _shot("stands")
	var from := c.global_position
	c.gas = 0.7
	await _steps(360)
	_ok("it drives (%.1f m/s, %.0f m)" % [c.speed, from.distance_to(c.global_position)], c.speed > 6.0 and r.mover.state == BikeMover.RIDES)
	await _shot("drives")
	r._see(1)
	await _shot("helmet")
	r._see(0)
	g.hud._left = 0.0
	c.gas = 0.0
	r.mover.fall(c, "Prova.", c.linear_velocity)
	await _steps(50)
	_ok("down: the rider is off", r.rider.thrown() and r.falls == 1 and not r.may_leave())
	await _shot("falls")
	await _steps(360)
	for i in 8:                                       # a slope takes longer
		if r.rider.speed() >= 1.0:
			await _steps(60)
	var far: float = r.rider.parts.chest.global_position.distance_to(c.global_position)
	_ok("the rider lies near it, on the ground (%.1f m, %.2f m/s)" % [far, r.rider.speed()], far < 25.0 and r.rider.speed() < 1.5)
	await _shot("lies")
	r.back()
	await _steps(180)
	_ok("up again", not r.rider.thrown() and r.mover.state == BikeMover.RIDES and c.global_basis.y.y > 0.95 and c.linear_velocity.length() < 0.1)
	_ok("off the bike", await g.step_out())
	await _steps(120)
	var left: Parked = get_tree().get_first_node_in_group("enterable")
	_ok("it stays on its stand, without a rider's box", left != null and left.spec.name == s.name and left.get_children().filter(func(n: Node) -> bool: return n is CollisionShape3D and not n.disabled).size() == 3)
	_ok("its wheels are a car's no longer", c.wheels.size() == 4 and not c.wheels[0] is BikeTyre)
	await _shot("parked")
	if left:
		await g.step_in(left)
		await _steps(240)
		_ok("on it again", g.ride == r and r.body.visible and c.global_basis.y.y > 0.97)
	await g.use_car(CarSpec.sport(), Color.RED)
	await _steps(360)
	# where it lay the ground may be uneven: three wheels will do
	_ok("and a car from the menu", g.ride == null and g.body.visible and c.wheels.filter(func(w: Tyre) -> bool: return w.contact).size() >= 3 and not c.wheels[0] is BikeTyre
			and is_equal_approx(c.physics_material_override.friction, 0.35))
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)
