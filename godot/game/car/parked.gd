class_name Parked
extends AnimatableBody3D
## A vehicle that the player left. It stands there, can be run into, and can be got into again (group "enterable").

var spec: CarSpec
var paint := Color.WHITE
var player := RID()                      ## the game's moving body, which is no wall for its own door


## `boxes`: [size, place] of what collides. `model`: what is seen.
func _init(s: CarSpec, c: Color, boxes: Array, model: Node3D) -> void:
	spec = s
	paint = c
	sync_to_physics = false
	collision_layer = Car.FIXED
	collision_mask = 0
	for b: Array in boxes:
		var cs := CollisionShape3D.new()
		if b[0] is Shape3D:
			cs.shape = b[0]
		else:
			cs.shape = BoxShape3D.new()
			cs.shape.size = b[0]
		cs.position = b[1]
		add_child(cs)
	if model:
		add_child(model)
	add_to_group("enterable")


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: global_position += d)


## Where one stands to get in: beside the driver's door, in the scene. With a wall there, on the other side.
func door() -> Vector3:
	var left := _beside(-1.0)
	return left if _free(left) or not _free(_beside(1.0)) else _beside(1.0)


func _beside(side: float) -> Vector3:
	return global_transform * Vector3(side * (spec.hull[0].x / 2.0 + 0.55), 0.1, 0.1)


## Is there room for a person, and nothing between?
func _free(at: Vector3) -> bool:
	if not is_inside_tree():
		return true
	var space := get_world_3d().direct_space_state
	var up := Vector3(0, 0.95, 0)
	var q := PhysicsRayQueryParameters3D.create(global_position + up, at + up, Car.GROUND | Car.FIXED, [get_rid(), player])
	q.hit_from_inside = true
	if space.intersect_ray(q):
		return false
	var s := PhysicsShapeQueryParameters3D.new()
	s.shape = SphereShape3D.new()
	s.shape.radius = 0.28
	s.transform.origin = at + up
	s.collision_mask = Car.GROUND | Car.FIXED
	s.exclude = [get_rid(), player]
	return space.intersect_shape(s, 1).is_empty()
