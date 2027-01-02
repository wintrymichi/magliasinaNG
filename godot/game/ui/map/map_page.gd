class_name MapPage
extends Control
## The map of Ticino over the whole screen, a sheet of the national map: move it, zoom from the whole canton down to the house numbers, look
## for a street and a number, and go there. It lives in the menu's layer (GameMenu.open_map), so the drive waits as it does for the menu.

signal go(place: Dictionary)             ## for Game.jump_to
signal left                              ## closed without going anywhere

const MARGIN := 46.0                     ## the sheet's white border, with the coordinates
const NEAREST := 0.35                    ## metres a pixel
const FARTHEST := 115.0
const PLATES := 0.85                     ## below this the houses have their numbers
const NAMES := 1.7                       ## and below this the streets their names
const REACH := 6000.0                    ## m from a click to a road
const CLICK := 6.0                       ## px the mouse may move and it is still a click

var mid := Vector2(7000, 4000)           ## map metres in the middle of the screen
var m := 6.0                             ## metres a pixel
var index: ZoneIndex                     ## which tiles can be driven on
var you := Vector2.INF                   ## the car
var you_turn := 0.0
var picked := {}                         ## what was chosen: place (for jump_to), at (the road), goal (the house or the click), title, sub
var _want_mid := mid
var _want_m := m
var _map := TicinoMap.one()
var _view := Control.new()               # the map itself, cut off at the neat line
var _over := Control.new()               # marks and letters on it
var _search := LineEdit.new()
var _list := VBoxContainer.new()
var _box := VBoxContainer.new()
var _post := Signpost.new()
var _hint := MapStyle.label("", 15, 500, MapStyle.SOFT)
var _pressed := Vector2.INF              # where the button went down
var _dragged := false
var _pad := false                        # the gamepad was used last: a cross in the middle aims
var _holds := {}                         # trigger axes that were pressed when the map opened
var _had_3d := true
var _finds: Array[Dictionary] = []


## What can be chosen: a yellow signpost of the hiking paths, its point to the right, with the name and how far it is from the car.
class Signpost extends Button:
	var title := ""
	var sub := ""

	func _init() -> void:
		flat = true
		focus_mode = Control.FOCUS_ALL
		for s: String in ["normal", "hover", "pressed", "focus"]:
			add_theme_stylebox_override(s, StyleBoxEmpty.new())
		mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND

	func show_this(new_title: String, new_sub: String) -> void:
		title = new_title
		sub = new_sub
		var w := maxf(UiTheme.font(750, 82).get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, 23).x,
				UiTheme.font(500, 88).get_string_size(sub, HORIZONTAL_ALIGNMENT_LEFT, -1, 15).x)
		custom_minimum_size = Vector2(clampf(w, 150.0, 520.0) + 18.0 + 112.0, 62.0)
		size = custom_minimum_size
		queue_redraw()

	func _draw() -> void:
		var tip := 26.0
		var on := is_hovered() or has_focus()
		var p := PackedVector2Array([Vector2.ZERO, Vector2(size.x - tip, 0), Vector2(size.x, size.y / 2.0), Vector2(size.x - tip, size.y), Vector2(0, size.y)])
		draw_colored_polygon(p, MapStyle.SIGN.lightened(0.25) if on else MapStyle.SIGN)
		p.append(p[0])
		draw_polyline(p, MapStyle.INK, 3.0 if on else 1.5, true)
		var room := size.x - 18.0 - 104.0
		draw_string(UiTheme.font(750, 82), Vector2(16, 29), title, HORIZONTAL_ALIGNMENT_LEFT, room, 23, MapStyle.INK)
		draw_string(UiTheme.font(500, 88), Vector2(16, 50), sub, HORIZONTAL_ALIGNMENT_LEFT, room, 15, MapStyle.INK)
		draw_line(Vector2(size.x - 92, 12), Vector2(size.x - 92, size.y - 12), MapStyle.INK, 1.0)
		draw_string(UiTheme.font(800, 82), Vector2(size.x - 78, 39), "Vai", HORIZONTAL_ALIGNMENT_LEFT, -1, 24, MapStyle.INK)


