class_name SignPlate
extends StyleBox
## The plate of a hiking signpost, with its point to the right.

var fill: Color
var line: Color
var wide: float


func _init(f := Color.TRANSPARENT, l := Color.TRANSPARENT, w := 1.5) -> void:
	fill = f
	line = l
	wide = w
	content_margin_left = 18
	content_margin_right = 30
	content_margin_top = 7
	content_margin_bottom = 7


func _draw(to: RID, r: Rect2) -> void:
	r = r.grow(-wide / 2.0)
	var tip := r.size.y * 0.42
	var p := PackedVector2Array([r.position, Vector2(r.end.x - tip, r.position.y), Vector2(r.end.x, r.get_center().y),
			Vector2(r.end.x - tip, r.end.y), Vector2(r.position.x, r.end.y)])
	if fill.a > 0.0:
		RenderingServer.canvas_item_add_polygon(to, p, PackedColorArray([fill]))
	if line.a > 0.0:
		p.append(p[0])
		p.append(p[1])                       # the corner where it closes
		RenderingServer.canvas_item_add_polyline(to, p, PackedColorArray([line]), wide, true)
