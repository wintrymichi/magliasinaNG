class_name Hud
extends CanvasLayer
## Speed, gear, revs, map version and a line of diagnostics (F3).

var _speed := Label.new()
var _gear := Label.new()
var _rpm := ProgressBar.new()
var _msg := Label.new()
var _diag := Label.new()
var _left := 0.0


func _ready() -> void:
	var box := VBoxContainer.new()
	box.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT, Control.PRESET_MODE_MINSIZE, 28)
	box.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	box.grow_vertical = Control.GROW_DIRECTION_BEGIN
	add_child(box)
	_style(_speed, 54)
	_style(_gear, 24)
	_speed.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_gear.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_rpm.max_value = 7000.0
	_rpm.show_percentage = false
	_rpm.custom_minimum_size = Vector2(230, 8)
	for c: Control in [_speed, _gear, _rpm]:
		box.add_child(c)
	_style(_msg, 24)
	_msg.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP, Control.PRESET_MODE_MINSIZE, 40)
	_msg.grow_horizontal = Control.GROW_DIRECTION_BOTH
	add_child(_msg)
	_style(_diag, 15)
	_diag.position = Vector2(16, 12)
	_diag.visible = Game.option("diag") != ""
	add_child(_diag)


static func _style(l: Label, size: int) -> void:
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.7))
	l.add_theme_constant_override("outline_size", size / 6 + 2)


func message(text: String) -> void:
	_msg.text = text
	_left = 4.0


func update(car: Car, world: TicinoWorld) -> void:
	_speed.text = "%d km/h" % roundi(absf(car.speed) * 3.6)
	var g := car.engine.gear
	_gear.text = ("R" if g < 0 else ("N" if g == 0 else str(g))) + (" auto" if car.engine.automatic else " man")
	_rpm.max_value = car.spec.limit
	_rpm.value = car.engine.rpm
	_left -= get_process_delta_time()
	if _left < 0.0:
		_msg.text = ""
	if _diag.visible:
		_diag.text = "%d fps  %d disegni  %.2f M triangoli\ntile %s  origine %s  spostamenti %d\nin memoria %d, in coda %d, aggiunta peggiore %.1f ms (%s)\nfondo %s" % [
			Engine.get_frames_per_second(), Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
			Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1e6,
			WorldOrigin.tile_at(car.global_position), WorldOrigin.tile, WorldOrigin.shifts, world.loaded.size(),
			world._queue.size() + world.index.far.queue.size() + world._running, world.stats.worst_add_ms, world.stats.worst_kind,
			", ".join(car.wheels.map(func(w: Tyre) -> String: return w.ground if w.contact else "-"))]


func _unhandled_key_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and e.physical_keycode == KEY_F3:
		_diag.visible = not _diag.visible
