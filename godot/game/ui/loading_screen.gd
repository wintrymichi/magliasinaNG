class_name LoadingScreen
extends CanvasLayer
## The screen while a place is loaded, at the start and when one is chosen in the menu: a sheet of a printed map with the place in the
## middle. The bar of its scale fills up as the place loads. Never shown while driving.

const FIRST := "Primo avvio: preparo la grafica. Può durare un minuto"
const TIPS := [
	["camera", "%s cambia visuale."],
	["reset", "%s ti porta sulla strada più vicina."],
	["gearbox", "%s passa dal cambio automatico al manuale."],
	["menu", "%s apre il menu: luoghi, comandi e impostazioni."],
	["map", "%s apre la mappa: cerca una via e vacci."],
	["look_back", "%s guarda dietro."],
	["", "Con il mouse o la levetta destra ti guardi attorno."],
]

const EDGE := 46.0                       ## white margin round the map, with the coordinates in it
const FOOT := 158.0                      ## under the map: the name, the scale, the sign

var _root := Control.new()
var _map := MapSheet.new()
var _frame := Control.new()
var _sign := TextureRect.new()
var _place := UiTheme.label("", 70, 850, UiTheme.PAPER, 75)
var _state := UiTheme.label("", 18, 500, UiTheme.MUTED)
var _bar := ScaleBar.new()
var _tip := UiTheme.label("", 16, 500, UiTheme.MUTED)
var _version := UiTheme.label("", 14, 500, UiTheme.MUTED)
var _open := Button.new()
var _world: TicinoWorld
var _fade: Tween
var _had_3d := true
## While the video at the start covers this, and a moment longer: all Ticino stays, the sheet on which the video ends.
## Nothing of it is drawn under the video: its map costs time that the video needs.
var hold := false:
	set(v):
		hold = v
		_root.visible = not v
var _stays := false                      # the sheet of all Ticino, a moment longer than the video
var _told := 0                            # how often the sheet said that the first picture takes long
var _held: Array = []                    # the place to show after it


func _init() -> void:
	layer = 20


func _ready() -> void:
	_root.theme = UiTheme.sheet()
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_root)
	var ground := ColorRect.new()
	ground.color = UiTheme.SHEET
	ground.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.add_child(ground)
	_root.add_child(_map)
	_frame.set_anchors_preset(Control.PRESET_FULL_RECT)
	_frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_frame.draw.connect(_draw_frame)
	_root.add_child(_frame)
	_sign.texture = preload("res://ui/brand/logo_sign.png")
	_sign.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_sign.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_sign.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	_open.text = "Apri la cartella delle zone"
	_open.visible = false
	_open.pressed.connect(func() -> void:
		var dir := OS.get_executable_path().get_base_dir().path_join("zones")
		DirAccess.make_dir_recursive_absolute(dir)
		OS.shell_open(dir))
	_tip.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_version.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	for c: Control in [_sign, _place, _state, _bar, _tip, _version, _open]:
		_root.add_child(c)
	_root.resized.connect(_layout)
	_layout()


func _layout() -> void:
	var s := _root.size
	_map.position = Vector2(EDGE, EDGE)
	_map.size = Vector2(s.x - EDGE * 2.0, s.y - EDGE - FOOT)
	var y := s.y - FOOT
	# as large as fits beside the scale bar: "Via Nuova Circonvallazione 12" is long
	var px := 70
	var font := _place.get_theme_font("font")
	while px > 30 and font.get_string_size(_place.text, HORIZONTAL_ALIGNMENT_LEFT, -1, px).x > s.x / 2.0 - 10.0 - 40.0 - EDGE:
		px -= 2
	_place.add_theme_font_size_override("font_size", px)
	_place.position = Vector2(EDGE - 3.0, y + 14.0 + (70 - px) * 0.9)
	_state.position = Vector2(EDGE, y + 104.0)
	_state.size.x = s.x * 0.36
	_open.position = Vector2(EDGE + s.x * 0.38, y + 96.0)
	_bar.position = Vector2(s.x / 2.0 - 10.0, y + 46.0)
	_bar.metres = 1000.0 if _map.metres_px < 20.0 else 40000.0
	_bar.size = Vector2(_bar.metres / _map.metres_px, 60.0)
	_sign.size = Vector2(212, 52)
	_sign.position = Vector2(s.x - EDGE - _sign.size.x, y + 30.0)
	for l: Label in [_tip, _version]:
		l.size.x = 560.0
		l.position.x = s.x - EDGE - 560.0
	_tip.position.y = y + 92.0
	_version.position.y = y + 118.0
	_frame.queue_redraw()


