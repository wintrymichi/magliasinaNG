class_name CarLinks
extends Node3D
## What the suspension moves on an open car: arms, rods, shafts and dampers that hang between two points. The model has
## them as nodes `link_*`, drawn on the right side, with the two ends as extras (godot/cars/fuoristrada.py, Links):
##   a, b: the ends at rest, in the car's axes    wa, wb: how much of the wheel's way up and down each end goes along
##   ref: the link's own z axis stays near it    turn: the end b sits on the upright and steers with it
##   keep: "" the link stretches, "a" or "b": it stays whole and keeps to that end    rear: on which axle

class Link:
	var node: Node3D
	var wheel: int
	var a: Vector3
	var b: Vector3
	var wa: float
	var wb: float
	var ref: Vector3
	var turn: bool
	var keep: String
	var long: float

var _links: Array[Link] = []
var _rest := 0.0                       ## the hub's height at rest


## Takes the links out of a model; null when it has none. `rest`: the height of the hub at which the links were drawn.
static func of(model: Node3D, rest: float) -> CarLinks:
	var found := model.get_children().filter(func(n: Node) -> bool: return String(n.name).begins_with("link_"))
	if found.is_empty():
		return null
	var out := CarLinks.new()
	out.name = "Links"
	out._rest = rest
	var left := Node3D.new()
	left.scale = Vector3(-1, 1, 1)
	var right := Node3D.new()
	out.add_child(left)
	out.add_child(right)
	for n: Node3D in found:
		var x: Dictionary = n.get_meta("extras", {})
		model.remove_child(n)
		n.owner = null
		for side in 2:
			var l := Link.new()
			l.node = n if side == 1 else n.duplicate()
			l.wheel = side + 2 * int(x.rear)
			l.a = _v(x.a)
			l.b = _v(x.b)
			l.wa = x.wa
			l.wb = x.wb
			l.ref = _v(x.ref)
			l.turn = int(x.turn) == 1
			l.keep = x.keep
			l.long = l.a.distance_to(l.b)
			(right if side == 1 else left).add_child(l.node)
			out._links.append(l)
	return out


static func _v(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


## `wheels`: the four nodes of CarBody, where the suspension has them now.
func pose(wheels: Array[Node3D]) -> void:
	for l in _links:
		var w := wheels[l.wheel]
		var up := w.position.y - _rest
		var a := l.a + Vector3(0, up * l.wa, 0)
		var b := l.b + Vector3(0, up * l.wb, 0)
		if l.turn:
			var hub := Vector3(absf(w.position.x), w.position.y, w.position.z)
			b = hub + (b - hub).rotated(Vector3.UP, w.rotation.y * (1.0 if l.wheel % 2 == 1 else -1.0))
		var x := b - a
		var far := x.length()
		x /= far
		var z := (l.ref - x * l.ref.dot(x)).normalized()
		var s := far / l.long if l.keep == "" else 1.0
		l.node.transform = Transform3D(Basis(x * s, z.cross(x), z), a if l.keep != "b" else b - x * l.long)
