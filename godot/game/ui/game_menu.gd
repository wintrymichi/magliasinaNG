class_name GameMenu
extends CanvasLayer
## The menu, at the start (over the car, with the camera going round it) and in a pause: places, controls, volumes,
## picture, credits. Works with mouse, keyboard and gamepad.
##
## Pages fill themselves from autoloads, when there are: Sound (VOLUMES, get_volume, set_volume, ui) and Graphics
## (OPTIONS, get_option, set_option, the same shape as Settings). Driving is a third one of that shape: gearbox and assists.

signal jump(place: Dictionary)
signal closed
signal race_chosen(race: Dictionary)
signal race_left
signal car_chosen(spec: CarSpec, paint: Color)
signal map_asked                         ## the game says where the car is, then calls open_map

const KEYS_IT := {"Up": "Freccia su", "Down": "Freccia giù", "Left": "Freccia sinistra", "Right": "Freccia destra",
	"Space": "Spazio", "Escape": "Esc", "Enter": "Invio", "Shift": "Maiusc", "Backspace": "Cancella"}

var at_start := false            ## the menu at the start: there is no drive to go back to
var races := RacePage.new(_hook)
var _root := Control.new()
var _go := Button.new()
var _entries := {}               # page -> Button
var _pages := {}                 # page -> Control
var _page := ""
var _frame := PanelContainer.new()
var _version := UiTheme.label("", 14, 500, UiTheme.MUTED)
var _search := LineEdit.new()
var _spawns := GridContainer.new()
var _none := UiTheme.label("Nessun luogo con questo nome.", 17, 500, UiTheme.MUTED)
var _rows := {}                  # action -> [keyboard Button, gamepad Button]
var _waiting := ""               # the action that waits for a key
var _hint := UiTheme.label("", 16, 500, UiTheme.MUTED)
var cars := CarsPage.new(_hook)
var map := MapPage.new()
var _only_map := false           # it was opened while driving: back means back to the drive
var _turned := 0.0               # how far the player turned the view of the car, not taken yet


func _init() -> void:
	layer = 10
	visible = false


func _ready() -> void:
	_pad_navigation()
	_root.theme = UiTheme.make()
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_root)
	var all := HBoxContainer.new()
	all.set_anchors_preset(Control.PRESET_FULL_RECT)
	all.add_theme_constant_override("separation", 0)
	_root.add_child(all)

	var column := PanelContainer.new()
	column.add_theme_stylebox_override("panel", UiTheme.box(UiTheme.PANEL, Vector2(30, 34), 0))
	column.custom_minimum_size.x = 400
	all.add_child(column)
	var left := VBoxContainer.new()
	left.add_theme_constant_override("separation", 6)
	column.add_child(left)
	var logo := TextureRect.new()
	logo.texture = preload("res://ui/brand/logo_sign.png")
	logo.expand_mode = TextureRect.EXPAND_FIT_WIDTH_PROPORTIONAL
	logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT
	logo.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	logo.custom_minimum_size = Vector2(340, 78)
	left.add_child(logo)
	var gap := Control.new()
	gap.custom_minimum_size.y = 34
	left.add_child(gap)
	_go.theme_type_variation = "Primary"
	_go.alignment = HORIZONTAL_ALIGNMENT_LEFT
	_go.pressed.connect(close)
	left.add_child(_go)
	_hook(_go)

	_frame.add_theme_stylebox_override("panel", UiTheme.box(UiTheme.PANEL, Vector2(36, 30), 6))
	_frame.visible = false
	var around := UiTheme.margins(34)
	around.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	around.mouse_filter = Control.MOUSE_FILTER_PASS
	around.gui_input.connect(_drag)
	around.add_child(_frame)
	all.add_child(around)

	var to_map := Button.new()
	to_map.text = "Mappa"
	to_map.theme_type_variation = "Entry"
	to_map.alignment = HORIZONTAL_ALIGNMENT_LEFT
	to_map.pressed.connect(func() -> void: map_asked.emit())
	left.add_child(to_map)
	_hook(to_map)
	_add_page(left, "places", "Luoghi", _places_page())
	_add_page(left, "races", "Cronoscalate", races)
	races.chosen.connect(func(r: Dictionary) -> void:
		close()
		race_chosen.emit(r))
	races.gave_up.connect(func() -> void:
		close()
		race_left.emit())
	cars.chosen.connect(func(s: CarSpec, c: Color) -> void: car_chosen.emit(s, c))
	_add_page(left, "cars", "Auto", cars)
	if has_node("/root/Driving"):
		_add_page(left, "driving", "Cambio e aiuti", _driving_page())
	_add_page(left, "controls", "Comandi", _controls_page())
	if has_node("/root/Sound"):
		_add_page(left, "sound", "Audio", _sound_page(get_node("/root/Sound")))
	_add_page(left, "picture", "Video", _picture_page())
	_add_page(left, "credits", "Crediti", _credits_page())
	var quit := Button.new()
	quit.text = "Esci"
	quit.theme_type_variation = "Entry"
	quit.alignment = HORIZONTAL_ALIGNMENT_LEFT
	quit.pressed.connect(func() -> void: get_tree().quit())
	left.add_child(quit)
	_hook(quit)
	_version.size_flags_vertical = Control.SIZE_EXPAND | Control.SIZE_SHRINK_END
	_version.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	left.add_child(_version)
	Controls.changed.connect(_show_keys)
	_show_keys()
	add_child(map)
	map.go.connect(func(place: Dictionary) -> void:
		_root.visible = true
		close()
		jump.emit(place))
	map.left.connect(func() -> void:
		_root.visible = true
		if _only_map:
			close()
		else:
			to_map.grab_focus())


