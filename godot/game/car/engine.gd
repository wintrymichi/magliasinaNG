class_name CarEngine
extends RefCounted
## Engine, clutch and gearbox of a front-wheel-drive car.

const CURVE: Array[Vector2] = [Vector2(0, 90), Vector2(1000, 150), Vector2(2000, 245), Vector2(3500, 262),
		Vector2(5000, 250), Vector2(6200, 215), Vector2(6900, 150), Vector2(7200, 0)]
const GEARS: Array[float] = [3.62, 2.12, 1.45, 1.09, 0.87, 0.72]
const REVERSE := -3.4
const FINAL := 3.9
const IDLE := 850.0
const LIMIT := 6900.0
const INERTIA := 0.16
const CLUTCH_NM := 420.0
const SHIFT_S := 0.22

var rpm := IDLE
var gear := 1                  ## -1 reverse, 0 neutral, 1...
var automatic := true
var throttle := 0.0
var shifting := 0.0            ## seconds left of the shift
var _next := 1
var _since := 9.0


static func torque_at(r: float) -> float:
	for i in range(1, CURVE.size()):
		if r <= CURVE[i].x:
			return lerpf(CURVE[i - 1].y, CURVE[i].y, (r - CURVE[i - 1].x) / (CURVE[i].x - CURVE[i - 1].x))
	return 0.0


func ratio(g := gear) -> float:
	if g == 0:
		return 0.0
	return (REVERSE if g < 0 else GEARS[g - 1]) * FINAL


func shift_to(g: int) -> void:
	g = clampi(g, -1, GEARS.size())
	if g != gear and shifting <= 0.0:
		_next = g
		gear = 0
		shifting = SHIFT_S if g > 0 else 0.1


## Once per physics step. `wheel_spin`: mean of the driven wheels; `grip_ok`: they are not spinning freely.
func update(dt: float, wheel_spin: float, grip_ok: bool) -> void:
	_since += dt
	if shifting > 0.0:
		shifting -= dt
		if shifting <= 0.0:
			gear = _next
			_since = 0.0
		return
	if not automatic or gear < 1 or _since < 0.5 or not grip_ok:
		return
	var r := wheel_spin * ratio() * 30.0 / PI
	var up := lerpf(2500.0, 6500.0, throttle)
	if gear < GEARS.size() and r > up:
		shift_to(gear + 1)
	elif gear > 1:
		var low := wheel_spin * ratio(gear - 1) * 30.0 / PI
		if low < lerpf(1700.0, 5000.0, throttle):
			shift_to(gear - 1)


## One substep: torque on each driven wheel.
func step(dt: float, wheel_spin: float, wheel_inertia: float) -> float:
	var w := rpm * PI / 30.0
	var t := torque_at(rpm) * throttle if rpm < LIMIT else 0.0
	t -= (12.0 + rpm * 0.006) * (1.0 - throttle)
	if rpm < IDLE:
		t += (IDLE - rpm) * 0.8
	var out := 0.0
	var k := ratio()
	if k != 0.0:
		var wg := wheel_spin * k
		# the clutch opens by itself near the idle speed
		var bite := smoothstep(IDLE * 0.95, IDLE * 2.0, rpm) if absf(wg) * 30.0 / PI < IDLE * 1.6 else 1.0
		var both := 1.0 / (dt * (1.0 / INERTIA + k * k / (2.0 * wheel_inertia)))
		out = clampf((w - wg) * both * 0.7, -CLUTCH_NM * bite, CLUTCH_NM * bite)
	w += (t - out) / INERTIA * dt
	rpm = maxf(w * 30.0 / PI, 300.0)
	return out * k * 0.5 * 0.94
