class_name Intro
extends CanvasLayer
## The video at the start of the game, when there is one: res://ui/brand/intro.ogv (Ogg Theora, the only format Godot
## plays by itself). Any key, button or click skips it. Without the file nothing of this exists and the start is the
## boot picture and the loading screen.
##
## Until `play` it shows the boot picture, while the game does what would make a video stutter. The map loads under the
## video, and what comes next (loading screen or menu) appears when the last picture fades.
##
## Command line (after --): --intro=0 no video, --intro=<file.ogv> another one, to try it.

const FILE := "res://ui/brand/intro.ogv"
const LONGEST_S := 30.0                  ## a broken file must not keep the player out

signal done

var over := false
var _player := VideoStreamPlayer.new()
var _still := TextureRect.new()
var _group := CanvasGroup.new()          # fades as one picture
var _root := Control.new()
var _hint := UiTheme.label("Premi un tasto per saltare", 15, 500, Color(1, 1, 1, 0.55))


## The video to play, or null.
static func find() -> VideoStream:
	var o := Game.option("intro")
	if o == "0":
		return null
	if o != "":
		if not FileAccess.file_exists(o):
			return null
		var v := VideoStreamTheora.new()
		v.file = o
		return v
	return load(FILE) as VideoStream if ResourceLoader.exists(FILE) else null


func _init(video: VideoStream) -> void:
	layer = 30
	_player.stream = video


func _ready() -> void:
	add_child(_group)
	_group.add_child(_root)
	var ground := ColorRect.new()
	ground.color = UiTheme.INK
	ground.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.add_child(ground)
	_still.texture = preload("res://ui/brand/boot.png")
	_still.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_still.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_still.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.add_child(_still)
	_player.expand = true
	_player.bus = "Master"
	_player.visible = false
	_player.finished.connect(end)
	_root.add_child(_player)
	_hint.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT, Control.PRESET_MODE_MINSIZE, 32)
	_hint.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_hint.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_hint.modulate.a = 0.0
	_root.add_child(_hint)
	# in a CanvasGroup, which is no Control, anchors have nothing to hold on to
	get_viewport().size_changed.connect(_fill)
	_fill()


func _fill() -> void:
	_root.size = get_viewport().get_visible_rect().size
	_layout()


## The whole picture, as large as it fits, on the ground of the loading screen.
func _layout() -> void:
	var t := _player.get_video_texture()
	var pic := t.get_size() if t else Vector2.ZERO
	if pic.x <= 0.0 or pic.y <= 0.0:
		pic = Vector2(1920, 1080)
	var k := minf(_root.size.x / pic.x, _root.size.y / pic.y)
	_player.size = pic * k
	_player.position = (_root.size - _player.size) / 2.0


func play() -> void:
	if over:
		return                           # skipped before it began
	_player.play()
	if not _player.is_playing():
		push_warning("the video at the start cannot be played")
		end()
		return
	_layout()
	_player.visible = true
	_still.visible = false
	create_tween().tween_property(_hint, "modulate:a", 1.0, 0.5).set_delay(1.0)
	get_tree().create_timer(LONGEST_S).timeout.connect(end)


## The end of the video, or a skip: the last picture stays a moment and fades over what is under it.
func end() -> void:
	if over:
		return
	over = true
	_player.paused = true
	_hint.visible = false
	for c: Control in [_root] + _root.get_children():
		c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	done.emit()
	var t := create_tween()
	t.tween_interval(0.15)
	t.tween_property(_group, "self_modulate:a", 0.0, 0.45)
	t.tween_callback(queue_free)


func _input(e: InputEvent) -> void:
	if over:
		return
	if (e is InputEventKey or e is InputEventMouseButton or e is InputEventJoypadButton) and e.is_pressed():
		if e is InputEventKey and e.physical_keycode == KEY_F11:
			return                       # full screen
		get_viewport().set_input_as_handled()
		end()
