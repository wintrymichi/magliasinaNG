class_name CarsPage
extends VBoxContainer
## The page "Auto" of the menu: a card for each vehicle of Garage.specs() and a row of colours. The car itself is the preview:
## it stands in the place behind the menu, so it shows whatever body it has, and the camera goes round it.

signal chosen(spec: CarSpec, paint: Color)

## The first choice is always the car's own colour.
const PAINTS := [["Rosso", Color(0.55, 0.045, 0.04)], ["Arancione", Color(0.80, 0.22, 0.02)], ["Giallo", Color(0.82, 0.55, 0.03)],
		["Verde", Color(0.03, 0.20, 0.09)], ["Azzurro", Color(0.10, 0.36, 0.62)], ["Blu", Color(0.03, 0.10, 0.30)],
		["Bianco", Color(0.82, 0.83, 0.82)], ["Grigio", Color(0.26, 0.28, 0.30)], ["Nero", Color(0.015, 0.015, 0.018)]]

var spec: CarSpec
var paint := Color.WHITE
var _cards := {}                 # name of the car -> Button
var _colours := HBoxContainer.new()
var _about := UiTheme.label("", 17, 500, UiTheme.MUTED)
var _paint_name := UiTheme.label("", 17, 500, UiTheme.MUTED)
var _hook: Callable


## `hook` is called with every button (the menu's sounds).
func _init(hook: Callable) -> void:
	_hook = hook
	add_theme_constant_override("separation", 14)
	var cards := GridContainer.new()
	cards.columns = 4
	cards.add_theme_constant_override("h_separation", 12)
	cards.add_theme_constant_override("v_separation", 12)
	add_child(cards)
	for s: CarSpec in Garage.specs():
		if s.kind == "foot":                 # one gets there by getting out
			continue
		var b := _card(s)
		cards.add_child(b)
		_cards[s.name] = b
	_about.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(_about)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 14)
	row.add_child(UiTheme.label("Colore"))
	_colours.add_theme_constant_override("separation", 8)
	row.add_child(_colours)
	row.add_child(_paint_name)
	add_child(row)


func _card(s: CarSpec) -> Button:
	var b := Button.new()
	b.toggle_mode = true
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.custom_minimum_size.y = 128
	for state: String in ["pressed", "hover_pressed"]:
		b.add_theme_stylebox_override(state, UiTheme.box(UiTheme.BLUE))
	var v := VBoxContainer.new()
	v.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 14)
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_theme_constant_override("separation", 3)
	b.add_child(v)
	v.add_child(UiTheme.label(s.name, 23, 750))
	v.add_child(UiTheme.label(drive(s), 17, 650))
	v.add_child(UiTheme.label(s.facts if s.facts else "%d CV, %d kg, %d marce" % [roundi(power(s)), roundi(s.mass), s.gears.size()], 16))
	b.pressed.connect(func() -> void: _pick(s, s.paint if s.name != spec.name else paint))
	_hook.call(b)
	return b


## Horsepower: the most that the curve gives.
static func power(s: CarSpec) -> float:
	var best := 0.0
	for i in range(1, s.curve.size()):
		for k in 9:
			var p := s.curve[i - 1].lerp(s.curve[i], k / 8.0)
			best = maxf(best, p.x * p.y)
	return best * TAU / 60.0 / 735.5


static func drive(s: CarSpec) -> String:
	if s.sub:
		return s.sub
	if s.front_drive >= 0.99:
		return "Trazione anteriore"
	return "Trazione posteriore" if s.front_drive <= 0.01 else "Trazione integrale"


static func about(s: CarSpec) -> String:
	var own: Variant = s.get("about")
	if own is String and own != "":
		return own
	if s.front_drive >= 0.99:
		return "Facile e prevedibile: se esageri in curva, allarga."
	if s.front_drive <= 0.01:
		return "Spinge da dietro: se dai gas troppo presto parte la coda. È la più adatta ai traversi."
	return "Spinge con quattro ruote: aggrappa su ghiaia e strade di montagna."


## Shows the car in use; tells nobody.
func show_car(s: CarSpec, c: Color) -> void:
	spec = s
	paint = c
	for n: String in _cards:
		_cards[n].set_pressed_no_signal(n == s.name)
	_about.text = about(s)
	(_colours.get_parent() as Control).visible = s.kind != "jet"      # the jet has its own paint only
	for b in _colours.get_children():
		_colours.remove_child(b)
		b.queue_free()
	var all := [["Di serie", s.paint]]
	for p: Array in PAINTS:
		if not (p[1] as Color).is_equal_approx(s.paint):
			all.append(p)
	for p: Array in all:
		_colours.add_child(_swatch(p[0], p[1]))
	_mark()


func _swatch(title: String, c: Color) -> Button:
	var b := Button.new()
	b.custom_minimum_size = Vector2(46, 46)
	b.tooltip_text = title
	b.set_meta("paint", c)
	b.set_meta("title", title)
	b.pressed.connect(func() -> void: _pick(spec, c))
	_hook.call(b)
	return b


func _mark() -> void:
	_paint_name.text = ""
	for b: Button in _colours.get_children():
		var c: Color = b.get_meta("paint")
		var on := c.is_equal_approx(paint)
		if on:
			_paint_name.text = b.get_meta("title")
		for state: String in ["normal", "hover", "pressed"]:
			var s := UiTheme.box(c.lerp(c.linear_to_srgb(), 0.4),   # as bright as it looks in the sun
					 Vector2.ZERO, 23)
			s.border_color = Color.WHITE if on else Color(1, 1, 1, 0.55 if state == "hover" else 0.25)
			s.set_border_width_all(4 if on else 2)
			b.add_theme_stylebox_override(state, s)


func _pick(s: CarSpec, c: Color) -> void:
	if s.name != spec.name:
		show_car(s, c)
	else:
		paint = c
		_mark()
	chosen.emit(s, c)
