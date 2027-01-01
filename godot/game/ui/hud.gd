class_name Hud
extends CanvasLayer
## Speed, gear, revs, map version and a line of diagnostics (F3).

var _speed := Label.new()
var _gear := Label.new()
var _rpm := ProgressBar.new()
var _aids := {}                          # name -> Label
var _msg := Label.new()
var _diag := Label.new()
var _left := 0.0
var _box := VBoxContainer.new()
var only_words := false:                 ## in the jet, which has its own numbers
	set(on):
		only_words = on
		_box.visible = not on


var high_beam := false                   ## is the high beam on


func _ready() -> void:
	var box := _box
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
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_END
	row.add_theme_constant_override("separation", 12)
	for k: String in ["ABB", "DRIFT", "ABS", "TC", "ESC"]:
		_aids[k] = Label.new()
		_aids[k].text = k
		_style(_aids[k], 16)
		row.add_child(_aids[k])
	box.add_child(row)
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
	_gear.text = ("R" if g < 0 else ("N" if g == 0 else str(g))) + (" auto" if car.engine.automatic else "")
	if car.engine.stalled:
		_gear.text = "Motore spento, premi la frizione"
	# near the limit the bar says that it is time for the next gear
	_rpm.modulate = Color(1.0, 0.35, 0.25) if car.engine.rpm > car.spec.limit * 0.93 and not car.engine.automatic else Color.WHITE
	_aid("DRIFT", car.drift, true)
	_aids.ABB.visible = high_beam
	_aids.ABB.modulate = Color(0.35, 0.60, 1.0)        # blue as in every car
	_aid("ABS", car.abs_aid, car.abs_on)
	_aid("TC", car.traction_aid and not car.drift, car.tc_on)
	_aid("ESC", car.stability_aid and not car.drift, car.esc != 0.0)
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


## An aid that is switched off is not there; one that works now is lit.
func _aid(key: String, on: bool, works: bool) -> void:
	_aids[key].visible = on
	_aids[key].modulate = Color(1.0, 0.75, 0.2) if works else Color(1, 1, 1, 0.75)


func _unhandled_key_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and e.physical_keycode == KEY_F3:
		_diag.visible = not _diag.visible