func _init() -> void:
	visible = false
	set_anchors_preset(Control.PRESET_FULL_RECT)


func _ready() -> void:
	theme = MapStyle.theme()
	_view.clip_contents = true
	_view.mouse_filter = Control.MOUSE_FILTER_STOP
	_view.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for s in [SIDE_LEFT, SIDE_TOP]:
		_view.set_offset(s, MARGIN)
	for s in [SIDE_RIGHT, SIDE_BOTTOM]:
		_view.set_offset(s, -MARGIN)
	_view.draw.connect(_draw_map)
	_view.gui_input.connect(_on_view)
	add_child(_view)
	_over.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_over.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_over.draw.connect(_draw_marks)
	_view.add_child(_over)
	_post.visible = false
	_post.pressed.connect(_leave_for_it)
	_view.add_child(_post)

	_box.position = Vector2(MARGIN + 22, MARGIN + 22)
	_box.custom_minimum_size.x = 430
	_box.add_theme_constant_override("separation", -1)
	_search.placeholder_text = "Via e numero, paese, passo"
	_search.clear_button_enabled = true
	_search.add_theme_font_size_override("font_size", 22)
	_search.text_changed.connect(_look_for)
	_search.text_submitted.connect(func(_t: String) -> void:
		if _finds:
			_choose(_finds[0]))
	_box.add_child(_search)
	var sheet := PanelContainer.new()
	sheet.add_theme_stylebox_override("panel", MapStyle.paper(Vector2(0, 4)))
	_list.add_theme_constant_override("separation", 0)
	sheet.add_child(_list)
	sheet.visible = false
	_box.add_child(sheet)
	add_child(_box)
	_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_hint.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
	_hint.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_hint.offset_right = -MARGIN
	_hint.offset_top = -MARGIN + 21
	add_child(_hint)
	_map.tiles.arrived.connect(_view.queue_redraw)


# ---------------------------------------------------------------- open and close
func open() -> void:
	visible = true
	_had_3d = not get_viewport().disable_3d
	get_viewport().disable_3d = true         # the sheet covers it all
	_holds = {JOY_AXIS_TRIGGER_LEFT: true, JOY_AXIS_TRIGGER_RIGHT: true}
	if you != Vector2.INF:
		mid = you
		_want_mid = you
	m = 6.0
	_want_m = m
	_forget()
	_search.text = ""
	_look_for("")
	_search.grab_focus()
	_tell_keys()


func close() -> void:
	if visible:
		visible = false
		get_viewport().disable_3d = not _had_3d


func _back() -> void:
	Sound.ui("back")
	if _search.text != "" and _search.has_focus():
		_search.text = ""
		_look_for("")
	elif picked:
		_forget()
	else:
		close()
		left.emit()


func _tell_keys() -> void:
	_hint.text = "Levetta: muovi    LT, RT: zoom    A: scegli    B: chiudi" if _pad \
			else "Trascina: muovi    Rotella: zoom    Clic: scegli    Esc: chiudi"


# ---------------------------------------------------------------- places on the screen
func to_view(p: Vector2) -> Vector2:
	return _view.size / 2.0 + Vector2(p.x - mid.x, mid.y - p.y) / m


func to_map(v: Vector2) -> Vector2:
	var d := (v - _view.size / 2.0) * m
	return mid + Vector2(d.x, -d.y)


func _can_drive(p: Vector2) -> bool:
	return index != null and index.tiles.has(Vector2i(floori(p.x / 384.0), floori(p.y / 384.0)))


func _limit() -> void:
	_want_m = clampf(_want_m, NEAREST, FARTHEST)
	_want_mid = _want_mid.clamp(Vector2(-28000, -15000), Vector2(36000, 82000))


## Zooms by `factor` and keeps what is under `v` (on the view) where it is.
func _zoom(factor: float, v: Vector2) -> void:
	var was := _want_m
	_want_m = clampf(_want_m * factor, NEAREST, FARTHEST)
	var d := v - _view.size / 2.0
	_want_mid += Vector2(d.x, -d.y) * (was - _want_m)
	_limit()


