class_name UiTheme
## Colours, letters and boxes of the menu and the loading screen: Swiss road signs on dark ground, as the logo.

const INK := Color("101a22")
const PANEL := Color(0.063, 0.102, 0.133, 0.90)
const BLUE := Color("00549b")
const ORANGE := Color("c2410c")
const PAPER := Color("f3f0e8")
const MUTED := Color("a9b7c2")
const LINE := Color(1, 1, 1, 0.14)

static var _fonts := {}


static func font(wght := 500, wdth := 100) -> Font:
	var k := Vector2i(wght, wdth)
	if not _fonts.has(k):
		var ts := TextServerManager.get_primary_interface()
		var f := FontVariation.new()
		f.base_font = preload("res://ui/fonts/archivo.woff2")
		f.variation_opentype = {ts.name_to_tag("wght"): wght, ts.name_to_tag("wdth"): wdth}
		f.fallbacks = [ThemeDB.fallback_font]
		_fonts[k] = f
	return _fonts[k]


static func box(color: Color, pad := Vector2(16, 9), radius := 5) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = color
	s.set_corner_radius_all(radius)
	s.content_margin_left = pad.x
	s.content_margin_right = pad.x
	s.content_margin_top = pad.y
	s.content_margin_bottom = pad.y
	return s


static func make() -> Theme:
	var t := Theme.new()
	t.default_font = font()
	t.default_font_size = 18
	t.set_color("font_color", "Label", PAPER)
	for type: String in ["Button", "OptionButton", "LineEdit"]:
		t.set_stylebox("normal", type, box(Color(1, 1, 1, 0.07)))
		t.set_stylebox("hover", type, box(Color(1, 1, 1, 0.16)))
		t.set_stylebox("pressed", type, box(BLUE))
		t.set_stylebox("disabled", type, box(Color(1, 1, 1, 0.03)))
		var ring := box(Color.TRANSPARENT)
		ring.draw_center = false
		ring.border_color = PAPER
		ring.set_border_width_all(2)
		t.set_stylebox("focus", type, ring)
		for c: String in ["font_color", "font_hover_color", "font_focus_color", "font_pressed_color",
				"font_hover_pressed_color"]:
			t.set_color(c, type, PAPER)
	# the entries of the left column
	t.set_type_variation("Entry", "Button")
	t.set_stylebox("normal", "Entry", box(Color.TRANSPARENT, Vector2(18, 11)))
	t.set_stylebox("hover", "Entry", box(Color(1, 1, 1, 0.10), Vector2(18, 11)))
	t.set_stylebox("pressed", "Entry", box(BLUE, Vector2(18, 11)))
	t.set_stylebox("hover_pressed", "Entry", box(BLUE, Vector2(18, 11)))
	t.set_font("font", "Entry", font(650))
	t.set_font_size("font_size", "Entry", 22)
	t.set_type_variation("Primary", "Entry")
	t.set_stylebox("normal", "Primary", box(ORANGE, Vector2(18, 13)))
	t.set_stylebox("hover", "Primary", box(ORANGE.lightened(0.12), Vector2(18, 13)))
	t.set_stylebox("pressed", "Primary", box(ORANGE.darkened(0.15), Vector2(18, 13)))
	t.set_font("font", "Primary", font(800))
	var groove := box(Color(1, 1, 1, 0.18), Vector2(0, 3), 3)
	t.set_stylebox("slider", "HSlider", groove)
	t.set_stylebox("grabber_area", "HSlider", box(BLUE.lightened(0.25), Vector2(0, 3), 3))
	t.set_stylebox("grabber_area_highlight", "HSlider", box(BLUE.lightened(0.4), Vector2(0, 3), 3))
	return t


static func label(text: String, size := 18, wght := 500, color := PAPER) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font(wght))
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	return l


static func margins(px: int) -> MarginContainer:
	var m := MarginContainer.new()
	for s: String in ["left", "right", "top", "bottom"]:
		m.add_theme_constant_override("margin_" + s, px)
	return m
