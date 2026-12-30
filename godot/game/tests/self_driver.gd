class_name SelfDriver
extends RefCounted
## Follows the paved ground in front of the car, for tests: it looks for the asphalt with rays and has no map.

var top_speed := 14.0
var keep_right := 1.4
var _target := Vector3.ZERO
var _tick := 0
var _was := 0.0


func drive(car: Car, world: TicinoWorld) -> void:
	_tick += 1
	var xf := car.global_transform
	if _tick % 6 == 1:
		var space := car.get_world_3d().direct_space_state
		var look := 9.0 + absf(car.speed) * 0.55
		var fwd := Vector3(-xf.basis.z.x, 0, -xf.basis.z.z).normalized()
		var right := fwd.cross(Vector3.UP)
		var paved := []
		for i in range(-9, 10):
			var at := xf.origin + fwd * (look - absf(i) * 0.2) + right * float(i)
			var q := PhysicsRayQueryParameters3D.create(at + Vector3(0, 3.0, 0), at - Vector3(0, 6, 0), 1, [car.get_rid()])
			var hit := space.intersect_ray(q)
			paved.append(not hit.is_empty() and hit.normal.y > 0.8 and world.ground_name(hit.collider, hit.position) in ["ASPHALT", "ASPHALT_OLD"])
		# the paved stretch nearest to where the last one was
		var best := 99.0
		var mid := 0.0
		var a := -1
		for i in 20:
			var p: bool = i < 19 and paved[i]
			if p and a < 0:
				a = i
			elif not p and a >= 0:
				var lo := a - 9.0
				var hi := i - 10.0
				var c := minf((lo + hi) / 2 + keep_right, hi)
				if hi - lo >= 2.0 and absf(c - _was) < best:
					best = absf(c - _was)
					mid = c
				a = -1
		_was = mid * 0.5
		_target = fwd * look + right * mid
	var local := _target * xf.basis
	var curve := 2.0 * local.x / maxf(local.length_squared(), 1.0)
	car.steer = clampf(atan(curve * Car.WHEELBASE) / 0.35, -1, 1)
	var want := minf(top_speed, sqrt(3.5 / maxf(absf(curve), 0.004)))
	car.gas = clampf((want - car.speed) * 0.5, 0, 0.8)
	car.brake = clampf((car.speed - want - 1.0) * 0.2, 0, 0.7)
