class_name RaceLine
extends RefCounted
## The road of a race, seen from above, and where on it something is. Metres from the corner of tile 0_0, y to the north.

var points := PackedVector2Array()
var s := PackedFloat32Array()             ## metres driven up to each point
var length := 0.0
var off := 0.0                            ## metres from the road, at the last follow()
var _at := 0                              # the piece where the car was last
var _was := 0.0                           # and the metres driven there
var _heights: Array


func _init(race: Dictionary) -> void:
	for i in range(0, race.line.size(), 2):
		points.append(Vector2(race.line[i], race.line[i + 1]))
	s.append(0.0)
	for i in range(1, points.size()):
		s.append(s[-1] + points[i].distance_to(points[i - 1]))
	length = race.gates[-1].s
	_heights = race.heights


## A place of the scene on the map.
static func flat(p: Vector3) -> Vector2:
	return Vector2(WorldOrigin.tile) * WorldOrigin.TILE_M + Vector2(p.x, -p.z)


func reset(at := 0.0) -> void:
	_at = clampi(s.bsearch(at) - 1, 0, points.size() - 2)
	_was = at


## Metres driven up to `p`; only the road near where it was last is looked at, because hairpins lie close together.
func follow(p: Vector2) -> float:
	var best := INF
	var out := 0.0
	var i := _at
	while i > 0 and s[i] > _was - 60.0:
		i -= 1
	while i < points.size() - 1 and s[i] < _was + 80.0:
		var near := Geometry2D.get_closest_point_to_segment(p, points[i], points[i + 1])
		var d := near.distance_to(p)
		if d < best:
			best = d
			_at = i
			out = s[i] + near.distance_to(points[i])
		i += 1
	off = best
	_was = out
	return out


func point(at: float) -> Vector2:
	var i := clampi(s.bsearch(at) - 1, 0, points.size() - 2)
	return points[i].lerp(points[i + 1], clampf((at - s[i]) / maxf(s[i + 1] - s[i], 0.001), 0.0, 1.0))


func height(at: float) -> float:
	var x := clampf(at / length, 0.0, 1.0) * (_heights.size() - 1)
	var i := mini(int(x), _heights.size() - 2)
	return lerpf(_heights[i], _heights[i + 1], x - i)
