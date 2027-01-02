class_name JetHud
extends CanvasLayer
## The numbers of the flight. From outside: speed, height, engine and compass at the lower edge. From the nose and from the seat:
## the pilot's lines over the picture, horizon and climb ladder in their true places.

const GREEN := Color(0.45, 1.0, 0.62, 0.95)
const DARK := Color(0, 0, 0, 0.45)
const RED := Color(1.0, 0.33, 0.24)

var jet: Jet
var _view := Control.new()
var _crash := Label.new()
var _t := Transform3D.IDENTITY
var _font: Font
var _blink := 0.0


func _init(j: Jet) -> void:
	jet = j
	layer = 0


func _ready() -> void:
	_font = UiTheme.font(650)
	_view.set_anchors_preset(Control.PRESET_FULL_RECT)
	_view.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_view.draw.connect(_draw_all)
	add_child(_view)


func tell_crash(why: String) -> void:
	jet.game.hud.message(why)


func update(t: Transform3D, dt: float) -> void:
	_t = t
	_blink = fmod(_blink + dt, 0.5)
	_view.queue_redraw()


func _draw_all() -> void:
	if jet.over > 0.0 or not jet.on:
		return
	var s := _view.size.y / 1080.0
	if jet.game.camera.mode > 0 and not (Input.is_action_pressed("look_back") and not jet.game.testing):
		_ladder(s)
		_pilots_numbers(s)
	else:
		_numbers(s)
	_sight(s)
	_warnings(s)


func _text(at: Vector2, what: String, size: float, c := Color.WHITE, align := HORIZONTAL_ALIGNMENT_CENTER) -> void:
	var px := roundi(size)
	var w := _font.get_string_size(what, HORIZONTAL_ALIGNMENT_LEFT, -1, px).x
	var x := at.x - (w / 2.0 if align == HORIZONTAL_ALIGNMENT_CENTER else (w if align == HORIZONTAL_ALIGNMENT_RIGHT else 0.0))
	var p := Vector2(x, at.y).round()
	_view.draw_string_outline(_font, p, what, HORIZONTAL_ALIGNMENT_LEFT, -1, px, maxi(px / 5, 3), Color(0, 0, 0, 0.6 * c.a))
	_view.draw_string(_font, p, what, HORIZONTAL_ALIGNMENT_LEFT, -1, px, c)


func _numbers(s: float) -> void:
	var f := jet.flight
	var mid := _view.size.x / 2.0
	var low := _view.size.y - 58.0 * s
	var c := Color(0.96, 0.97, 0.95)
	# speed on the left, height on the right, as the pilots have them
	_text(Vector2(mid - 250 * s, low), "%d" % roundi(f.speed * 3.6), 50 * s, c, HORIZONTAL_ALIGNMENT_RIGHT)
	_text(Vector2(mid - 240 * s, low), "km/h", 20 * s, Color(c, 0.8), HORIZONTAL_ALIGNMENT_LEFT)
	_text(Vector2(mid + 330 * s, low), "%d" % roundi(_t.origin.y), 50 * s, c, HORIZONTAL_ALIGNMENT_RIGHT)
	_text(Vector2(mid + 340 * s, low), "m", 20 * s, Color(c, 0.8), HORIZONTAL_ALIGNMENT_LEFT)
	_text(Vector2(mid + 340 * s, low + 28 * s), "%d m dal suolo" % maxi(roundi(jet.above), 0), 18 * s, Color(c, 0.85), HORIZONTAL_ALIGNMENT_RIGHT)
	_text(Vector2(mid - 240 * s, low + 28 * s), "%.1f g" % f.load, 18 * s, Color(c, 0.85), HORIZONTAL_ALIGNMENT_RIGHT)
	# engine
	var r := Rect2(mid - 130 * s, low - 14 * s, 260 * s, 12 * s)
	_view.draw_rect(r.grow(2 * s), DARK)
	_view.draw_rect(Rect2(r.position, Vector2(r.size.x * f.engine, r.size.y)), Color(0.93, 0.94, 0.92).lerp(Color(1.0, 0.5, 0.15), f.heat))
	var x := r.position.x + r.size.x * f.throttle
	_view.draw_line(Vector2(x, r.position.y - 5 * s), Vector2(x, r.end.y + 5 * s), Color.WHITE, 3 * s)
	_text(Vector2(mid, low + 24 * s), "POSTBRUCIATORE" if f.heat > 0.1 else "Motore %d %%" % roundi(f.engine * 100), 18 * s, Color(1.0, 0.68, 0.3) if f.heat > 0.1 else c)
	_text(Vector2(mid, low + 48 * s), "   ".join(_states()), 15 * s, Color(c, 0.75))
	_compass(s, mid, low - 40 * s, Color.WHITE)


