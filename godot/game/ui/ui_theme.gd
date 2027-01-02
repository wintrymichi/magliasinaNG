class_name UiTheme
## Colours, letters and boxes of the interface. Two themes: `sheet()`, a printed map sheet with the yellow of the hiking signs, for the menu
## and the loading screen; `make()`, light letters on dark, for what stands over the moving picture.
## Blue and orange belong to the logo only.

const SHEET := Color("eeefe9")           ## paper, nearly white as the national map's
const INK_TEXT := Color("1c1b18")
const FAINT := Color("5c5a51")           ## second line of a text on paper
const SIGN := Color("f5c400")            ## what is chosen, and the way to go on
const MARK := Color("c8281e")            ## on a map: where you are or go
const CONTOUR := Color("a8743c")
const WOOD := Color("cfdfb8")
const WATER := Color("bfdcea")

const INK := Color("1b1a17")
const PANEL := Color(0.106, 0.102, 0.090, 0.90)
const BLUE := Color("00549b")
const ORANGE := Color("c2410c")
const PAPER := Color("f3f0e8")
const MUTED := Color("bdb9ae")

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


static func box(color: Color, pad := Vector2(16, 9), radius := 0, line := Color.TRANSPARENT, width := 0) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = color
	s.set_corner_radius_all(radius)
	s.border_color = line
	s.set_border_width_all(width)
	s.content_margin_left = pad.x
	s.content_margin_right = pad.x
	s.content_margin_top = pad.y
	s.content_margin_bottom = pad.y
	return s


static func make() -> Theme:
	return _theme(PAPER, MUTED, INK)


static func sheet() -> Theme:
	return _theme(INK_TEXT, FAINT, SHEET)


