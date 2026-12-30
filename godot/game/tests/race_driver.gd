class_name RaceDriver
extends RefCounted
## Follows the line of a race, for tests: brakes for the bends it knows and goes round what stands on the road (the line of the AI
## roads crosses some traffic islands). No racing driver.

const STEP := 2.0

var wanted := 0.0
var _line: RaceLine
var _aside := 0.0                         # m to the right of the line, to go round something
var _want := 0.0
var _tick := 0
var _road := ""                          # the ground the car drives on, when it is on the line
var _other := false
var _still := 0                           # steps without moving
var _back := 0                            # steps left in reverse
var _blind := 0.0                         # does not look up to here (m)
var backs := 0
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


## A place of the scene on the road's surface, `side` metres right of the line; INF where there is no ground.
func _on_road(car: Car, i: int, side: float, y: float) -> Vector3:
	i = clampi(i, 0, _way.size() - 2)
	var way := (_way[i + 1] - _way[i]).normalized()
	var p := _way[i] + Vector2(way.y, -way.x) * side - Vector2(WorldOrigin.tile) * WorldOrigin.TILE_M
	var at := Vector3(p.x, y, -p.y)
	var hit := car.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(at + Vector3(0, 1.8, 0),
			at - Vector3(0, 4, 0), Car.GROUND, [car.get_rid()]))
	if hit.is_empty() or hit.normal.y < 0.8:
		return Vector3.INF
	# an island has another ground than the road
	var ground: String = car.ground_of.call(hit.collider, hit.position)
	_other = _other or not (ground.begins_with("ASPHALT") or ground == _road)
	return hit.position


## Whether the car can pass at `side` from point `i` on: level ground, and nothing at bumper height.
func _free(car: Car, i: int, side: float) -> bool:
	var space := car.get_world_3d().direct_space_state
	_other = false
	# the line itself is a road: only what stands on it counts, not its edges
	for edge: float in ([-0.6, 0.0, 0.6] if side == 0.0 else [-0.95, 0.0, 0.95]):
		var before := Vector3.INF
		var y := car.global_position.y + 0.3
		for k in range(1, 7 + int(absf(car.speed) * 0.9)):
			var p := _on_road(car, i + k, side + edge, y)
			if p == Vector3.INF or before != Vector3.INF and absf(p.y - before.y) > 0.75:
				if side == 0.0:
					break
				return false
			if before != Vector3.INF:
				var up := Vector3(0, 0.45, 0)
				if space.intersect_ray(PhysicsRayQueryParameters3D.create(before + up, p + up, Car.GROUND | Car.FIXED, [car.get_rid()])):
					return false
			if _other:
				return false
			before = p
			y = p.y
	return true


func _look(car: Car, i: int) -> void:
	for d: float in [0.0, 0.7, 1.4, 2.1, 2.8, 3.5]:
		for side: float in ([0.0] if d == 0.0 else ([d, -d] if _want >= 0.0 else [-d, d])):
			if _free(car, i, side):
				_want = side
				return


func drive(car: Car) -> void:
	var here := RaceLine.flat(car.global_position)
	var at := _line.follow(here)
	var i := clampi(int(at / STEP), 0, _way.size() - 1)
	_tick += 1
	if _back > 0:
		_back -= 1
		car.steer = 0.0
		car.gas = 0.0
		car.brake = 0.5 if _back > 60 else 0.0
		car.handbrake = 0.0
		return
	_still = _still + 1 if absf(car.speed) < 0.5 else 0
	if _still > 240:
		# something it ran into: back a little, and from there with open eyes
		_still = 0
		_back = 420 + 150 * mini(backs % 4, 3)
		backs += 1
		if backs % 5 > 1:
			# looking did not do: round it by feeling
			_want = [2.8, -2.8, 4.0, -4.0][(backs - 2) % 5 % 4]
			_blind = at + 15.0
	if absf(_aside) < 0.3 and _want == 0.0 and _tick % 60 == 0:
		_road = car.wheels[0].ground
	if _tick % 12 == 0 and at > _blind:
		_look(car, i)
	_aside = move_toward(_aside, _want, 0.03)
	var k := mini(i + 2 + int(absf(car.speed) * 0.32 / STEP + 0.5), _way.size() - 2)
	var way := (_way[k + 1] - _way[k]).normalized()
	var aim := _way[k] + Vector2(way.y, -way.x) * _aside - here
	var fwd := -car.global_basis.z
	# to the right, and ahead; the map's y goes north, the scene's z south
	var local := Vector2(aim.dot(Vector2(-fwd.z, -fwd.x)), aim.dot(Vector2(fwd.x, -fwd.z)))
	var curve := 2.0 * local.x / maxf(local.length_squared(), 1.0)
	var v := maxf(absf(car.speed), 1.0)
	var limit := minf(atan(Car.WHEELBASE * 11.0 / (v * v)) + 0.10, Car.MAX_STEER)
	car.steer = clampf(atan(curve * Car.WHEELBASE) / limit, -1, 1)
	var want := _fast[i] if absf(_want - _aside) < 0.4 else minf(_fast[i], 7.0)
	wanted = want
	car.gas = clampf((want - car.speed) * 0.6, 0, 1)
	car.brake = clampf((car.speed - want - 0.5) * 0.25, 0, 1) if car.speed > 2.0 else 0.0
	car.handbrake = 0.0
