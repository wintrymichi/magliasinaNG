class_name NeatLine
extends StyleBox
## The frame of a map sheet: paper, a strong line, and a thin one inside it.

const GAP := 7.0
var fill: Color


func _init(pad := Vector2(36, 30), f := UiTheme.SHEET) -> void:
	fill = f
	content_margin_left = pad.x
	content_margin_right = pad.x
	content_margin_top = pad.y
	content_margin_bottom = pad.y


func _draw(to: RID, r: Rect2) -> void:
	if fill.a > 0.0:
		RenderingServer.canvas_item_add_rect(to, r, fill)
	edge(to, r, 3.0)
	edge(to, r.grow(-GAP), 1.0)


static func edge(to: RID, r: Rect2, w: float, c := UiTheme.INK_TEXT) -> void:
	for side: Rect2 in [Rect2(r.position, Vector2(r.size.x, w)), Rect2(r.position.x, r.end.y - w, r.size.x, w),
			Rect2(r.position, Vector2(w, r.size.y)), Rect2(r.end.x - w, r.position.y, w, r.size.y)]:
		RenderingServer.canvas_item_add_rect(to, side, c)