## The map over the whole screen, out of the menu or while driving.
func open_map() -> void:
	_only_map = not visible
	if _only_map:
		at_start = false
		_show_page("")
		visible = true
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_root.visible = false
	map.open()



## Godot's own actions of the interface have the stick and the cross; the button to choose is not in all versions.
func _pad_navigation() -> void:
	for e: InputEvent in InputMap.action_get_events("ui_accept"):
		if e is InputEventJoypadButton:
			return
	var a := InputEventJoypadButton.new()
	a.button_index = JOY_BUTTON_A
	a.device = -1
	InputMap.action_add_event("ui_accept", a)


func _hook(b: BaseButton) -> void:
	b.pressed.connect(_sound.bind("click"))
	b.mouse_entered.connect(_sound.bind("hover"))
	b.focus_entered.connect(_sound.bind("hover"))


func _sound(what: String) -> void:
	if visible and has_node("/root/Sound"):
		get_node("/root/Sound").call("ui", what)


# ---------------------------------------------------------------- open and close
func open(start := false) -> void:
	at_start = start
	_go.text = "Parti" if start else "Continua"
	_show_page("")
	visible = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_go.grab_focus()


func close() -> void:
	_waiting = ""
	map.close()
	_root.visible = true
	visible = false
	at_start = false
	Settings.hide_mouse()
	closed.emit()


## One step back: from a page to the entries, from the entries to the drive.
func back() -> void:
	_sound("back")
	if _page != "":
		var from: Button = _entries[_page]
		_show_page("")
		from.grab_focus()
	elif not at_start:
		close()


func _add_page(column: Control, key: String, title: String, page: Control) -> void:
	var b := Button.new()
	b.text = title
	b.theme_type_variation = "Entry"
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.toggle_mode = true
	b.pressed.connect(func() -> void: _show_page("" if _page == key else key))
	column.add_child(b)
	_hook(b)
	_entries[key] = b
	var body := VBoxContainer.new()
	body.add_theme_constant_override("separation", 16)
	body.add_child(UiTheme.label(title, 32, 750))
	page.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_child(page)
	body.visible = false
	_frame.add_child(body)
	_pages[key] = body


func _show_page(key: String) -> void:
	_waiting = ""
	_show_keys()
	_page = key
	_frame.visible = key != ""
	# the car stays in sight over its page
	_frame.size_flags_vertical = Control.SIZE_SHRINK_END if key == "cars" else Control.SIZE_EXPAND_FILL
	for k: String in _pages:
		_pages[k].visible = k == key
		_entries[k].set_pressed_no_signal(k == key)
	if key == "places":
		_search.text = ""
		_filter("")


static func _scroll(inside: Control) -> ScrollContainer:
	var s := ScrollContainer.new()
	s.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	s.follow_focus = true
	inside.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	s.add_child(inside)
	return s


# ---------------------------------------------------------------- the car
func shows_car() -> bool:
	return visible and _page == "cars"


func _drag(e: InputEvent) -> void:
	if e is InputEventMouseMotion and e.button_mask & MOUSE_BUTTON_MASK_LEFT:
		_turned -= e.relative.x * 0.008


