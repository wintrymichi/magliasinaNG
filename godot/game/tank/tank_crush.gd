class_name TankCrush
extends Node
## Cars of the traffic under the tank: it does not push them along, it climbs them, and what its tracks have been over is flat.
## A car that is met stops where it is; its body becomes a low block that only the tank's wheels feel (TankMover.CRUSHED).

const HIGHEST := 2.2                     ## m: vans, lorries and buses are pushed
const LIES := 0.42                       ## m, how high the flat ones are
const STEPS := 9                         ## places along a car that are looked at
const SLOW := 0.35                       ## m/s: a tank that only leans on a car does not climb it

var tank: Tank
var flat := {}                           ## TrafficBodies.Wreck -> [from, to] along the car that is flat (m)
var crushed := 0


func _init(t: Tank) -> void:
	tank = t


func tick() -> void:
	var car := tank.game.car
	var bodies := tank.game.traffic.bodies
	for w: TrafficBodies.Wreck in flat.keys():
		if not w in bodies.wrecks:
			flat.erase(w)
	for w: TrafficBodies.Wreck in bodies.wrecks:
		var k: Dictionary = TrafficKinds.ALL[w.agent.kind]
		if k.high > HIGHEST or not is_instance_valid(w.body):
			continue
		var x := w.body.global_transform
		var o := car.global_position - x.origin
		if absf(o.y) > 2.2 or o.length_squared() > 60.0:
			continue
		if not flat.has(w):
			var v := car.linear_velocity * Vector3(1, 0, 1)
			# turning on the spot its corners are fast enough as well
			if v.length() + absf(car.angular_velocity.y) * 2.5 < SLOW:
				continue
			if not TrafficSim.touch(o, -car.global_basis.z, car.half.z + 0.06, car.half.x + 0.06, -x.basis.z, k.long / 2.0, k.wide / 2.0):
				continue
			_stop(w, k, x)
		_press(w, k, x)


func _stop(w: TrafficBodies.Wreck, k: Dictionary, x: Transform3D) -> void:
	flat[w] = [INF, -INF]
	crushed += 1
	w.crushed = true
	w.pushed = 99.0                          # it does not drive on
	w.body.add_collision_exception_with(tank.game.car)
	w.body.freeze_mode = RigidBody3D.FREEZE_MODE_STATIC
	w.body.set_deferred("freeze", true)
	for c in w.body.get_children():
		if c is CollisionShape3D:
			c.set_deferred("disabled", true)
	var cs := CollisionShape3D.new()
	cs.shape = BoxShape3D.new()
	cs.shape.size = Vector3(k.wide, LIES, k.long - 0.2)
	cs.position = Vector3(0, LIES / 2.0, 0)
	w.body.add_child.call_deferred(cs)
	w.body.collision_layer = Car.LOOSE | TankMover.CRUSHED
	var at := x.origin + Vector3.UP * 0.8
	tank.game.destruction.sound_at("metal", at, 1.3)
	tank.sound.crunch(at)


## What of the car is under the tank now.
func _press(w: TrafficBodies.Wreck, k: Dictionary, x: Transform3D) -> void:
	var inv := tank.game.car.global_transform.affine_inverse()
	var half := tank.game.car.half
	var z: Array = flat[w]
	var was := [z[0], z[1]]
	for i in STEPS:
		var p := (i / (STEPS - 1.0) - 0.5) * (k.long as float)
		var q := inv * (x * Vector3(0, 0.5, p))
		if absf(q.x) < half.x and absf(q.z) < half.z - 0.35:
			z[0] = minf(z[0], p)
			z[1] = maxf(z[1], p)
	if z != was:
		if was[0] == INF:
			tank.sound.glass(x * Vector3(0, 1.0, 0))
		w.flat = Vector2(z[0], z[1])
		tank.game.traffic.bodies.bend(w)


func clear() -> void:
	flat.clear()