## The map goes there. Far away it does not run over the whole canton, it is there.
func fly_to(p: Vector2, near: float) -> void:
	_want_mid = p
	_want_m = near
	_limit()
	if mid.distance_to(p) > 4000.0:
		mid = p
		m = clampf(near * 3.0, NEAREST, FARTHEST)


func _process(dt: float) -> void:
	if not visible:
		return
	_map.tiles.tick()
	_take_pad(dt)
	var before := [mid, m]
	# the same way in the same time at every scale; while the button is down the sheet sticks to the hand
	var soft := 1.0 - exp(-dt * 14.0)
	if _dragged:
		soft = 1.0
	m = exp(lerpf(log(m), log(_want_m), soft))
	mid = mid.lerp(_want_mid, soft)
	if mid.distance_to(_want_mid) < m * 0.2 and absf(m / _want_m - 1.0) < 0.002:
		mid = _want_mid
		m = _want_m
	if before != [mid, m]:
		_view.queue_redraw()
		_over.queue_redraw()
		queue_redraw()
	if _post.visible:
		var at := to_view(picked.at) + Vector2(-_post.size.x / 2.0, -_post.size.y - 40.0)
		_post.position = at.clamp(Vector2(8, 8), (_view.size - _post.size - Vector2(8, 8)).max(Vector2(8, 8))).round()


# ---------------------------------------------------------------- mouse, keys, gamepad
func _on_view(e: InputEvent) -> void:
	if e is InputEventMouseButton:
		if e.button_index == MOUSE_BUTTON_WHEEL_UP and e.pressed:
			_zoom(1.0 / 1.28, e.position)
		elif e.button_index == MOUSE_BUTTON_WHEEL_DOWN and e.pressed:
			_zoom(1.28, e.position)
		elif e.button_index == MOUSE_BUTTON_LEFT and e.pressed:
			_pressed = e.position
			_dragged = false
			_search.release_focus()
			if e.double_click and picked:
				_leave_for_it()
		elif e.button_index == MOUSE_BUTTON_LEFT:
			if _pressed != Vector2.INF and not _dragged:
				_pick_point(to_map(e.position))
			_pressed = Vector2.INF
			_dragged = false
	elif e is InputEventMouseMotion and _pressed != Vector2.INF:
		if _dragged or e.position.distance_to(_pressed) > CLICK:
			_dragged = true
			_want_mid -= Vector2(e.relative.x, -e.relative.y) * m
			_limit()


func _input(e: InputEvent) -> void:
	if not visible:
		return
	var pad := e is InputEventJoypadButton or e is InputEventJoypadMotion and absf(e.axis_value) > 0.4
	if pad != _pad and (pad or e is InputEventMouse or e is InputEventKey):
		_pad = pad
		_tell_keys()
		_over.queue_redraw()
	if e is InputEventKey and e.echo and e.is_action("map") and _search.text == "":
		get_viewport().set_input_as_handled()        # the key that opened the map is still down
	elif e is InputEventKey and e.pressed and not e.echo and (e.physical_keycode == KEY_ESCAPE or e.is_action("menu") and not _search.has_focus()):
		get_viewport().set_input_as_handled()        # before the line of the search, which would only stop its writing
		_back()
	elif e is InputEventJoypadButton and e.pressed:
		# all of them here: the focus of the letters must not take the cross and the button
		get_viewport().set_input_as_handled()
		match e.button_index:
			JOY_BUTTON_A:
				if picked and to_view(picked.at).distance_to(_view.size / 2.0) < 60.0:
					_leave_for_it()
				else:
					_pick_point(mid)
			JOY_BUTTON_B, JOY_BUTTON_START:
				_back()
			JOY_BUTTON_Y:
				if you != Vector2.INF:
					fly_to(you, 6.0)


func _unhandled_input(e: InputEvent) -> void:
	if not visible:
		return
	if e.is_action_pressed("map"):
		close()
		left.emit()
	elif e is InputEventKey and e.pressed and e.keycode in [KEY_PLUS, KEY_KP_ADD, KEY_EQUAL]:
		_zoom(1.0 / 1.4, _view.size / 2.0)
	elif e is InputEventKey and e.pressed and e.keycode in [KEY_MINUS, KEY_KP_SUBTRACT]:
		_zoom(1.4, _view.size / 2.0)
	else:
		return
	get_viewport().set_input_as_handled()


