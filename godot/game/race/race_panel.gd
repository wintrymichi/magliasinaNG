class_name RacePanel
extends CanvasLayer
## What a race shows over the driving: clock, split and gap, the climb with the car on it, the next bend, the start lights
## and the result.

signal retry
signal leave

const GOOD := Color("7ee08a")
const BAD := Color("ff8f6b")

var _root := Control.new()
var _name := UiTheme.label("", 18, 650, UiTheme.MUTED)
var _clock := UiTheme.label("0:00.0", 50, 750)
var _gap := UiTheme.label("", 24, 700)
var _gate := UiTheme.label("", 17, 550, UiTheme.MUTED)
var _climb := RaceDraw.new(RaceDraw.CLIMB, Vector2(350, 92))
var _where := UiTheme.label("", 16, 550, UiTheme.MUTED)
var _flash := UiTheme.label("", 30, 750)
var _bend := Bend.new()
var _lamps := Lamps.new()
var _result := PanelContainer.new()
var _game: Game
var _again := Button.new()
var _left := 0.0
var _low: PanelContainer                 # the climb, above the minimap


## Three red lights, then green.
class Lamps extends Control:
	var on := 0
	var green := false

	func _init() -> void:
		custom_minimum_size = Vector2(290, 104)

	func _draw() -> void:
		draw_style_box(UiTheme.box(Color("15181b"), Vector2.ZERO, 14), Rect2(Vector2.ZERO, size))
		for i in 3:
			var c := Vector2(size.x * (i + 0.5) / 3.0, size.y / 2.0)
			var lit := green or i < on
			var hue := Color("35e06a") if green else Color("ff2d1f")
			draw_circle(c, 35.0, Color("0b0c0e"), true, -1.0, true)
			if lit:
				draw_circle(c, 41.0, Color(hue, 0.25), true, -1.0, true)
			draw_circle(c, 30.0, hue if lit else hue.darkened(0.82), true, -1.0, true)


## The next bend as an arrow: which way, how tight, how far.
class Bend extends Control:
	var turn := 0.0                        # degrees, + to the right
	var radius := 0.0
	var dist := 0.0

	func _init() -> void:
		custom_minimum_size = Vector2(150, 118)

	func _draw() -> void:
		if turn == 0.0:
			return
		var tight := UiTheme.ORANGE if radius < 14.0 or absf(turn) > 115.0 else (Color("e0a92e") if radius < 32.0 else UiTheme.BLUE)
		draw_style_box(UiTheme.box(Color(UiTheme.INK, 0.78), Vector2.ZERO, 8), Rect2(Vector2.ZERO, size))
		draw_style_box(UiTheme.box(tight, Vector2.ZERO, 8), Rect2(0, 0, size.x, 82))
		# up, round the bend, and on: the shape of the road
		var a := deg_to_rad(clampf(absf(turn), 20.0, 180.0))
		var r := 15.0
		var pts := PackedVector2Array([Vector2(0, 26), Vector2(0, 0)])
		for i in range(1, 13):
			var b := a * i / 12.0
			pts.append(Vector2(r - r * cos(b), -r * sin(b)))
		var way := Vector2(sin(a), -cos(a))
		var tip := pts[-1] + way * 19.0
		pts.append(tip)
		var box := Rect2(pts[0], Vector2.ZERO)
		for p in pts:
			box = box.expand(p)
		var side := signf(turn)
		var to := func(p: Vector2) -> Vector2:
			var d := p - box.get_center()
			return Vector2(size.x / 2.0 + d.x * side, 41.0 + d.y)
		var shown := PackedVector2Array()
		for p in pts:
			shown.append(to.call(p))
		draw_polyline(shown, UiTheme.PAPER, 8.0, true)
		var across := way.orthogonal() * 12.0
		draw_colored_polygon(PackedVector2Array([to.call(tip + way * 15.0), to.call(tip + across), to.call(tip - across)]), UiTheme.PAPER)
		var f := UiTheme.font(700)
		var t := "%d m" % (roundi(dist / 10.0) * 10) if dist > 8.0 else "ora"
		draw_string(f, Vector2(0, 107), t, HORIZONTAL_ALIGNMENT_CENTER, size.x, 21, UiTheme.PAPER)


func _init() -> void:
	layer = 5
	visible = false


