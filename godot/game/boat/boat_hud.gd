class_name BoatHud
extends CanvasLayer
## Speed in km/h and knots, and the gas lever, at the place of the car's numbers.

var boat: Boat
var _speed := Label.new()
var _knots := Label.new()
var _lever := Control.new()


func _init(b: Boat) -> void:
	boat = b
	layer = 0


func _ready() -> void:
	var box := VBoxContainer.new()
	box.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT, Control.PRESET_MODE_MINSIZE, 28)
	box.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	box.grow_vertical = Control.GROW_DIRECTION_BEGIN
	add_child(box)
	Hud._style(_speed, 54)
	Hud._style(_knots, 24)
	_lever.custom_minimum_size = Vector2(230, 12)
	_lever.draw.connect(_draw_lever)
	for c: Control in [_speed, _knots, _lever]:
		box.add_child(c)
	_speed.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_knots.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT


func update() -> void:
	var p := boat.physics
	_speed.text = "%d km/h" % roundi(absf(p.speed) * 3.6)
	_knots.text = "%d nodi%s" % [roundi(absf(p.speed) * 1.94384), ", indietro" if p.lever < -0.05 else ""]
	_lever.queue_redraw()


## The bar shows the revs, the mark where the lever stands.
func _draw_lever() -> void:
	var p := boat.physics
	var s := _lever.size
	_lever.draw_rect(Rect2(0, 2, s.x, 8), Color(0, 0, 0, 0.45))
	_lever.draw_rect(Rect2(0, 2, s.x * clampf(p.revs, 0.0, 1.0), 8), Color(0.93, 0.94, 0.92))
	_lever.draw_rect(Rect2(s.x * absf(p.lever) - 1.5, 0, 3, 12), Color(1.0, 0.62, 0.2) if p.lever >= 0.0 else Color(0.45, 0.75, 1.0))