func _take_pad(dt: float) -> void:
	for p in Input.get_connected_joypads():
		if not Input.is_joy_known(p):            # the pedals of a steering wheel rest at an end
			continue
		var s := Vector2(Input.get_joy_axis(p, JOY_AXIS_LEFT_X), -Input.get_joy_axis(p, JOY_AXIS_LEFT_Y))
		if s.length() > 0.18:
			_want_mid += s * s.length() * 1100.0 * m * dt
			_limit()
		for a: JoyAxis in _holds:                # the gas was down when the map opened: first let it go
			if Input.get_joy_axis(p, a) < 0.1:
				_holds[a] = false
		var z := 0.0
		if not _holds[JOY_AXIS_TRIGGER_LEFT]:
			z += Input.get_joy_axis(p, JOY_AXIS_TRIGGER_LEFT)
		if not _holds[JOY_AXIS_TRIGGER_RIGHT]:
			z -= Input.get_joy_axis(p, JOY_AXIS_TRIGGER_RIGHT)
		if absf(z) > 0.1:
			_zoom(exp(z * 2.2 * dt), _view.size / 2.0)


# ---------------------------------------------------------------- looking for something
func _look_for(text: String) -> void:
	for c in _list.get_children():
		_list.remove_child(c)
		c.queue_free()
	_finds = _map.places.search(text, _here()) if _map.places.ready() else ([] as Array[Dictionary])
	for f in _finds:
		_list.add_child(_row(f))
	if text.strip_edges().length() > 2 and _finds.is_empty():
		var l := MapStyle.label("Non trovo \"%s\"." % text.strip_edges() if _map.places.ready() else "Sto ancora aprendo gli indirizzi.", 17, 500, MapStyle.SOFT)
		l.add_theme_stylebox_override("normal", MapStyle.paper(Vector2(14, 8), 0))
		_list.add_child(l)
	(_list.get_parent() as Control).visible = _list.get_child_count() > 0


func _here() -> Vector2:
	return you if you != Vector2.INF else mid


func _row(f: Dictionary) -> Button:
	var b := Button.new()
	b.theme_type_variation = "IndexRow"
	b.custom_minimum_size.y = 52
	b.pressed.connect(_choose.bind(f))
	b.draw.connect(func() -> void:
		var x := 16.0
		if f.has("number"):
			# the house number as it hangs beside the door
			var street: String = f.street
			b.draw_string(UiTheme.font(700, 88), Vector2(x, 23), street, HORIZONTAL_ALIGNMENT_LEFT, b.size.x - 120, 19, MapStyle.INK)
			MapStyle.plate(b, Vector2(b.size.x - 40, 26), f.number, 17)
		else:
			b.draw_string(UiTheme.font(700, 88), Vector2(x, 23), f.title, HORIZONTAL_ALIGNMENT_LEFT, b.size.x - 120, 19, MapStyle.INK)
			b.draw_string(UiTheme.font(500, 88), Vector2(0, 23), far_text(f.at.distance_to(_here())), HORIZONTAL_ALIGNMENT_RIGHT, b.size.x - 16, 15, MapStyle.SOFT)
		b.draw_string(UiTheme.font(500, 88), Vector2(x, 43), f.sub, HORIZONTAL_ALIGNMENT_LEFT, b.size.x - 90, 15, MapStyle.SOFT))
	return b


static func far_text(d: float) -> String:
	return "%d m" % (roundi(d / 10.0) * 10) if d < 950.0 else ("%.1f km" % (d / 1000.0)).replace(".", ",") if d < 20000.0 else "%d km" % roundi(d / 1000.0)