static func _theme(ink: Color, faint: Color, ground: Color) -> Theme:
	var t := Theme.new()
	t.default_font = font()
	t.default_font_size = 18
	t.set_color("font_color", "Label", ink)
	t.set_type_variation("Muted", "Label")
	t.set_color("font_color", "Muted", faint)
	var line := Color(ink, 0.38)
	for type: String in ["Button", "OptionButton", "LineEdit", "CheckButton"]:
		t.set_stylebox("normal", type, box(Color(ground, 0.0), Vector2(14, 8), 0, line, 1))
		t.set_stylebox("hover", type, box(Color(SIGN, 0.30), Vector2(14, 8), 0, ink, 1))
		t.set_stylebox("pressed", type, box(SIGN, Vector2(14, 8), 0, INK_TEXT, 1))
		t.set_stylebox("hover_pressed", type, box(SIGN, Vector2(14, 8), 0, INK_TEXT, 1))
		t.set_stylebox("disabled", type, box(Color(ground, 0.0), Vector2(14, 8), 0, Color(ink, 0.15), 1))
		t.set_stylebox("focus", type, _ring(ink))
		for c: String in ["font_color", "font_hover_color", "font_focus_color", "icon_normal_color", "icon_hover_color", "icon_focus_color",
				"caret_color"]:
			t.set_color(c, type, ink)
		for c: String in ["font_pressed_color", "font_hover_pressed_color", "icon_pressed_color", "icon_hover_pressed_color"]:
			t.set_color(c, type, INK_TEXT)
		t.set_color("font_disabled_color", type, Color(ink, 0.45))
		t.set_color("font_placeholder_color", type, faint)
	t.set_constant("modulate_arrow", "OptionButton", 1)
	t.set_color("selection_color", "LineEdit", Color(SIGN, 0.6))
	t.set_color("font_selected_color", "LineEdit", INK_TEXT)
	# the entries of the left column and the button to go on: signposts
	t.set_type_variation("Entry", "Button")
	t.set_type_variation("Primary", "Button")
	for v: String in ["Entry", "Primary"]:
		t.set_font("font", v, font(700, 80))
		t.set_font_size("font_size", v, 25)
		t.set_stylebox("focus", v, SignPlate.new(Color(ink, 0.0), ink, 3.0))
	t.set_stylebox("normal", "Entry", SignPlate.new(Color(ink, 0.0), Color(ink, 0.0)))
	t.set_stylebox("hover", "Entry", SignPlate.new(Color(ink, 0.0), Color(ink, 0.5)))
	for s: String in ["pressed", "hover_pressed"]:
		t.set_stylebox(s, "Entry", SignPlate.new(ink, ink))
		t.set_color("font_%s_color" % s, "Entry", ground)
	t.set_stylebox("normal", "Primary", SignPlate.new(SIGN, INK_TEXT))
	t.set_stylebox("hover", "Primary", SignPlate.new(SIGN.lightened(0.35), INK_TEXT))
	t.set_stylebox("pressed", "Primary", SignPlate.new(SIGN.darkened(0.12), INK_TEXT))
	for c: String in ["font_color", "font_hover_color", "font_focus_color", "font_pressed_color"]:
		t.set_color(c, "Primary", INK_TEXT)
	t.set_font("font", "Primary", font(850, 80))
	t.set_font_size("font_size", "Primary", 30)
	# lists that open, hints
	t.set_stylebox("panel", "PopupMenu", box(ground, Vector2(6, 6), 0, ink, 2))
	t.set_stylebox("hover", "PopupMenu", box(SIGN, Vector2(8, 4)))
	t.set_color("font_color", "PopupMenu", ink)
	t.set_color("font_hover_color", "PopupMenu", INK_TEXT)
	t.set_constant("v_separation", "PopupMenu", 10)
	t.set_stylebox("panel", "TooltipPanel", box(ground, Vector2(8, 4), 0, ink, 1))
	t.set_color("font_color", "TooltipLabel", ink)
	t.set_stylebox("slider", "HSlider", box(Color(ink, 0.22), Vector2(0, 2)))
	t.set_stylebox("grabber_area", "HSlider", box(ink, Vector2(0, 2)))
	t.set_stylebox("grabber_area_highlight", "HSlider", box(ink, Vector2(0, 2)))
	var knob := _knob(ink)
	for i: String in ["grabber", "grabber_highlight", "grabber_disabled"]:
		t.set_icon(i, "HSlider", knob)
	t.set_stylebox("scroll", "VScrollBar", box(Color(ink, 0.10), Vector2(3, 0)))
	t.set_stylebox("grabber", "VScrollBar", box(Color(ink, 0.55), Vector2(3, 0)))
	t.set_stylebox("grabber_highlight", "VScrollBar", box(ink, Vector2(3, 0)))
	t.set_stylebox("grabber_pressed", "VScrollBar", box(ink, Vector2(3, 0)))
	t.set_color("default_color", "RichTextLabel", ink)
	t.set_color("selection_color", "RichTextLabel", Color(SIGN, 0.6))
	return t


static func _ring(ink: Color) -> StyleBoxFlat:
	var s := box(Color.TRANSPARENT, Vector2(14, 8), 0, ink, 3)
	s.draw_center = false
	return s


## The knob of a slider: a yellow upright plate with an ink edge.
static func _knob(ink: Color) -> Texture2D:
	var i := Image.create(14, 30, false, Image.FORMAT_RGBA8)
	i.fill(ink)
	i.fill_rect(Rect2i(2, 2, 10, 26), SIGN)
	return ImageTexture.create_from_image(i)


## Colours PAPER and MUTED mean "the theme's first and second colour", which on paper are dark.
static func label(text: String, size := 18, wght := 500, color := PAPER, wdth := 100) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font(wght, wdth))
	l.add_theme_font_size_override("font_size", size)
	if color == MUTED:
		l.theme_type_variation = "Muted"
	elif color != PAPER:
		l.add_theme_color_override("font_color", color)
	return l


static func margins(px: int) -> MarginContainer:
	var m := MarginContainer.new()
	for s: String in ["left", "right", "top", "bottom"]:
		m.add_theme_constant_override("margin_" + s, px)
	return m
