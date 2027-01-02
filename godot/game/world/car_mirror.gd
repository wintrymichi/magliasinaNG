class_name CarMirror
extends ReflectionProbe
## What the car's paint and windows mirror: the houses, trees and hills round it, as a small picture to all sides. Without it they
## had only the sky, and the paint looked like plastic in a street. The engine draws one of the six sides a picture, and only again
## when the car has gone on: a standing car costs nothing. Only the car takes it (its own layer), nothing else is changed by it.

const LAYER := 1 << 18                   ## the player's car: not in its own mirror, and the only thing that uses it
const LITTLE := 1 << 17                  ## grass: nobody sees it in the paint
const EVERY := 0.4                       ## seconds between two looks, and at least so many metres
const STEP := 2.5
const HIGH := 1.3                        ## m above the road

var body: Node3D
var daylight: Daylight
var _in := 0.0
var _seen := 0


func _init(b: Node3D, d: Daylight) -> void:
	body = b
	daylight = d
	top_level = true
	size = Vector3(16, 8, 16)
	max_distance = 420.0
	update_mode = ReflectionProbe.UPDATE_ONCE
	ambient_mode = ReflectionProbe.AMBIENT_DISABLED
	cull_mask = 1                        # the map; not the car, the grass, smoke
	reflection_mask = LAYER
	mesh_lod_threshold = 6.0
	visible = false


func _ready() -> void:
	Graphics.changed.connect(func(k: String) -> void: if k == "paint_mirror": _apply())
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: global_position += d)
	_apply()


func _apply() -> void:
	visible = Graphics.get_option("paint_mirror") == 1
	RenderingServer.global_shader_parameter_set("car_mirror", 1.0 if visible else 0.0)
	_in = 0.0


## The things of the car, and what comes later onto it.
static func dress(car: Node3D) -> void:
	for n: VisualInstance3D in car.find_children("*", "VisualInstance3D", true, false):
		if n is GeometryInstance3D:
			n.layers = LAYER


func _process(dt: float) -> void:
	_in -= dt
	if not visible or _in > 0.0:
		return
	_in = EVERY
	var at := body.global_position + Vector3.UP * HIGH
	if at.distance_to(global_position) > STEP or daylight.changed_at != _seen:
		_seen = daylight.changed_at
		# the same place would not be drawn again
		global_position = at + Vector3(0, 0.001 * (_seen % 7), 0)