## One of the finds: the map goes there and the signpost stands in front of it.
func _choose(f: Dictionary) -> void:
	Sound.ui("click")
	_search.text = f.title
	for c in _list.get_children():
		c.queue_free()
	(_list.get_parent() as Control).visible = false
	_finds.clear()
	fly_to(f.at, f.m)
	if f.has("place"):
		_show(f.place, f.at, f.at, f.title, "")
		return
	var road := _map.roads.nearest(f.at, REACH, NAN, Vector2.ZERO, f.get("street", ""))
	if road.is_empty():
		_hint.text = "Lì non arriva nessuna strada"
		return
	_show(MapRoads.place(road, "%s, %s" % [f.title, str(f.sub).get_slice(",", 0)] if f.has("street") else f.title), road.at, f.at, f.title,
			"la strada finisce a %s" % far_text(road.dist) if road.dist > 80.0 else str(f.sub).get_slice(",", 0) if f.has("street") else "")


## A click on the map: the nearest road.
func _pick_point(p: Vector2) -> void:
	var road := _map.roads.nearest(p, REACH)
	if road.is_empty():
		_forget()
		return
	Sound.ui("click")
	var title: String = road.name if road.name else "Strada senza nome"
	_show(MapRoads.place(road, road.name if road.name else "Sulla mappa"), road.at, p, title, "a %s dal punto" % far_text(road.dist) if road.dist > 40.0 else "")


func _show(place: Dictionary, at: Vector2, goal: Vector2, title: String, sub: String) -> void:
	if not _can_drive(at):
		_forget()
		picked = {"at": at, "goal": goal}
		_post.visible = false
		_over.queue_redraw()
		_hint.text = "Questa zona non è installata"
		return
	picked = {"place": place, "at": at, "goal": goal, "title": title}
	var bits := PackedStringArray()
	if sub:
		bits.append(sub)
	if you != Vector2.INF:
		bits.append("%s da te" % far_text(at.distance_to(you)))
	_post.show_this(title, "  ·  ".join(bits))
	_post.visible = true
	_post.grab_focus()
	_tell_keys()
	_over.queue_redraw()


func _forget() -> void:
	picked = {}
	_post.visible = false
	_over.queue_redraw()


func _leave_for_it() -> void:
	if not picked.has("place"):
		return
	Sound.ui("click")
	var p: Dictionary = picked.place
	close()
	go.emit(p)


# ---------------------------------------------------------------- drawing
func _draw() -> void:
	# the border of the sheet, with the kilometres of the national grid, which run along as the map moves
	draw_rect(Rect2(Vector2.ZERO, size), MapStyle.PAPER)
	var r := Rect2(_view.position, _view.size)
	draw_rect(r.grow(2.0), MapStyle.INK, false, 2.0)
	draw_rect(r.grow(7.0), MapStyle.INK, false, 1.0)
	var step := 1000.0
	while step / m < 90.0:
		step *= 5.0 if str(int(step)).begins_with("1") else 2.0
	while step / m > 480.0 and step > 100.0:
		step /= 2.0 if str(int(step)).begins_with("1") else 5.0
	var f := UiTheme.font(600, 82)
	var k := 1.0001374973
	var a := TicinoMap.lv95(to_map(Vector2.ZERO))
	var b := TicinoMap.lv95(to_map(_view.size))
	for i in range(ceili(a.x / step), floori(b.x / step) + 1):
		var x := r.position.x + (i * step - a.x) / k / m
		for y: float in [r.position.y - 7.0, r.end.y + 7.0]:
			draw_line(Vector2(x, y), Vector2(x, y + (-6.0 if y < 100.0 else 6.0)), MapStyle.INK, 1.0)
		_kilometres(f, Vector2(x, r.position.y - 17.0), i * step)
	for i in range(ceili(b.y / step), floori(a.y / step) + 1):
		var y := r.position.y + (a.y - i * step) / k / m
		for x: float in [r.position.x - 7.0, r.end.x + 7.0]:
			draw_line(Vector2(x, y), Vector2(x + (-6.0 if x < 100.0 else 6.0), y), MapStyle.INK, 1.0)
		draw_set_transform(Vector2(r.position.x - 17.0, y), -PI / 2.0)
		_kilometres(f, Vector2.ZERO, i * step)
		draw_set_transform(Vector2.ZERO)
	# the scale, in black and white pieces, and where the map comes from
	var foot := size.y - MARGIN + 25.0
	var long := 100.0
	while long / m < 60.0:
		long *= 2.0 if not str(int(long)).begins_with("2") else 2.5
	var at := Vector2(MARGIN, foot)
	for i in 4:
		draw_rect(Rect2(at + Vector2(long / m * i, 0), Vector2(long / m, 6)), MapStyle.INK, i % 2 == 0)
		draw_rect(Rect2(at + Vector2(long / m * i, 0), Vector2(long / m, 6)), MapStyle.INK, false, 1.0)
	var end := "%d m" % roundi(long * 4) if long < 250.0 else "%s km" % str(snappedf(long * 4 / 1000.0, 0.1)).trim_suffix(".0").replace(".", ",")
	var name_m: float = _map.tiles.levels[_map.tiles.level_for(m)].m if _map.tiles.sharp(m) else 0.0
	draw_string(f, at + Vector2(long / m * 4 + 12, 8), end, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, MapStyle.INK)
	draw_string(UiTheme.font(500, 88), at + Vector2(long / m * 4 + 90, 8), "Carta nazionale %s, © swisstopo" % TicinoMap.scale_name(name_m) if name_m else "© swisstopo",
			HORIZONTAL_ALIGNMENT_LEFT, -1, 15, MapStyle.SOFT)