## What the player turned the view since the last call, with the mouse or the right stick (radians).
func take_turn(dt: float) -> float:
	var t := _turned
	_turned = 0.0
	for pad in Input.get_connected_joypads():
		var x := Input.get_joy_axis(pad, JOY_AXIS_RIGHT_X)
		if absf(x) > 0.2:
			t -= x * dt * 2.0
	return t


# ---------------------------------------------------------------- gearbox and assists
func _driving_page() -> Control:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	var driving := get_node("/root/Driving")
	var all: Dictionary = driving.get("OPTIONS")
	for k: String in all:
		var grid := _pairs()
		_options(grid, driving, [k])
		grid.get_child(0).custom_minimum_size.x = 260
		v.add_child(grid)
		if all[k].size() > 3:
			var l := UiTheme.label(all[k][3], 15, 500, UiTheme.MUTED)
			l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			v.add_child(l)
		var gap := Control.new()
		gap.custom_minimum_size.y = 8
		v.add_child(gap)
	return _scroll(v)


# ---------------------------------------------------------------- places
func _places_page() -> Control:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 16)
	_search.placeholder_text = "Cerca un luogo"
	_search.clear_button_enabled = true
	_search.text_changed.connect(_filter)
	_search.text_submitted.connect(func(_t: String) -> void:
		for b: Button in _spawns.get_children():
			if b.visible:
				b.pressed.emit()
				return)
	v.add_child(_search)
	_none.visible = false
	v.add_child(_none)
	_spawns.columns = 3
	_spawns.add_theme_constant_override("h_separation", 10)
	_spawns.add_theme_constant_override("v_separation", 10)
	var s := _scroll(_spawns)
	s.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(s)
	return v


func set_spawns(list: Array[Dictionary], map_version: String) -> void:
	for c in _spawns.get_children():
		_spawns.remove_child(c)
		c.queue_free()
	var sorted := list.duplicate()
	sorted.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return pretty(a.name) < pretty(b.name))
	for s: Dictionary in sorted:
		var b := Button.new()
		b.text = pretty(s.name)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.clip_text = true
		b.tooltip_text = b.text
		b.pressed.connect(func() -> void:
			close()
			jump.emit(s))
		_hook(b)
		_spawns.add_child(b)
	_version.text = "Gioco %s\nMappa %s" % [ProjectSettings.get_setting("application/config/version"), map_version]


func _filter(text: String) -> void:
	var want := _bare(text)
	var any := false
	for b: Button in _spawns.get_children():
		b.visible = want == "" or want in _bare(b.text)
		any = any or b.visible
	_none.visible = not any


static func _bare(s: String) -> String:
	s = s.to_lower().strip_edges()
	for p: String in ["àa", "èe", "ée", "ìi", "òo", "ùu", "'  ", "- "]:
		s = s.replace(p[0], p[1])
	return s


## "ti_0_0_spawn_magliaso_paese" -> "Magliaso Paese"
static func pretty(n: String) -> String:
	if "_" not in n:                     # a name as it is, chosen on the map
		return n
	for mark: String in ["_spawn_", "spot_"]:
		if mark in n:
			n = n.get_slice(mark, 1)
	return n.replace("_", " ").capitalize()


# ---------------------------------------------------------------- controls
func _controls_page() -> Control:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 14)
	v.add_child(_hint)
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 14)
	grid.add_theme_constant_override("v_separation", 7)
	for t: String in ["Comando", "Tastiera", "Gamepad o volante"]:
		grid.add_child(UiTheme.label(t, 15, 650, UiTheme.MUTED))
	# the places of the H lever come last, few need them
	var lever := func(a: String) -> bool: return a.begins_with("gear_")
	var all := Controls.ACTIONS.keys()
	for a: String in all.filter(func(k: String) -> bool: return not lever.call(k)) + all.filter(lever):
		var l := UiTheme.label(Controls.ACTIONS[a][0])
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		grid.add_child(l)
		_rows[a] = []
		for i in 2:
			var b := Button.new()
			b.custom_minimum_size.x = 270
			b.clip_text = true
			b.pressed.connect(_wait.bind(a, i))
			_hook(b)
			grid.add_child(b)
			_rows[a].append(b)
	var s := _scroll(grid)
	s.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(s)
	var look := _pairs()
	look.columns = 4
	look.add_theme_constant_override("h_separation", 14)
	_options(look, Settings, Settings.LOOK)
	v.add_child(look)
	var reset := Button.new()
	reset.text = "Rimetti i comandi di partenza"
	reset.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	reset.pressed.connect(func() -> void: Controls.restore_defaults())
	_hook(reset)
	var rumble := CheckButton.new()
	rumble.text = "Vibrazione del gamepad"
	rumble.button_pressed = Rumble.enabled
	rumble.toggled.connect(func(on: bool) -> void: Rumble.set_enabled(on))
	_hook(rumble)
	var foot := HBoxContainer.new()
	foot.add_theme_constant_override("separation", 30)
	foot.add_child(reset)
	foot.add_child(rumble)
	v.add_child(foot)
	return v


