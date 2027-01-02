class_name RacePage
extends HBoxContainer
## The menu's page of the hill climbs: the list, and beside it the chosen one with its road, medals and best times.

signal chosen(race: Dictionary)
signal gave_up

var _trial: TimeTrial
var _index: ZoneIndex
var _list := VBoxContainer.new()
var _buttons := {}                        # race id -> Button
var _shown := {}
var _name := UiTheme.label("", 32, 820, UiTheme.PAPER, 78)
var _text := UiTheme.label("", 17, 500, UiTheme.MUTED)
var _map := RaceDraw.new(RaceDraw.MAP, Vector2(290, 290))
var _climb := RaceDraw.new(RaceDraw.CLIMB, Vector2(200, 92))
var _numbers := UiTheme.label("", 17, 600)
var _medals := HBoxContainer.new()
var _times := GridContainer.new()
var _go := Button.new()
var _stop := Button.new()
var _ghost := CheckButton.new()
var _hook: Callable


func _init(hook: Callable) -> void:
	_hook = hook
	add_theme_constant_override("separation", 30)
	var s := ScrollContainer.new()
	s.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	s.follow_focus = true
	s.custom_minimum_size.x = 400
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_list.add_theme_constant_override("separation", 6)
	s.add_child(_list)
	add_child(s)
	var v := VBoxContainer.new()
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	v.add_theme_constant_override("separation", 11)
	add_child(v)
	for l: Label in [_name, _text]:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	v.add_child(_name)
	v.add_child(_text)
	var road := HBoxContainer.new()
	road.add_theme_constant_override("separation", 18)
	v.add_child(road)
	road.add_child(_map)
	var side := VBoxContainer.new()
	side.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	side.add_theme_constant_override("separation", 12)
	road.add_child(side)
	side.add_child(_numbers)
	side.add_child(_climb)
	_medals.add_theme_constant_override("separation", 14)
	side.add_child(_medals)
	_times.columns = 4
	_times.add_theme_constant_override("h_separation", 22)
	_times.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(_times)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 14)
	v.add_child(row)
	_go.theme_type_variation = "Primary"
	_go.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_go.pressed.connect(func() -> void: chosen.emit(_shown))
	row.add_child(_go)
	_stop.text = "Abbandona"
	_stop.pressed.connect(func() -> void: gave_up.emit())
	row.add_child(_stop)
	_ghost.text = "Fantasma"
	_ghost.tooltip_text = "Il tuo giro migliore corre con te"
	_ghost.toggled.connect(func(on: bool) -> void:
		if _trial and _trial.book.show_ghost != on:
			_trial.book.set_ghost(on))
	row.add_child(_ghost)
	for b: BaseButton in [_go, _stop, _ghost]:
		_hook.call(b)
	visibility_changed.connect(func() -> void:
		if is_visible_in_tree() and _trial:
			_fill())


func set_up(trial: TimeTrial, index: ZoneIndex) -> void:
	_trial = trial
	_index = index
	_ghost.set_pressed_no_signal(trial.book.show_ghost)


func _fill() -> void:
	if _buttons.is_empty():
		_make_list()
	for r: Dictionary in _trial.book.races:
		var runs := _trial.book.best(r.id)
		var l: Label = _buttons[r.id].get_meta("under")
		if not _buttons[r.id].disabled:
			l.text = "%.1f km, %d m di salita" % [r.length / 1000.0, r.climb]
			if runs:
				l.text += "   " + RaceBook.clock(runs[0].t)
			l.add_theme_color_override("font_color", RaceBook.MEDAL_COLOURS[RaceBook.medal(r, runs[0].t) if runs else ""].darkened(0.45))
	if _trial.race:
		_show(_trial.race)
	elif _shown:
		_show(_shown)


func _make_list() -> void:
	for kind: String in RaceBook.KINDS:
		_list.add_child(UiTheme.label(RaceBook.KINDS[kind], 15, 700, UiTheme.MUTED))
		var of_kind := _trial.book.races.filter(func(r: Dictionary) -> bool: return r.kind == kind)
		# what cannot be driven yet stands at the end
		for there: bool in [true, false]:
			for r: Dictionary in of_kind:
				if _trial.book.playable(r, _index) == there:
					_add(r, there)


func _add(r: Dictionary, there: bool) -> void:
	var b := Button.new()
	b.toggle_mode = true
	b.custom_minimum_size.y = 62
	b.disabled = not there
	b.focus_mode = Control.FOCUS_ALL if there else Control.FOCUS_NONE
	var v := VBoxContainer.new()
	v.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 9)
	v.offset_left = 16
	v.add_theme_constant_override("separation", -1)
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.add_child(v)
	var n := UiTheme.label(_short(r.name), 18, 650, UiTheme.PAPER if there else UiTheme.MUTED)
	n.clip_text = true
	v.add_child(n)
	var l := UiTheme.label("Zona della mappa non installata", 15, 500, UiTheme.MUTED)
	v.add_child(l)
	b.set_meta("under", l)
	b.pressed.connect(_show.bind(r))
	b.focus_entered.connect(_show.bind(r))
	_hook.call(b)
	_list.add_child(b)
	_buttons[r.id] = b
	if there and _shown.is_empty():
		_shown = r


static func _short(n: String) -> String:
	return n.trim_prefix("Cronoscalata ").trim_prefix("della ").trim_prefix("Prova speciale rally ")


func _show(r: Dictionary) -> void:
	_shown = r
	for id: String in _buttons:
		_buttons[id].set_pressed_no_signal(id == r.id)
	_name.text = r.name
	_text.text = r.text
	var l := RaceLine.new(r)
	_map.show_race(r, l)
	_climb.show_race(r, l)
	_numbers.text = "%.1f km, da %d a %d m\n%d curve, %d tornanti" % [r.length / 1000.0, r.from, r.to, r.bends.size(),
			r.bends.filter(func(b: Array) -> bool: return absf(b[2]) > 115.0).size()]
	if r.laps > 1:
		_numbers.text += ", %d giri" % r.laps
	for c in _medals.get_children() + _times.get_children():
		c.queue_free()
	for m: String in RaceBook.MEDALS:
		_medals.add_child(UiTheme.label("%s %s" % [RaceBook.MEDAL_NAMES[m], RaceBook.clock(r[m], 0)], 15, 700, RaceBook.MEDAL_COLOURS[m].darkened(0.45)))
	var runs := _trial.book.best(r.id)
	if runs.is_empty():
		_times.add_child(UiTheme.label("Nessun tempo ancora.", 17, 500, UiTheme.MUTED))
	for i in runs.size():
		var t: Dictionary = runs[i]
		var hue: Color = RaceBook.MEDAL_COLOURS[RaceBook.medal(r, t.t)]
		for s: String in ["%d." % (i + 1), RaceBook.clock(t.t), t.car, _day(t.day)]:
			_times.add_child(UiTheme.label(s, 17, 600, hue.darkened(0.45) if s.contains(":") else UiTheme.PAPER))
	var mine := _trial.active() and _trial.race == r
	_go.text = "Ricomincia" if mine else "Corri"
	_stop.visible = _trial.active()


static func _day(iso: String) -> String:
	var d := iso.split("-")
	return "%s.%s.%s" % [d[2], d[1], d[0]] if d.size() == 3 else iso