func _ready() -> void:
	_root.theme = UiTheme.make()
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)
	var card := _card(Control.PRESET_TOP_LEFT)
	card.custom_minimum_size.x = 390
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 0)
	card.add_child(v)
	_name.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	for c: Control in [_name, _clock, _gate]:
		v.add_child(c)
	_gap.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT)
	var low := _card(Control.PRESET_BOTTOM_LEFT)
	_low = low
	var w := VBoxContainer.new()
	low.add_child(w)
	w.add_child(_climb)
	w.add_child(_where)
	var gap_card := HBoxContainer.new()
	v.add_child(gap_card)
	gap_card.add_child(_gap)
	_middle(_flash, 214)
	_middle(_bend, 84)
	_middle(_lamps, 40)
	_flash.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	for l: Label in [_flash]:
		l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.7))
		l.add_theme_constant_override("outline_size", 8)
	_result.add_theme_stylebox_override("panel", UiTheme.box(Color(UiTheme.PANEL, 0.94), Vector2(40, 30), 8))
	_result.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	_result.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_result.grow_vertical = Control.GROW_DIRECTION_BOTH
	_root.add_child(_result)


func _card(where: Control.LayoutPreset) -> PanelContainer:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", UiTheme.box(Color(UiTheme.INK, 0.72), Vector2(20, 13), 8))
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(p)
	p.set_anchors_and_offsets_preset(where, Control.PRESET_MODE_MINSIZE, 28)
	if where == Control.PRESET_BOTTOM_LEFT:
		p.grow_vertical = Control.GROW_DIRECTION_BEGIN
	return p


func _middle(c: Control, y: float) -> void:
	_root.add_child(c)
	c.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	c.grow_horizontal = Control.GROW_DIRECTION_BOTH
	c.position.y = y


func begin(t: TimeTrial) -> void:
	visible = true
	_name.text = t.race.name
	_clock.text = "0:00.0"
	_gap.text = ""
	_flash.text = ""
	_climb.show_race(t.race, t.line)
	_gate.text = "Da battere: %s" % RaceBook.clock(t.best.t) if t.best else "Oro sotto %s" % RaceBook.clock(t.race.gold, 0)
	_where.text = "%.1f km, %d m di salita" % [t.race.length / 1000.0, t.race.climb]
	_close_result()
	_lamps.visible = true
	_bend.visible = false
	lights(9.0)


## The result has buttons, so the pointer must be there.
func wants_mouse() -> bool:
	return visible and _result.visible


func end() -> void:
	visible = false
	_close_result()
	if not get_viewport().gui_get_focus_owner() == null and _result.is_ancestor_of(get_viewport().gui_get_focus_owner()):
		get_viewport().gui_release_focus()


## The pointer was there for the buttons; the drive takes the mouse again.
func _close_result() -> void:
	if _result.visible:
		_result.visible = false
		if _game and not _game.menu.visible:
			Settings.hide_mouse()


## `left` seconds to the green light.
func lights(left: float) -> void:
	_lamps.on = clampi(4 - ceili(left), 0, 3)
	_lamps.green = left <= 0.0
	_lamps.queue_redraw()
	if left <= 0.0:
		var t := create_tween()
		t.tween_interval(1.1)
		t.tween_callback(func() -> void: _lamps.visible = false)


## Something of this height stands in the corner at the bottom left.
func make_room(px: float) -> void:
	_low.offset_bottom = -28.0 - px
	_low.offset_top = _low.offset_bottom - _low.get_combined_minimum_size().y


func flash(text: String, colour := UiTheme.PAPER) -> void:
	_flash.text = text
	_flash.add_theme_color_override("font_color", colour.lightened(0.35) if colour == UiTheme.ORANGE else colour)
	_left = 2.6


func split(i: int, all: int, t: float, gap: float) -> void:
	_gate.text = "Intermedio %d di %d: %s" % [i, all, RaceBook.clock(t)]
	if is_nan(gap):
		flash(RaceBook.clock(t))
	else:
		flash(RaceBook.gap(gap), GOOD if gap <= 0.0 else BAD)


func update(t: TimeTrial, dt: float) -> void:
	_root.visible = not (t.game.menu.visible or t.game.free.on)
	_left -= dt
	if _left < 0.0:
		_flash.text = ""
	if t.state != TimeTrial.RUN:
		return
	_clock.text = RaceBook.clock(t.total(), 1)
	var g := t.gap_now()
	_gap.visible = not is_nan(g)
	if _gap.visible:
		_gap.text = RaceBook.gap(g, 1) + " sul fantasma"
		_gap.add_theme_color_override("font_color", GOOD if g <= 0.0 else BAD)
	_climb.mark(clampf(t.driven, 0.0, t.line.length), t.ghost.tape.driven_at(t.total()) if t.ghost else -1.0)
	_where.text = "%.1f di %.1f km, quota %d m" % [maxf(t.driven, 0.0) / 1000.0, t.line.length / 1000.0, roundi(t.line.height(t.driven))]
	_next_bend(t)


