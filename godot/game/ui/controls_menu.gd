class_name ControlsMenu
extends CanvasLayer
## The pause menu: the places to drive from, the controls and how to change them, the credits' map version.

signal jump(place: Dictionary)

var _panel := PanelContainer.new()
var _spawns := VBoxContainer.new()
var _rows := {}                 # action -> Button
var _waiting := ""              # the action that waits for a key
var _hint := Label.new()
var _version := Label.new()


func _ready() -> void:
	layer = 10
	visible = false
	var shade := ColorRect.new()
	shade.color = Color(0, 0, 0, 0.45)
	shade.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(shade)
	var mid := CenterContainer.new()
	mid.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(mid)
	mid.add_child(_panel)
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(0.09, 0.10, 0.12, 0.94)
	bg.set_corner_radius_all(8)
	_panel.add_theme_stylebox_override("panel", bg)
	var margin := MarginContainer.new()
	for m in ["left", "right", "top", "bottom"]:
		margin.add_theme_constant_override("margin_" + m, 24)
	_panel.add_child(margin)
	var cols := HBoxContainer.new()
	cols.add_theme_constant_override("separation", 40)
	margin.add_child(cols)

	var left := VBoxContainer.new()
	left.custom_minimum_size.x = 300
	cols.add_child(left)
	left.add_child(_title("Ticino Drive"))
	var go := Button.new()
	go.text = "Continua"
	go.pressed.connect(toggle)
	left.add_child(go)
	left.add_child(_title("Parti da", 18))
	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_spawns.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(_spawns)
	left.add_child(scroll)
	_version.add_theme_font_size_override("font_size", 13)
	left.add_child(_version)
	var quit := Button.new()
	quit.text = "Esci"
	quit.pressed.connect(func() -> void: get_tree().quit())
	left.add_child(quit)

	var right := VBoxContainer.new()
	cols.add_child(right)
	right.add_child(_title("Comandi"))
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 24)
	right.add_child(grid)
	for a: String in Controls.ACTIONS:
		var l := Label.new()
		l.text = Controls.ACTIONS[a][0]
		grid.add_child(l)
		var b := Button.new()
		b.custom_minimum_size.x = 330
		b.pressed.connect(_wait.bind(a))
		grid.add_child(b)
		_rows[a] = b
	_hint.text = "Clicca un comando e premi il nuovo tasto, pulsante o asse."
	right.add_child(_hint)
	var reset := Button.new()
	reset.text = "Rimetti i comandi di partenza"
	reset.pressed.connect(func() -> void: Controls.restore_defaults())
	right.add_child(reset)
	Controls.changed.connect(_show)
	_show()


static func _title(text: String, size := 26) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	return l


func set_spawns(list: Array[Dictionary]) -> void:
	for c in _spawns.get_children():
		c.queue_free()
	for s in list:
		var b := Button.new()
		b.text = pretty(s.name)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.pressed.connect(func() -> void:
			toggle()
			jump.emit(s))
		_spawns.add_child(b)
	_version.text = "Versione della mappa: " + ", ".join(_versions())


func _versions() -> PackedStringArray:
	var out := PackedStringArray()
	for m: Dictionary in (get_parent() as Game).world.index.zones.values():
		if not str(m.map_version) in out:
			out.append(str(m.map_version))
	return out


## "ti_0_0_spawn_magliaso_paese" -> "Magliaso paese"
static func pretty(n: String) -> String:
	for mark in ["_spawn_", "spot_"]:
		if mark in n:
			n = n.get_slice(mark, 1)
	return n.replace("_", " ").capitalize()


func toggle() -> void:
	visible = not visible
	_waiting = ""
	_show()


func _show() -> void:
	for a: String in _rows:
		_rows[a].text = "  /  ".join(Controls.codes(a).map(Controls.label))


func _wait(action: String) -> void:
	_show()
	_waiting = action
	_rows[action].text = "Premi un tasto... (Esc annulla)"
	_rows[action].release_focus()


func _input(e: InputEvent) -> void:
	if not visible or _waiting == "":
		return
	var take: bool = (e is InputEventKey and e.pressed and not e.echo) or (e is InputEventJoypadButton and e.pressed) \
			or (e is InputEventJoypadMotion and absf(e.axis_value) > 0.6)
	if not take:
		return
	get_viewport().set_input_as_handled()
	var a := _waiting
	_waiting = ""
	if e is InputEventKey and e.physical_keycode == KEY_ESCAPE and a != "menu":
		_show()
		return
	var lost := Controls.rebind(a, e)
	_hint.text = "Quel comando era di \"%s\", che ora non ce l'ha più." % lost if lost else "Salvato."