func _states() -> PackedStringArray:
	var f := jet.flight
	var bits := PackedStringArray()
	if f.gear > 0.0:
		bits.append("CARRELLO" if f.gear >= 1.0 else "CARRELLO...")
	if f.brake:
		bits.append("FRENO")
	if jet.smoke:
		bits.append("FUMO")
	bits.append("ASSISTITO" if f.assist else "LIBERO")
	return bits


## In the pilot's lines, so that nothing covers the screens of the cockpit.
func _pilots_numbers(s: float) -> void:
	var f := jet.flight
	var mid := _view.size.x / 2.0
	var y := _view.size.y * 0.47
	for k: Array in [[mid - 290 * s, "%d" % roundi(f.speed * 3.6), "km/h"], [mid + 290 * s, "%d" % roundi(_t.origin.y), "m"]]:
		_view.draw_rect(Rect2(k[0] - 62 * s, y - 27 * s, 124 * s, 36 * s), Color(GREEN, 0.8), false, 2 * s)
		_text(Vector2(k[0], y), k[1], 28 * s, GREEN)
		_text(Vector2(k[0], y - 34 * s), k[2], 15 * s, GREEN)
	_text(Vector2(mid - 290 * s, y + 32 * s), "POSTBRUCIATORE" if f.heat > 0.1 else "Motore %d %%" % roundi(f.engine * 100), 17 * s, GREEN)
	_text(Vector2(mid - 290 * s, y + 56 * s), "%.1f g" % f.load, 17 * s, GREEN)
	_text(Vector2(mid + 290 * s, y + 32 * s), "%d m dal suolo" % maxi(roundi(jet.above), 0), 17 * s, GREEN)
	var i := 0
	for b in _states():
		_text(Vector2(mid + 290 * s, y + (56 + 22 * i) * s), b, 15 * s, GREEN)
		i += 1
	_compass(s, mid, _view.size.y * 0.13, GREEN)


func _compass(s: float, mid: float, y: float, c: Color) -> void:
	var head := rad_to_deg(-_t.basis.get_euler().y)
	const NAMES := {0: "N", 45: "NE", 90: "E", 135: "SE", 180: "S", 225: "SO", 270: "O", 315: "NO"}
	for d in range(0, 360, 15):
		var off := wrapf(d - head, -180.0, 180.0)
		if absf(off) > 48.0:
			continue
		var x := mid + off * 2.7 * s
		var a := 1.0 - pow(absf(off) / 48.0, 2.0)
		if NAMES.has(d):
			_text(Vector2(x, y), NAMES[d], 17 * s, Color(c, a))
		else:
			_view.draw_line(Vector2(x, y - 10 * s), Vector2(x, y - 3 * s), Color(c, 0.7 * a), 2 * s)
	# the way home
	var home := WorldOrigin.to_scene(Jet.RUNWAY.tile, Jet.RUNWAY.p) - _t.origin
	home.y = 0.0
	if jet.above > 60.0 and home.length() > 2500.0:
		var off := wrapf(rad_to_deg(atan2(home.x, -home.z)) - head, -180.0, 180.0)
		var x := mid + clampf(off, -48.0, 48.0) * 2.7 * s
		_text(Vector2(x, y - 24 * s), ("< " if off < -48.0 else "") + "Agno %d km" % roundi(home.length() / 1000.0) + (" >" if off > 48.0 else ""), 16 * s, Color(1.0, 0.8, 0.35))
	_view.draw_line(Vector2(mid, y + 4 * s), Vector2(mid, y + 11 * s), c, 3 * s)


## Where a direction of the world is on the screen, INF behind the camera.
func _spot(dir: Vector3) -> Vector2:
	var cam := jet.game.camera
	var p := cam.global_position + dir * 1000.0
	return Vector2.INF if cam.is_position_behind(p) else cam.unproject_position(p)


func _line(a: Vector2, b: Vector2, w: float) -> void:
	_view.draw_line(a, b, Color(0, 0, 0, 0.35), w * 2.2, true)
	_view.draw_line(a, b, GREEN, w, true)


