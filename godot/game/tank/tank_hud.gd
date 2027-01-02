class_name TankHud
extends CanvasLayer
## Speed, the turret seen from above, the sight: a cross where the player looks, a ring where the gun really points, and round it the time
## until the next shell is loaded. Through the gunner's sight also its own marks.

const PALE := Color(0.93, 0.94, 0.90, 0.95)
const WARM := Color(1.0, 0.62, 0.22, 0.95)
const SHADE := Color(0, 0, 0, 0.5)

var tank: Tank
var _view := Control.new()
var _font: Font


func _init(t: Tank) -> void:
	tank = t
	layer = 0


func _ready() -> void:
	_font = UiTheme.font(650)
	_view.set_anchors_preset(Control.PRESET_FULL_RECT)
	_view.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_view.draw.connect(_draw_all)
	add_child(_view)


func update() -> void:
	_view.queue_redraw()


func _text(at: Vector2, what: String, size: float, align := HORIZONTAL_ALIGNMENT_RIGHT, c := PALE) -> void:
	var px := roundi(size)
	var w := _font.get_string_size(what, HORIZONTAL_ALIGNMENT_LEFT, -1, px).x
	var x := at.x - (w if align == HORIZONTAL_ALIGNMENT_RIGHT else (w / 2.0 if align == HORIZONTAL_ALIGNMENT_CENTER else 0.0))
	var p := Vector2(x, at.y).round()
	_view.draw_string_outline(_font, p, what, HORIZONTAL_ALIGNMENT_LEFT, -1, px, maxi(px / 5, 3), Color(0, 0, 0, 0.6))
	_view.draw_string(_font, p, what, HORIZONTAL_ALIGNMENT_LEFT, -1, px, c)


func _line(a: Vector2, b: Vector2, wide: float, c := PALE) -> void:
	_view.draw_line(a, b, SHADE, wide + 2.5, true)
	_view.draw_line(a, b, c, wide, true)


func _draw_all() -> void:
	if not tank.on:
		return
	var size := _view.size
	var s := size.y / 1080.0
	var mid := size / 2.0
	if tank.view == Tank.SCOPE:
		_scope(size, s)
	_numbers(size, s)
	var gun := tank.gun
	# the cross of the eye
	for d: Vector2 in [Vector2.LEFT, Vector2.RIGHT, Vector2.UP, Vector2.DOWN]:
		_line(mid + d * 5.0 * s, mid + d * 13.0 * s, 1.6 * s)
	# the ring of the gun
	var cam := tank.game.camera
	var m := gun.muzzle(tank.body.global_transform)
	var far := gun.goes_to if gun.goes_to.is_finite() else m.origin - m.basis.z * 900.0
	if cam.is_position_behind(far):
		return
	var p := cam.unproject_position(far) * size / Vector2(cam.get_viewport().get_visible_rect().size)
	if tank.view == Tank.SCOPE and p.distance_to(mid) < 6.0 * s:
		p = mid
	var r := 26.0 * s
	var loaded := 1.0 - gun.ready_in / TankGun.LOADS_S
	_view.draw_arc(p, r, 0, TAU, 48, SHADE, 4.5 * s, true)
	if loaded < 1.0:
		_view.draw_arc(p, r, -PI / 2.0, -PI / 2.0 + TAU * loaded, 48, WARM, 2.5 * s, true)
	else:
		_view.draw_arc(p, r, 0, TAU, 48, PALE, 2.0 * s, true)
	if gun.hit_s < 0.35:
		for d: Vector2 in [Vector2(1, 1), Vector2(-1, 1), Vector2(1, -1), Vector2(-1, -1)]:
			_line(p + d * 11.0 * s, p + d * 19.0 * s, 2.2 * s, WARM)
	if gun.goes_to.is_finite():
		_text(p + Vector2(r + 10.0 * s, 6.0 * s), "%d m" % (roundi(far.distance_to(m.origin) / 5.0) * 5), 17.0 * s, HORIZONTAL_ALIGNMENT_LEFT)


func _numbers(size: Vector2, s: float) -> void:
	var c := Vector2(size.x - 92.0 * s, size.y - 150.0 * s)
	_text(Vector2(size.x - 28.0 * s, size.y - 34.0 * s), "%d km/h" % roundi(absf(tank.game.car.speed) * 3.6), 46.0 * s)
	# hull and turret from above, the top is where the player looks
	var look := atan2(-tank.gun.want.x, -tank.gun.want.z)
	var hull := tank.body.global_rotation.y - look
	var turret := hull + tank.gun.yaw
	var h := Transform2D(-hull, c)
	var body := PackedVector2Array()
	for q: Vector2 in [Vector2(-15, 30), Vector2(-15, -24), Vector2(-10, -31), Vector2(10, -31), Vector2(15, -24), Vector2(15, 30)]:
		body.append(h * (q * s))
	_view.draw_colored_polygon(body, Color(0.05, 0.05, 0.05, 0.45))
	body.append(body[0])
	_view.draw_polyline(body, PALE, 1.8 * s, true)
	var t := Transform2D(-turret, c + h.basis_xform(Vector2(0, 2) * s))
	_line(t * Vector2.ZERO, t * (Vector2(0, -44) * s), 3.0 * s)
	_view.draw_circle(t * Vector2.ZERO, 9.5 * s, PALE)


## The gunner's eyepiece: dark round the picture, a fine scale for height and sides.
func _scope(size: Vector2, s: float) -> void:
	var mid := size / 2.0
	var r := size.y * 0.47
	var ring := PackedVector2Array()
	var edge := PackedVector2Array()
	for i in 65:
		var d := Vector2.from_angle(TAU * i / 64.0)
		ring.append(mid + d * r)
		edge.append(mid + d * size.length())
	for i in 64:
		_view.draw_colored_polygon(PackedVector2Array([ring[i], ring[i + 1], edge[i + 1], edge[i]]), Color(0, 0, 0, 0.94))
	_view.draw_arc(mid, r, 0, TAU, 96, Color(0, 0, 0, 0.7), 14.0 * s, true)
	var thin := Color(0.03, 0.03, 0.03, 0.85)
	for side: float in [-1.0, 1.0]:
		_view.draw_line(mid + Vector2(side * 60.0 * s, 0), mid + Vector2(side * r * 0.72, 0), thin, 1.6 * s, true)
		for i in range(2, 9):
			var x := side * i * 40.0 * s
			_view.draw_line(mid + Vector2(x, -7.0 * s if i % 2 else -12.0 * s), mid + Vector2(x, 0), thin, 1.6 * s, true)
	_view.draw_line(mid + Vector2(0, 46.0 * s), mid + Vector2(0, r * 0.72), thin, 1.6 * s, true)
	for i in range(1, 7):
		var w := 11.0 * s if i % 2 else 20.0 * s
		_view.draw_line(mid + Vector2(-w, (46.0 + i * 42.0) * s), mid + Vector2(w, (46.0 + i * 42.0) * s), thin, 1.6 * s, true)
