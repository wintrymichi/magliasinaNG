class_name MapStyle
## The look of everything on the map, agreed with the menu: a printed Swiss map sheet. Nearly white paper, black, thin lines, square corners.
## Red only for what is marked on the map, yellow with a pointed end (the signposts of the hiking paths) for what one can press, blue only
## where the thing is blue in the street too: the plate with the house number.

const PAPER := Color("eeefe9")
const PAPER_DARK := Color("dcded4")
const INK := Color("1c1b18")
const SOFT := Color("66655d")
const BROWN := Color("a8743c")
const SIGN := Color("f5c400")
const RED := Color("c8281e")
const ENAMEL := Color("0f3f86")
const WHITE := Color("fbf8f0")


## Paper with a thin black line, as the edge of a sheet.
static func paper(pad := Vector2(14, 10), line := 1, fill := PAPER) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = fill
	s.border_color = INK
	s.set_border_width_all(line)
	s.content_margin_left = pad.x
	s.content_margin_right = pad.x
	s.content_margin_top = pad.y
	s.content_margin_bottom = pad.y
	s.anti_aliasing = false
	return s


static func theme() -> Theme:
	var t := Theme.new()
	t.default_font = UiTheme.font(500, 92)
	t.default_font_size = 18
	t.set_color("font_color", "Label", INK)
	var none := StyleBoxEmpty.new()
	for type: String in ["Button", "LineEdit"]:
		t.set_stylebox("normal", type, paper(Vector2(14, 9)))
		t.set_stylebox("hover", type, paper(Vector2(14, 9), 1, WHITE))
		t.set_stylebox("pressed", type, paper(Vector2(14, 9), 1, PAPER_DARK))
		t.set_stylebox("focus", type, _ring())
		for c: String in ["font_color", "font_hover_color", "font_focus_color", "font_pressed_color", "font_hover_pressed_color", "caret_color"]:
			t.set_color(c, type, INK)
	t.set_color("font_placeholder_color", "LineEdit", SOFT)
	t.set_color("selection_color", "LineEdit", Color(BROWN, 0.35))
	t.set_color("clear_button_color", "LineEdit", SOFT)
	t.set_color("clear_button_color_pressed", "LineEdit", INK)
	# a line of the index
	t.set_type_variation("IndexRow", "Button")
	t.set_stylebox("normal", "IndexRow", none)
	for s: String in ["hover", "pressed", "focus"]:
		var b := paper(Vector2.ZERO, 0, PAPER_DARK)
		b.border_color = SIGN
		b.border_width_left = 6
		t.set_stylebox(s, "IndexRow", b)
	return t


static func _ring() -> StyleBoxFlat:
	var r := paper(Vector2(14, 9), 2)
	r.draw_center = false
	r.border_color = INK
	return r


static func label(text: String, size := 18, wght := 500, color := INK, wdth := 92) -> Label:
	var l := UiTheme.label(text, size, wght, color)
	l.add_theme_font_override("font", UiTheme.font(wght, wdth))
	return l


## The plate beside the door: white letters on blue enamel. `at` is the middle; returns what it covers.
static func plate(on: CanvasItem, at: Vector2, text: String, size := 16) -> Rect2:
	var f := UiTheme.font(700, 88)
	var w := f.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x
	var r := Rect2(at - Vector2(w / 2.0 + size * 0.5, size * 0.72), Vector2(w + size, size * 1.44)).abs()
	on.draw_rect(r, ENAMEL)
	on.draw_rect(r.grow(-size * 0.11), WHITE, false, maxf(1.0, size * 0.07), true)
	on.draw_string(f, Vector2(r.position.x + size * 0.5, at.y + size * 0.36), text, HORIZONTAL_ALIGNMENT_LEFT, -1, size, WHITE)
	return r


## The car, seen from above, pointing to `turn` (0 is up). Red with a white edge, so that it stands out on every colour of the map.
static func car(on: CanvasItem, at: Vector2, turn: float, size := 13.0) -> void:
	var shape := PackedVector2Array([Vector2(0, -1.25), Vector2(0.85, 0.95), Vector2(0, 0.5), Vector2(-0.85, 0.95)])
	for i in shape.size():
		shape[i] = at + shape[i].rotated(turn) * size
	var edge := shape.duplicate()
	edge.append(shape[0])
	on.draw_polyline(edge, WHITE, size * 0.5, true)
	on.draw_colored_polygon(shape, RED)
	on.draw_polyline(edge, INK, 1.2, true)
