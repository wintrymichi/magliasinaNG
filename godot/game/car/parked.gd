class_name Parked
extends AnimatableBody3D
## A vehicle that the player left. It stands there, can be run into, and can be got into again (group "enterable").

var spec: CarSpec
var paint := Color.WHITE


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


## Where one stands to get in: beside the driver's door, in the scene.
func door() -> Vector3:
	return global_transform * Vector3(-spec.hull[0].x / 2.0 - 0.55, 0.1, 0.1)
