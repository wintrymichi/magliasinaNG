class_name RaceDriver
extends RefCounted
## Follows the line of a race, for tests: brakes for the bends it knows. No racing driver.

const STEP := 2.0

var wanted := 0.0
var _line: RaceLine
var _way := PackedVector2Array()          # the line, smooth: its points are whole metres
var _fast := PackedFloat32Array()         # m/s at each point


func _init(line: RaceLine, top: float, grip: float) -> void:
	_line = line
	var n := int(line.s[-1] / STEP)
	for i in n:
		var p := Vector2.ZERO
		for k in range(-3, 4):
			p += line.point(clampf((i + k) * STEP, 0.0, line.s[-1])) / 7.0
		_way.append(p)
	for i in n:
		var a := _way[maxi(i - 2, 0)]
		var b := _way[i]
		var c := _way[mini(i + 2, n - 1)]
		var turn := absf((b - a).angle_to(c - b)) if a != b and b != c else 0.0
		var r := b.distance_to(a) / maxf(turn, 0.001)
		_fast.append(minf(top, sqrt(grip * r)) if a != b else top)
	for i in range(n - 2, -1, -1):
		_fast[i] = minf(_fast[i], sqrt(_fast[i + 1] * _fast[i + 1] + 2.0 * grip * 0.7 * STEP))


func drive(car: Car) -> void:
	var here := RaceLine.flat(car.global_position)
	var at := _line.follow(here)
	var i := clampi(int(at / STEP), 0, _way.size() - 1)
	var aim := _way[mini(i + 2 + int(absf(car.speed) * 0.32 / STEP + 0.5), _way.size() - 1)] - here
	var fwd := -car.global_basis.z
	# to the right, and ahead; the map's y goes north, the scene's z south
	var local := Vector2(aim.dot(Vector2(-fwd.z, -fwd.x)), aim.dot(Vector2(fwd.x, -fwd.z)))
	var curve := 2.0 * local.x / maxf(local.length_squared(), 1.0)
	var v := maxf(absf(car.speed), 1.0)
	var limit := minf(atan(Car.WHEELBASE * 11.0 / (v * v)) + 0.10, Car.MAX_STEER)
	car.steer = clampf(atan(curve * Car.WHEELBASE) / limit, -1, 1)
	var want := _fast[i]
	wanted = want
	car.gas = clampf((want - car.speed) * 0.6, 0, 1)
	car.brake = clampf((car.speed - want - 0.5) * 0.25, 0, 1) if car.speed > 2.0 else 0.0
	car.handbrake = 0.0
