extends Node
## The garage: every vehicle fits its sizes, and one can get out of a car, walk, get in again (garage/README.md).
##   godot --headless --fixed-fps 120 --path . res://tests/garage_test.tscn -- --packages=<zones> --spawn=agno --traffic=1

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
	var names := Garage.specs().map(func(s: CarSpec) -> String: return s.name)
	print("     ", ", ".join(names))
	_ok("the first three, the jet, no name twice", names.size() >= 5 and names.slice(0, 3) == CarSpec.all().map(func(s: CarSpec) -> String: return s.name)
			and Garage.of_kind("jet") != null and names.all(func(n: String) -> bool: return names.count(n) == 1))
	for s in Garage.cars():
		await _sizes(s)
	await _big()
	await _out_and_in()
	await _jet()
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)


## It stands on its four wheels, as high as its springs are long.
func _sizes(s: CarSpec) -> void:
	await g.use_car(s, s.paint)
	g.jump_to(g._safe)
	await g.ready_to_drive
	await _steps(360)
	var c := g.car
	var l := c.wheels.map(func(w: Tyre) -> float: return w.length)
	print("     %s: springs %s m, %.1f mm/s" % [s.name, l.map(func(x: float) -> String: return "%.3f" % x), c.linear_velocity.length() * 1000])
	_ok("%s stands on four wheels" % s.name, c.wheels.all(func(w: Tyre) -> bool: return w.contact and w.length > 0.005 and w.length <= s.travel)
			and c.linear_velocity.length() < 0.05 and c.global_basis.y.y > 0.97)
	_ok("%s: wheels and boxes as in its spec" % s.name, is_equal_approx(c.wheels[1].hub.x - c.wheels[0].hub.x, s.track)
			and is_equal_approx(c.wheels[2].hub.z - c.wheels[0].hub.z, s.wheelbase) and c.wheels[0].radius == s.radius and c._hull.shape.size == s.hull[0])


## Nothing of the compact car's size is left in the way of a bigger one: the sizes of the off-road car.
func _big() -> void:
	var s := CarSpec.rally()
	s.name = "Prova grande"
	s.wheelbase = 2.84
	s.track = 1.84
	s.radius = 0.49
	s.travel = 0.44
	s.hub = 0.754
	s.wheel_inertia = 5.0
	s.hull = [Vector3(1.5, 0.5, 4.1), Vector3(0, 0.95, 0)]
	s.cab = [Vector3(1.3, 0.7, 1.8), Vector3(0, 1.5, 0.2)]
	await _sizes(s)
	g.car.engine.shift_into(1, 0.0) if not g.car.engine.automatic else null
	g.car.gas = 1.0
	await _steps(360)
	_ok("the big one drives (%.1f m/s)" % g.car.speed, g.car.speed > 5.0)
	g.car.gas = 0.0
	g.car.brake = 1.0
	await _steps(600)
	g.car.brake = 0.0
	g.car.handbrake = 1.0


func _out_and_in() -> void:
	var s := CarSpec.sport()
	await g.use_car(s, Color.RED)
	g.jump_to(g._safe)
	await g.ready_to_drive
	await _steps(240)
	var stood := g.car.global_position
	_ok("out of the car", await g.step_out())
	_ok("on foot, the car is not seen", g.ride != null and g.ride.spec.kind == "foot" and not g.body.visible and g.hud.only_words)
	await _steps(120)
	var left: Parked = get_tree().get_first_node_in_group("enterable")
	_ok("the car stands where it was (%.3f m)" % left.global_position.distance_to(stood), left.global_position.distance_to(stood) < 0.05 and left.paint == Color.RED)
	var me := g.car.global_position
	print("     door %.2f m, height %.2f m" % [me.distance_to(left.door()), me.y - stood.y])
	_ok("beside the door, on the ground", me.distance_to(left.door()) < 0.4 and absf(g.car.linear_velocity.y) < 0.05 and g.car.global_basis.y.y > 0.999)
	if g.traffic.sim:                        # with --traffic=1
		_ok("the traffic sees both", _seen_by_traffic())
	# through the car one cannot walk
	if g.ride.get("legs") != null and g.ride.legs.get("walk") != null:
		g.ride.legs.walk = left.global_basis.x * 1.5
		await _steps(360)
		_ok("the car is in the way", (left.global_transform.affine_inverse() * g.car.global_position).x < -0.9)
		g.ride.legs.walk = -left.global_basis.x * 1.5
		await _steps(360)
		_ok("too far to get in", g.nearest_to_enter() == null)
		g.ride.legs.walk = Vector3.ZERO
	await g.step_in(left)
	await _steps(240)
	_ok("in the car again, at its place, red", g.ride == null and g.car.spec.name == s.name and g.body.visible and g._coat == Color.RED
			and g.car.global_position.distance_to(stood) < 0.15 and g.car.wheels.all(func(w: Tyre) -> bool: return w.contact))
	_ok("nothing is left standing", get_tree().get_nodes_in_group("enterable").is_empty())
	_ok("its weight and boxes too", is_equal_approx(g.car.mass, s.mass) and g.car.boxes().size() == 2 and not g.car.axis_lock_angular_x)
	g.car.linear_velocity = g.car.global_basis.z * -10.0
	await _steps(2)
	_ok("not out of a moving car", not await g.step_out() and g.ride == null)


func _seen_by_traffic() -> bool:
	g.traffic._tell(g.car.global_position, Vector3.ZERO, Vector3.FORWARD)
	return g.traffic.sim.body_places.size() == 2


## From foot into the jet and back: one ride takes the other's place.
func _jet() -> void:
	g.jump_to(g._safe)
	await g.ready_to_drive
	await _steps(120)
	await g.step_out()
	var j := Garage.of_kind("jet")
	await g.use_car(j, j.paint)
	await _steps(240)
	_ok("from foot into the jet", g.ride == g.jet and g.jet.on and g.jet.flight.on_wheels == 3 and g.car.boxes().size() == 3 and not g.car.axis_lock_angular_x)
	_ok("out of the jet", await g.step_out() and g.ride.spec.kind == "foot" and not g.jet.on)
	await g.use_car(CarSpec.compact(), Color.BLUE)
	await _steps(360)
	_ok("and a car from the menu", g.ride == null and g.body.visible and g.car.wheels.all(func(w: Tyre) -> bool: return w.contact))
