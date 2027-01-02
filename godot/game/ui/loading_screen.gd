class_name LoadingScreen
extends CanvasLayer
## The screen while a place is loaded, at the start and when one is chosen in the menu. The sign stands exactly where the
## video at the start leaves it, so the game seems to start in one go. Never shown while driving.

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

var _root := Control.new()
var _lines := TextureRect.new()
var _sign := TextureRect.new()
var _below := VBoxContainer.new()
var _place := UiTheme.label("", 34, 750)
var _state := UiTheme.label("", 17, 500, UiTheme.MUTED)
var _road := Road.new()
var _tip := UiTheme.label("", 17, 500, UiTheme.MUTED)
var _version := UiTheme.label("", 15, 500, UiTheme.MUTED)
var _open := Button.new()
var _world: TicinoWorld
var _fade: Tween
var _had_3d := true


func _init() -> void:
	layer = 20


func _ready() -> void:
	_root.theme = UiTheme.make()
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_root)
	var ground := ColorRect.new()
	ground.color = UiTheme.INK
	ground.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.add_child(ground)
	_lines.texture = preload("res://ui/brand/contours.png")
	_lines.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_lines.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_lines.set_anchors_preset(Control.PRESET_FULL_RECT)
	_lines.modulate = Color(0.55, 0.75, 0.92, 0.0)
	_root.add_child(_lines)
	_sign.texture = preload("res://ui/brand/logo_sign.png")
	_sign.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_sign.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_sign.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	_root.add_child(_sign)
	_below.add_theme_constant_override("separation", 14)
	_root.add_child(_below)
	for l: Label in [_place, _state]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_below.add_child(_place)
	_below.add_child(_road)
	_below.add_child(_state)
	_open.text = "Apri la cartella delle zone"
	_open.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_open.visible = false
	_open.pressed.connect(func() -> void:
		var dir := OS.get_executable_path().get_base_dir().path_join("zones")
		DirAccess.make_dir_recursive_absolute(dir)
		OS.shell_open(dir))
	_below.add_child(_open)
	var foot := HBoxContainer.new()
	foot.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE, Control.PRESET_MODE_MINSIZE, 32)
	foot.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_tip.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	foot.add_child(_tip)
	foot.add_child(_version)
	_root.add_child(foot)
	_root.resized.connect(_layout)
	_layout()


func _layout() -> void:
	var s := _root.size
	var k := minf(s.x / 1920.0, s.y / 1080.0)
	var tex := _sign.texture.get_size()
	_sign.size = Vector2(760.0, 760.0 * tex.y / tex.x) * k
	_sign.position = (s - _sign.size) / 2.0
	_below.size = Vector2(620, 0)
	_below.position = Vector2((s.x - 620.0) / 2.0, _sign.position.y + _sign.size.y + 70.0 * k)


## `place` is "" while it is not known yet; `world` tells how far it is.
func begin(place: String, world: TicinoWorld, version := "") -> void:
	if _fade:
		_fade.kill()
	if not visible or _place.text == "":
		var tip: Array = TIPS.pick_random()
		var codes: Array = Controls.codes(tip[0]) if tip[0] else []
		_tip.text = str(tip[1]) if tip[0] == "" else str(tip[1]) % GameMenu.key_name(codes[0]) if codes else ""
		_road.value = 0.0
	if not get_viewport().disable_3d:
		_had_3d = true
	elif not visible:
		_had_3d = false
	_world = world
	_place.text = place
	_state.text = "Carico strade, case e boschi" if place != "" else FIRST if Settings.first_pictures() else "Carico la mappa"
	_version.text = version
	_root.modulate.a = 1.0
	visible = true
	get_viewport().disable_3d = true         # nobody sees it: all the time goes to the loading
	create_tween().tween_property(_lines, "modulate:a", 0.22, 0.6)


func _process(_dt: float) -> void:
	if visible and _world:
		_road.value = maxf(_road.value, _world.progress())


## `at_once`: something else covers it and fades.
func finish(at_once := false) -> void:
	_world = null
	_road.value = 1.0
	if Settings.first_pictures() and not at_once:
		# the first picture of the world may stand still for long: say so before it comes
		_state.text = FIRST
		for i in 2:
			await get_tree().process_frame
		if _world:
			return                          # another place meanwhile
	get_viewport().disable_3d = not _had_3d
	if at_once:
		visible = false
		return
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
	_road.visible = false
	_tip.text = ""
	_open.visible = true
	_open.grab_focus()


## The progress: a piece of road whose middle line is painted as the place is loaded.
class Road extends Control:
	const DASHES := 24
	var value := 0.0:
		set(v):
			if v != value:
				value = v
				queue_redraw()

	func _init() -> void:
		custom_minimum_size = Vector2(620, 26)

	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, size), Color("232b31"))
		for y: float in [2.0, size.y - 4.0]:
			draw_rect(Rect2(0, y, size.x, 2), Color(1, 1, 1, 0.55))
		var step := size.x / DASHES
		for i in DASHES:
			var done := clampf(value * DASHES - i, 0.0, 1.0)
			var r := Rect2(i * step + step * 0.2, size.y / 2.0 - 2.0, step * 0.6, 4)
			draw_rect(r, Color(1, 1, 1, 0.13))
			r.size.x *= done
			draw_rect(r, UiTheme.PAPER)