func _ladder(s: float) -> void:
	var nose := -_t.basis.z
	var yaw := atan2(-nose.x, -nose.z)
	var flat := Basis(Vector3.UP, yaw)
	var pitch := rad_to_deg(asin(clampf(nose.y, -1.0, 1.0)))
	var w := 2.0 * s
	var middle := _spot(nose)
	if middle == Vector2.INF:
		return
	var reach := _view.size.y * 0.33
	for d in range(-90, 91, 10):
		if absf(d - pitch) > 24.0:
			continue
		var out := 14.0 if d == 0 else 5.5
		var gap := 2.2
		var e := deg_to_rad(d)
		for k: float in [-1.0, 1.0]:
			var a := _spot(flat * Basis(Vector3.UP, -k * deg_to_rad(gap)) * Basis(Vector3.RIGHT, e) * Vector3.FORWARD)
			var b := _spot(flat * Basis(Vector3.UP, -k * deg_to_rad(out)) * Basis(Vector3.RIGHT, e) * Vector3.FORWARD)
			if a == Vector2.INF or b == Vector2.INF or a.distance_to(middle) > reach:
				continue
			if d >= 0:
				_line(a, b, w)
			else:                               # below the horizon: broken lines
				for i in 3:
					_line(a.lerp(b, i / 3.0), a.lerp(b, i / 3.0 + 0.2), w)
			if d != 0:
				_text(b + (b - a).normalized() * 18 * s + Vector2(0, 6 * s), str(absi(d)), 16 * s, GREEN)
	# where the nose points, and where the jet really goes
	_line(middle + Vector2(-16, 0) * s, middle + Vector2(-5, 0) * s, w)
	_line(middle + Vector2(5, 0) * s, middle + Vector2(16, 0) * s, w)
	_line(middle + Vector2(0, -12) * s, middle + Vector2(0, -4) * s, w)
	if jet.flight.speed > 15.0:
		var p := _spot(jet.game.car.linear_velocity.normalized())
		if p != Vector2.INF:
			_view.draw_arc(p, 10 * s, 0, TAU, 24, GREEN, w, true)
			_line(p + Vector2(-24, 0) * s, p + Vector2(-10, 0) * s, w)
			_line(p + Vector2(10, 0) * s, p + Vector2(24, 0) * s, w)
			_line(p + Vector2(0, -20) * s, p + Vector2(0, -10) * s, w)


## Where the cannon's rounds go: on the place that they would hit, or far ahead. A cross for a moment when a car was hit.
func _sight(s: float) -> void:
	if jet.flight.on_wheels > 0 and not jet.gun.fires:
		return
	var way := (-_t.basis.z * JetGun.SPEED + jet.game.car.linear_velocity).normalized()
	var at := jet.gun.aim if jet.gun.aim.is_finite() else _t * Jet.NOSE + way * 1500.0
	var cam := _view.get_viewport().get_camera_3d()
	if cam == null or cam.is_position_behind(at):
		return
	var p := cam.unproject_position(at)
	var close := jet.gun.aim.is_finite() and at.distance_to(_t.origin) < 1500.0
	var c := Color(1.0, 0.45, 0.25) if close else Color(0.95, 0.97, 0.94, 0.85)
	var r := 17.0 * s
	_view.draw_arc(p, r, 0, TAU, 40, Color(0, 0, 0, 0.45), 5 * s, true)
	_view.draw_arc(p, r, 0, TAU, 40, c, 2.5 * s, true)
	_view.draw_circle(p, 2.6 * s, c)
	for k in 4:
		var d := Vector2.RIGHT.rotated(k * PI / 2.0)
		_view.draw_line(p + d * r, p + d * (r + 8 * s), c, 2.5 * s, true)
	var hit := 1.0 - (jet.gun.clock - jet.gun.hit_at) / 0.25
	if hit > 0.0:
		for k in 4:
			var d := Vector2.RIGHT.rotated(k * PI / 2.0 + PI / 4.0)
			_view.draw_line(p + d * 8 * s, p + d * 24 * s, Color(1, 0.25, 0.15, hit), 4 * s, true)


func _warnings(s: float) -> void:
	var f := jet.flight
	var what := ""
	if f.pull_up:
		what = "TIRA SU"
	elif f.stall:
		what = "STALLO: muso giù e più motore"
	elif f.on_wheels == 0 and f.gear < 1.0 and jet.above < 60.0 and f.speed < 100.0 and not f.gear_down:
		what = "CARRELLO DENTRO"
	if what and _blink < 0.35:
		_text(Vector2(_view.size.x / 2.0, _view.size.y * 0.30), what, 38 * s, RED)