## "2 715" with the thousands small, as in the margin of the national map; hundreds of metres only when the lines stand for them.
func _kilometres(f: Font, at: Vector2, v: float) -> void:
	var km := int(v) / 1000
	var t := "%d %03d" % [km / 1000, km % 1000]
	if int(v) % 1000:
		t += ".%d" % (int(v) % 1000 / 100)
	draw_string(f, at - Vector2(60, 0), t, HORIZONTAL_ALIGNMENT_CENTER, 120, 14, MapStyle.INK)


func _draw_map() -> void:
	_view.draw_rect(Rect2(Vector2.ZERO, _view.size), MapStyle.PAPER)
	_view.draw_set_transform(_view.size / 2.0, 0.0, Vector2.ONE / m)
	if _map.tiles.sharp(m):
		_map.tiles.draw(_view, mid, _view.size / 2.0 * m, m)
	else:
		draw_roads(_view, _map.roads, mid, Rect2(to_map(Vector2(0, _view.size.y)), _view.size * m), m)
	_view.draw_set_transform(Vector2.ZERO)


## The roads themselves, where only the overview of the printed map is there.
static func draw_roads(on: CanvasItem, roads: MapRoads, mid_at: Vector2, r: Rect2, scale_m: float) -> void:
	var l := roads.lines(r, 20000, 3 if scale_m > 3.5 else 0)
	for i in 2:
		for j in l[i].size():
			l[i][j] = Vector2(l[i][j].x - mid_at.x, mid_at.y - l[i][j].y)
		if l[i]:
			var w: float = [3.5, 6.5][i]
			on.draw_multiline(l[i], MapStyle.INK, maxf(w + scale_m * 1.6, scale_m * 2.4))
	for i in 2:
		if l[i]:
			var w: float = [3.5, 6.5][i]
			on.draw_multiline(l[i], MapStyle.WHITE if i == 0 else Color("f8dd6a"), maxf(w, scale_m))