## The neat line, and in the margin the kilometres of the national grid, as on the real sheets.
func _draw_frame() -> void:
	var r := Rect2(_map.position, _map.size)
	NeatLine.edge(_frame.get_canvas_item(), r.grow(8.0), 3.0)
	NeatLine.edge(_frame.get_canvas_item(), r.grow(1.0), 1.0)
	if not _map.known():
		return
	var f := UiTheme.font(600, 88)
	var g := _map.grid()
	for e: Array in g[0]:
		var x: float = r.get_center().x + e[1]
		for y: float in [r.position.y - 8.0, r.end.y]:
			_frame.draw_rect(Rect2(x - 0.5, y, 1.0, 8.0), UiTheme.INK_TEXT)
		_frame.draw_string(f, Vector2(x - 40.0, r.position.y - 15.0), _grid(e[0]), HORIZONTAL_ALIGNMENT_CENTER, 80, 14, UiTheme.INK_TEXT)
	for n: Array in g[1]:
		var y: float = r.get_center().y + n[1]
		for x: float in [r.position.x - 8.0, r.end.x]:
			_frame.draw_rect(Rect2(x, y - 0.5, 8.0, 1.0), UiTheme.INK_TEXT)
		for side: Array in [[r.position.x - 15.0, -PI / 2.0], [r.end.x + 15.0, PI / 2.0]]:
			_frame.draw_set_transform(Vector2(side[0], y), side[1])
			_frame.draw_string(f, Vector2(-40.0, 0.0), _grid(n[0]), HORIZONTAL_ALIGNMENT_CENTER, 80, 14, UiTheme.INK_TEXT)
		_frame.draw_set_transform(Vector2.ZERO)


## 2711000 m -> "2 711"
static func _grid(m: float) -> String:
	var km := roundi(m / 1000.0)
	return "%d %03d" % [km / 1000, km % 1000]


## `place` is "" while it is not known yet; `world` tells how far it is, `spot` ({tile, p}) what the map shows.
func begin(place: String, world: TicinoWorld, version := "", spot := {}) -> void:
	_held = []
	if (hold or _stays) and spot:
		_held = [place, world, version, spot]
		_world = world
		return
	if _fade:
		_fade.kill()
	if not visible or _place.text == "":
		var tip: Array = TIPS.pick_random()
		var codes: Array = Controls.codes(tip[0]) if tip[0] else []
		_tip.text = str(tip[1]) if tip[0] == "" else str(tip[1]) % GameMenu.key_name(codes[0]) if codes else ""
		_bar.value = 0.0
	if not get_viewport().disable_3d:
		_had_3d = true
	elif not visible:
		_had_3d = false
	_world = world
	# an address: the street large, its town in the line below
	var town := place.get_slice(", ", 1)
	if not town.left(4).is_valid_int():      # "Lugano, lungolago" stays whole
		town = ""
	_place.text = (place.get_slice(", ", 0) if town else place) if place != "" else "Ticino"
	_map.mark_name = place
	if world and spot:
		_map.show_place(world.index, spot.tile, spot.p)
	else:
		_map.show_canton()
	_layout()
	_frame.queue_redraw()
	_state.text = "Carico strade, case e boschi" if place != "" else FIRST if Settings.first_pictures() else "Carico la mappa"
	if town:
		_state.text = "%s. %s" % [town, _state.text]
	_version.text = version
	_root.modulate.a = 1.0
	visible = true
	get_viewport().disable_3d = true         # nobody sees it: all the time goes to the loading


## Is the sheet of all Ticino drawn?
func sheet_there() -> bool:
	return _map.drawn()


## The video is over: its last picture is still fading, then the place comes, unless it is loaded by then.
func let_go() -> void:
	_stays = true
	hold = false
	await get_tree().create_timer(1.2).timeout
	_stays = false
	if _held and visible and _world:
		begin.callv(_held)


func _process(_dt: float) -> void:
	if visible and _world:
		_bar.value = maxf(_bar.value, _world.progress())


func finish() -> void:
	_world = null
	_bar.value = 1.0
	if Settings.first_pictures():
		# the first picture of the world may stand still for long: say so before it comes
		_state.text = FIRST
		for i in 2:
			await get_tree().process_frame
		if _world:
			return                          # another place meanwhile
		_told += 1
		if _told > 1:
			Settings.remember_pictures()
	get_viewport().disable_3d = not _had_3d
	_fade = create_tween()
	_fade.tween_interval(0.15)               # the first pictures of a new place are the slow ones
	_fade.tween_property(_root, "modulate:a", 0.0, 0.45)
	_fade.tween_callback(func() -> void: visible = false)


## Something is missing and the game cannot start: says what, and stays.
func fail(title: String, text: String) -> void:
	_world = null
	_place.text = title
	_state.text = text
	_state.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_bar.visible = false
	_tip.text = ""
	_open.visible = true
	_open.grab_focus()


## The bar of the map's scale, true to the map above it: its fields are printed as the place loads.
class ScaleBar extends Control:
	const FIELDS := 10
	var metres := 1000.0
	var value := 0.0:
		set(v):
			if v != value:
				value = v
				queue_redraw()

	func _draw() -> void:
		var ink := UiTheme.INK_TEXT
		var step := size.x / FIELDS
		var f := UiTheme.font(600, 88)
		for i in 3:
			var t: String = (["0", "500 m", "1 km"] if metres == 1000.0 else ["0", "20", "40 km"])[i]
			var x := size.x * i / 2.0
			draw_string(f, Vector2(x - 40.0, -6.0), t, HORIZONTAL_ALIGNMENT_CENTER, 80, 14, ink)
		draw_rect(Rect2(0, 0, size.x, 18), ink, false, 1.5)
		draw_rect(Rect2(0, 8.5, size.x, 1), ink)
		for i in FIELDS:
			draw_rect(Rect2(i * step - 0.5, 0, 1, 18), ink)
			var done := clampf(value * FIELDS - i, 0.0, 1.0)
			draw_rect(Rect2(i * step, 0 if i % 2 == 0 else 9, step * done, 9), ink)
			draw_rect(Rect2(i * step + 1, 10 if i % 2 == 0 else 1.5, maxf(step * done - 1, 0), 6.5), UiTheme.SIGN)