static func key_name(code: String) -> String:
	var l: String = Controls.label(code)
	return KEYS_IT.get(l, l)


func _show_keys() -> void:
	for a: String in _rows:
		var by := [PackedStringArray(), PackedStringArray()]
		for c: String in Controls.codes(a):
			by[0 if c.begins_with("k:") else 1].append(key_name(c))
		for i in 2:
			_rows[a][i].text = "  o  ".join(by[i]) if by[i] else "Nessuno"
	if _waiting == "":
		_hint.text = "Scegli un comando, poi premi il nuovo tasto, pulsante o asse."


func _wait(action: String, column := 0) -> void:
	_waiting = ""
	_show_keys()
	_waiting = action
	_rows[action][column].text = "Premi ora (Esc annulla)"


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
		_show_keys()
		return
	var lost := Controls.rebind(a, e)
	_hint.text = "Quel comando era di \"%s\", che ora non ce l'ha più." % lost if lost else "Salvato."


func _unhandled_input(e: InputEvent) -> void:
	if not visible or map.visible:
		return
	if e.is_action_pressed("menu") or e.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		back()


# ---------------------------------------------------------------- volumes, picture, credits
func _sound_page(sound: Node) -> Control:
	var grid := _pairs()
	var names: Dictionary = sound.get("VOLUMES")
	for k: String in names:
		grid.add_child(UiTheme.label(names[k]))
		var s := HSlider.new()
		s.max_value = 1.0
		s.step = 0.05
		s.value = sound.call("get_volume", k)
		s.custom_minimum_size = Vector2(320, 34)
		s.value_changed.connect(func(v: float) -> void: sound.call("set_volume", k, v))
		grid.add_child(s)
	return _scroll(grid)


func _picture_page() -> Control:
	var grid := _pairs()
	_options(grid, Settings, Settings.OPTIONS.keys().filter(func(k: String) -> bool: return k not in Settings.LOOK))
	if has_node("/root/Graphics"):
		_options(grid, get_node("/root/Graphics"))
	return _scroll(grid)


static func _pairs() -> GridContainer:
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 40)
	grid.add_theme_constant_override("v_separation", 12)
	return grid


## A row for each entry of `from`.OPTIONS, or for those of `keys`: key -> [Italian name, names of the choices, ...].
func _options(grid: Control, from: Node, keys := []) -> void:
	var all: Dictionary = from.get("OPTIONS")
	for k: String in (keys if keys else all.keys()):
		grid.add_child(UiTheme.label(all[k][0]))
		var o := OptionButton.new()
		for c: String in all[k][1]:
			o.add_item(c)
		o.selected = from.call("get_option", k)
		o.custom_minimum_size.x = 280
		o.item_selected.connect(func(i: int) -> void: from.call("set_option", k, i))
		# it can change elsewhere (F11)
		o.visibility_changed.connect(func() -> void: o.selected = from.call("get_option", k))
		if from.has_signal("changed"):                 # one choice can change others (the quality levels)
			from.connect("changed", func(_k: String) -> void: o.selected = from.call("get_option", k))
		_hook(o)
		grid.add_child(o)


func _credits_page() -> Control:
	var t := RichTextLabel.new()
	t.bbcode_enabled = true
	t.focus_mode = Control.FOCUS_ALL
	t.selection_enabled = true
	t.add_theme_font_override("normal_font", UiTheme.font(450))
	t.add_theme_font_override("bold_font", UiTheme.font(700))
	t.add_theme_font_size_override("normal_font_size", 17)
	t.add_theme_font_size_override("bold_font_size", 17)
	t.add_theme_color_override("default_color", UiTheme.PAPER)
	# long: put together only when it is read
	t.visibility_changed.connect(func() -> void:
		if t.is_visible_in_tree() and t.text == "":
			t.text = CreditsText.full())
	return t
