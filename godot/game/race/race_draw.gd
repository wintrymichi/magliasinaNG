class_name RaceDraw
extends Control
## The road of a race drawn as a map or as its climb. In the menu whole, while driving with the car and the ghost on it.

enum {MAP, CLIMB}

var kind := MAP
var race := {}
var line: RaceLine
var at := -1.0                            ## metres driven, the car's dot
var ghost_at := -1.0
var _shape := PackedVector2Array()
var _made_for := Vector2.ZERO


func _init(k: int, size_px: Vector2) -> void:
	kind = k
	custom_minimum_size = size_px
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func show_race(r: Dictionary, l: RaceLine) -> void:
	race = r
	line = l
	at = -1.0
	ghost_at = -1.0
	_made_for = Vector2.ZERO
	queue_redraw()


func mark(a: float, g: float) -> void:
	# a dot that moved less than a pixel is not drawn again
	if absf(a - at) * size.x > line.length * 0.5 or absf(g - ghost_at) * size.x > line.length * 0.5:
		at = a
		ghost_at = g
		queue_redraw()


func _spot(s: float) -> Vector2:
	if kind == CLIMB:
		var low: float = race.heights.min()
		var high: float = maxf(race.heights.max(), low + 60.0)
		return Vector2(6.0 + (size.x - 12.0) * clampf(s / line.length, 0.0, 1.0),
				size.y - 8.0 - (size.y - 22.0) * (line.height(s) - low) / (high - low))
	var box := Rect2(line.points[0], Vector2.ZERO)
	for p in line.points:
		box = box.expand(p)
	var k := minf((size.x - 28.0) / maxf(box.size.x, 1.0), (size.y - 28.0) / maxf(box.size.y, 1.0))
	var d := (line.point(s) - box.get_center()) * k
	return size / 2.0 + Vector2(d.x, -d.y)


func _draw() -> void:
	if line == null:
		return
	if _made_for != size:
		_made_for = size
		_shape.clear()
		var n := 60 if kind == CLIMB else mini(int(line.length / 8.0), 900)
		for i in n:
			_shape.append(_spot(line.length * i / (n - 1.0)))
	var wide := 3.0 if kind == CLIMB else 3.5
	if kind == CLIMB:
		var under := _shape.duplicate()
		under.append(Vector2(_shape[-1].x, size.y))
		under.append(Vector2(_shape[0].x, size.y))
		draw_colored_polygon(under, Color(UiTheme.SIGN, 0.55))
	draw_polyline(_shape, get_theme_color("font_color", "Label"), wide, true)
	if at >= 0.0 and kind == CLIMB:
		var done := PackedVector2Array()
		for i in _shape.size():
			if line.length * i / (_shape.size() - 1.0) < at:
				done.append(_shape[i])
		done.append(_spot(at))
		if done.size() > 1:
			draw_polyline(done, UiTheme.ORANGE.lightened(0.15), wide + 1.0, true)
	if ghost_at >= 0.0:
		_dot(_spot(ghost_at), Color("7cc4ff"), 5.0)
	if at >= 0.0:
		_dot(_spot(at), UiTheme.ORANGE.lightened(0.15), 6.5)
	else:
		_dot(_shape[0], UiTheme.MARK, 6.0)
		_dot(_shape[-1], UiTheme.SIGN, 6.0)


func _dot(p: Vector2, c: Color, r: float) -> void:
	draw_circle(p, r + 2.0, get_theme_color("font_color", "Label"), true, -1.0, true)
	draw_circle(p, r, c, true, -1.0, true)