## The names of the streets along them: the printed map has none. Each once in a third of the screen, where its straight piece is longest.
func _draw_names(r: Rect2, taken: Dictionary, cell: float) -> void:
	var f := UiTheme.font(650, 82)
	var best := {}                               # [name, part of the map] -> [length, middle, direction]
	for p: Array in _map.roads.named_in(r):
		var mid_of: Vector2 = (p[1] + p[2]) / 2.0
		var k := [p[0], Vector2i((mid_of / (m * 520.0)).floor())]
		var l: float = p[1].distance_to(p[2])
		if not best.has(k) or l > best[k][0]:
			best[k] = [l, mid_of, p[2] - p[1]]
	var put: Array[Vector3] = []
	for k: Array in best:
		var size_px := 15
		var w := f.get_string_size(k[0], HORIZONTAL_ALIGNMENT_LEFT, -1, size_px).x
		var at := to_view(best[k][1])
		if best[k][0] / m < w * 0.35 or put.any(func(q: Vector3) -> bool: return Vector2(q.x, q.y).distance_to(at) < (q.z + w) * 0.5):
			continue
		put.append(Vector3(at.x, at.y, w))
		var d: Vector2 = best[k][2]
		var a := atan2(-d.y, d.x)
		if absf(a) > PI / 2.0:
			a -= PI * signf(a)
		for i in range(-ceili(w / cell / 2.0), ceili(w / cell / 2.0) + 1):
			taken[Vector2i(((at + Vector2(i * cell, 0).rotated(a)) / cell).floor())] = true
		_over.draw_set_transform(at, a)
		_over.draw_string_outline(f, Vector2(-w / 2.0, 5.5), k[0], HORIZONTAL_ALIGNMENT_LEFT, -1, size_px, 7, Color(MapStyle.WHITE, 0.9))
		_over.draw_string(f, Vector2(-w / 2.0, 5.5), k[0], HORIZONTAL_ALIGNMENT_LEFT, -1, size_px, MapStyle.INK)
	_over.draw_set_transform(Vector2.ZERO)


## The names of the villages, where the printed map is missing.
func _draw_towns(r: Rect2, taken: Dictionary, cell: float) -> void:
	for t: Array in _map.places.towns():
		if not r.has_point(t[0]):
			continue
		var f := UiTheme.font(500 if t[2] else 750, 82)
		var w := f.get_string_size(t[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 20).x
		var at := to_view(t[0]) - Vector2(w / 2.0, -7.0)
		var cells := []
		for x in range(0, int(w + cell), int(cell)):
			for y: float in [-16.0, -8.0, 0.0]:
				cells.append(Vector2i(((at + Vector2(x, y)) / cell).floor()))
		if cells.any(func(c: Vector2i) -> bool: return taken.has(c)):
			continue
		for c: Vector2i in cells:
			taken[c] = true
		_over.draw_string_outline(f, at, t[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 20, 8, MapStyle.PAPER)
		_over.draw_string(f, at, t[1], HORIZONTAL_ALIGNMENT_LEFT, -1, 20, MapStyle.ENAMEL if t[2] else MapStyle.INK)


func _draw_marks() -> void:
	var seen := Rect2(to_map(Vector2(0, _view.size.y)), _view.size * m)
	var s := roundi(clampf(8.0 / m, 11.0, 17.0))
	var taken := {}                              # squares of less than a plate: where houses stand close not one over the other, nor over a name
	if not _map.tiles.sharp(m) and _map.places.ready():
		_draw_towns(seen, taken, s * 0.8)
	if m < NAMES and _map.roads.ready():
		_draw_names(seen, taken, s * 0.8)
	if m < PLATES and _map.places.ready():
		for n: Array in _map.places.numbers_in(seen):
			var at := to_view(n[0])
			var half := Vector2(s * (0.5 + 0.3 * n[1].length()), s * 0.8)
			var free := true
			var cells := []
			for d: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(-1, 1), Vector2(1, 1), Vector2.ZERO]:
				var c := Vector2i(((at + d * half) / (s * 0.8)).floor())
				free = free and not taken.has(c)
				cells.append(c)
			if free:
				for c: Vector2i in cells:
					taken[c] = true
				MapStyle.plate(_over, at, n[1], s)
	if picked:
		var at := to_view(picked.at)
		var goal := to_view(picked.goal)
		if at.distance_to(goal) > 14.0:
			_over.draw_dashed_line(goal, at, MapStyle.RED, 2.5, 7.0)
			_over.draw_circle(goal, 4.5, MapStyle.RED, true, -1.0, true)
		_over.draw_circle(at, 11.0, MapStyle.WHITE, false, 7.0, true)
		_over.draw_circle(at, 11.0, MapStyle.RED, false, 3.5, true)
	if you != Vector2.INF:
		MapStyle.car(_over, to_view(you), you_turn)
	if _pad:
		var c := _view.size / 2.0
		for d: Vector2 in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
			_over.draw_line(c + d * 7.0, c + d * 24.0, MapStyle.WHITE, 5.0)
			_over.draw_line(c + d * 7.0, c + d * 24.0, MapStyle.INK, 2.0)
