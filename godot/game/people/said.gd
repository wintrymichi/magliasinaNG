class_name Said
extends CanvasLayer
## What somebody on the street says, at the foot of the picture (the lowest 150 pixels; the radio's line stands above), and the key for what
## the player on foot can do.

var _box := PanelContainer.new()
var _who := Label.new()
var _text := Label.new()
var _hint := PanelContainer.new()
var _key := Label.new()
var _what := Label.new()


func _ready() -> void:
	layer = 2
	_box.add_theme_stylebox_override("panel", StyleBoxEmpty.new())
	_low(_box, 22)
	_box.visible = false
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 0)
	_box.add_child(v)
	_font(_who, 16, 800, Color("f6d27a"))
	_font(_text, 23, 500, UiTheme.PAPER)
	_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_text.custom_minimum_size.x = 760
	for l: Label in [_who, _text]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		v.add_child(l)
	add_child(_box)
	_hint.add_theme_stylebox_override("panel", StyleBoxEmpty.new())
	_low(_hint, 22)
	_hint.visible = false
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 10)
	_hint.add_child(h)
	_font(_key, 18, 800, Color("f6d27a"))
	_font(_what, 18, 500, UiTheme.PAPER)
	h.add_child(_key)
	h.add_child(_what)
	add_child(_hint)


static func _low(c: Control, up: int) -> void:
	c.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	c.grow_horizontal = Control.GROW_DIRECTION_BOTH
	c.grow_vertical = Control.GROW_DIRECTION_BEGIN
	c.offset_bottom = -up
	c.offset_top = -up


static func _font(l: Label, size: int, wght: int, color: Color) -> void:
	l.add_theme_font_override("font", UiTheme.font(wght))
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.75))       # no box, as the words of the Hud and the radio
	l.add_theme_constant_override("outline_size", size / 6 + 3)


## The pictures of the letters, with their dark edge.
func warm(wght: int, size: int) -> void:
	var ts := TextServerManager.get_primary_interface()
	for f: RID in UiTheme.font(wght).get_rids():
		for edge: int in [0, size / 6 + 3]:
			ts.font_render_range(f, Vector2i(size, edge), 32, 126)
			ts.font_render_range(f, Vector2i(size, edge), 0xC0, 0xFF)
		break


## "" hides it.
func say(who: String, text: String) -> void:
	_box.visible = text != ""
	if text != "" and (_text.text != text or _who.text != who):
		_who.text = who
		_text.text = text
		_box.reset_size()


func hint(key: String, what: String) -> void:
	var on := what != "" and not _box.visible
	if on and (_key.text != key or _what.text != what):
		_key.text = key
		_what.text = what
		_hint.reset_size()
	_hint.visible = on