func _next_bend(t: TimeTrial) -> void:
	# told as early as a driver needs it at this speed
	var ahead := clampf(absf(t.game.car.speed) * 5.0, 60.0, 200.0)
	var found := []
	for b: Array in t.race.bends:
		if b[0] + b[1] * 0.4 > t.driven:
			found = b
			break
	var there: bool = not found.is_empty() and found[0] - t.driven < ahead and not _lamps.visible
	_bend.visible = there and _flash.text == ""
	if there:
		_bend.turn = found[2]
		_bend.radius = found[3]
		_bend.dist = maxf(found[0] - t.driven, 0.0)
		_bend.queue_redraw()


# ---------------------------------------------------------------- the result
func result(t: TimeTrial, run: Dictionary, rank: int) -> void:
	_game = t.game
	_bend.visible = false
	_flash.text = ""
	_clock.text = RaceBook.clock(run.t)
	for c in _result.get_children():
		c.queue_free()
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	_result.add_child(v)
	v.add_child(UiTheme.label(t.race.name, 24, 650, UiTheme.MUTED))
	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 26)
	v.add_child(top)
	top.add_child(UiTheme.label(RaceBook.clock(run.t, 3), 66, 800))
	var medal := RaceBook.medal(t.race, run.t)
	if medal != "":
		top.add_child(badge(medal))
	var said := "Primo tempo su questa strada."
	if t.best:
		var d: float = run.t - t.best.t
		said = "Nuovo record, %s s sul tuo tempo di prima." % RaceBook.gap(d) if rank == 0 else "%s s dal tuo record di %s." % [
				RaceBook.gap(d), RaceBook.clock(t.best.t)]
	v.add_child(UiTheme.label(said, 20, 550, GOOD if rank == 0 else UiTheme.PAPER))
	for m: String in ["bronze", "silver", "gold"]:
		if run.t > t.race[m]:
			v.add_child(UiTheme.label("Per la medaglia successiva (%s) serve %s." % [RaceBook.MEDAL_NAMES[m].to_lower(),
					RaceBook.clock(t.race[m], 0)], 18, 500, UiTheme.MUTED))
			break
	var facts := "%s, punta %d km/h, media %d km/h" % [run.car, run.top, roundi(t.race.length / run.t * 3.6)]
	if run.penalty > 0.0:
		facts += ", %d s di penalità" % run.penalty
	v.add_child(UiTheme.label(facts, 18, 500, UiTheme.MUTED))
	v.add_child(_splits(t, run))
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	v.add_child(row)
	_again = Button.new()
	_again.text = "Riprova"
	_again.theme_type_variation = "Primary"
	_again.pressed.connect(func() -> void: retry.emit())
	var go := Button.new()
	go.text = "Continua a guidare"
	go.pressed.connect(func() -> void: leave.emit())
	for b: Button in [_again, go]:
		b.pressed.connect(func() -> void: Sound.ui("click"))
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(b)
	_result.visible = true
	_result.reset_size()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	# not at once: the key that braked must not choose
	get_tree().create_timer(0.6).timeout.connect(func() -> void:
		if _result.visible and is_instance_valid(_again) and not t.game.menu.visible:
			_again.grab_focus())


## At most six parts of the road, against the best run before.
func _splits(t: TimeTrial, run: Dictionary) -> Control:
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 46)
	grid.add_theme_constant_override("v_separation", 3)
	for h: String in ["Dopo", "Tempo", "Sul record di prima" if t.best else ""]:
		grid.add_child(UiTheme.label(h, 15, 650, UiTheme.MUTED))
	var n: int = t.race.gates.size() - 1
	var rows := mini(6, n)
	var old: Array = t.best.get("splits", [])
	for k in rows:
		var i := roundi(n * (k + 1.0) / rows)
		grid.add_child(UiTheme.label("%.1f km" % (t.race.gates[i].s / 1000.0)))
		grid.add_child(UiTheme.label(RaceBook.clock(run.splits[i])))
		var d: float = run.splits[i] - old[i] if i < old.size() else NAN
		grid.add_child(UiTheme.label("" if is_nan(d) else RaceBook.gap(d), 18, 650, GOOD if d <= 0.0 else BAD))
	return grid


static func badge(medal: String) -> Control:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", UiTheme.box(RaceBook.MEDAL_COLOURS[medal], Vector2(16, 6), 20))
	p.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	p.add_child(UiTheme.label(RaceBook.MEDAL_NAMES[medal], 20, 800, UiTheme.INK))
	return p
