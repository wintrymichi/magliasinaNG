class_name CarEngine
extends RefCounted
## Engine with turbo lag, clutch and gearbox. It gives one torque for all driven wheels; car.gd shares it out.

## A shift is over and `gear` is in; `down` if it was a lower one.
signal shifted(gear: int, down: bool)

const KICKDOWN := 0.85         ## gas from which the automatic looks for the most power

var spec: CarSpec
var rpm := 850.0
var gear := 1                  ## -1 reverse, 0 neutral, 1...
var automatic := true
var throttle := 0.0
var boost := 0.0               ## 0...1
var load := 0.0                ## torque now over the most it can give; negative: the car pushes the engine
var cut := false               ## the rev limiter holds the fuel
var shifting := 0.0            ## seconds left of the shift
var _next := 1
var _from := 1
var _since := 9.0


func _init(s: CarSpec) -> void:
	spec = s
	rpm = s.idle


func torque_at(r: float) -> float:
	var c := spec.curve
	for i in range(1, c.size()):
		if r <= c[i].x:
			return lerpf(c[i - 1].y, c[i].y, (r - c[i - 1].x) / (c[i].x - c[i - 1].x))
	return 0.0


func ratio(g := gear) -> float:
	if g == 0:
		return 0.0
	return (spec.reverse if g < 0 else spec.gears[g - 1]) * spec.final_drive


## Revs that the wheels would give the engine in gear `g`.
func rpm_in(g: int, shaft: float) -> float:
	return shaft * ratio(g) * 30.0 / PI


func shift_to(g: int) -> void:
	g = clampi(g, -1, spec.gears.size())
	if g != gear and shifting <= 0.0:
		_next = g
		_from = gear
		gear = 0
		shifting = spec.shift_s if g > 0 and _from > 0 else 0.1


## A shift asked for by the driver: not one that would break the engine.
func shift_by(d: int, shaft: float) -> bool:
	var g := gear + d
	if shifting > 0.0 or g < -1 or g > spec.gears.size():
		return false
	if g == -1 and shaft > 3.0 or g != 0 and rpm_in(g, shaft) > spec.limit * 1.04:
		return false
	shift_to(g)
	return true


## Once per physics step. `shaft`: mean speed of the driven wheels (rad/s); `grip_ok`: they are not spinning freely.
func update(dt: float, shaft: float, grip_ok: bool, braking := 0.0) -> void:
	_since += dt
	var want := throttle * smoothstep(1300.0, 2700.0, rpm) if shifting <= 0.0 else boost * 0.85
	boost = move_toward(boost, want, dt / (spec.boost_s if want > boost else 0.25))
	if shifting > 0.0:
		# the driver's foot, or the gearbox, brings the revs to those of the new gear
		var to := clampf(rpm_in(_next, shaft), spec.idle, spec.limit) if _next != 0 else spec.idle
		rpm = move_toward(rpm, to, dt * (16000.0 if to > rpm else 13000.0))
		load = 0.45 if to > rpm + 100.0 else -0.1
		shifting -= dt
		if shifting <= 0.0:
			gear = _next
			_since = 0.0
			shifted.emit(gear, _next < _from)
		return
	if not automatic or gear < 1:
		return
	var r := rpm_in(gear, shaft)
	var red := spec.limit - 250.0
	# lazy with a light foot, up to the limiter with a heavy one
	var up := lerpf(2300.0, red, pow(throttle, 1.3))
	if gear < spec.gears.size() and r > up and braking < 0.05 and (grip_ok or r > red) and _since > 0.45:
		shift_to(gear + 1)
	elif gear > 1 and _since > (0.45 if throttle < KICKDOWN else 0.15):
		# after the shift down the revs must stay well below those of the next shift up
		var most := lerpf(1650.0, spec.limit * 0.74, pow(throttle, 1.3))
		if braking > 0.25:
			most = maxf(most, lerpf(2400.0, spec.limit * 0.62, braking))
		if rpm_in(gear - 1, shaft) < most and (grip_ok or braking > 0.0):
			var g := gear - 1
			while g > 1 and throttle > KICKDOWN and rpm_in(g - 1, shaft) < most:
				g -= 1
			shift_to(g)


## One substep. `give`: how easily the driven wheels turn (1 / inertia, seen from the shaft). Returns the torque at
## the wheels, all together.
func step(dt: float, shaft: float, give: float) -> float:
	if shifting > 0.0:
		return 0.0
	if rpm > spec.limit:
		cut = true
	elif rpm < spec.limit - 180.0:
		cut = false
	var full := torque_at(rpm)
	var t := 0.0
	if not cut:
		t = full * throttle * (1.0 - spec.turbo * (1.0 - boost))
	t -= (spec.friction.x + rpm * spec.friction.y) * (1.0 - throttle * (0.0 if cut else 1.0))
	if rpm < spec.idle:
		t += (spec.idle - rpm) * 0.9
	load = lerpf(load, clampf(t / maxf(full, 60.0), -1.0, 1.0), minf(dt * 25.0, 1.0))
	var w := rpm * PI / 30.0
	var out := 0.0
	var k := ratio()
	if k != 0.0:
		var wg := shaft * k
		# the clutch opens by itself near the idle speed, and slips to pull away with more revs when asked to
		var bite := 1.0
		if wg * 30.0 / PI < spec.idle * 1.6:
			bite = smoothstep(spec.idle * (0.95 + throttle * 0.9), spec.idle * (1.9 + throttle * 2.2), rpm)
		var both := 1.0 / (dt * (1.0 / spec.engine_inertia + k * k * give))
		out = clampf((w - wg) * both * 0.7, -spec.clutch_nm * bite, spec.clutch_nm * bite)
	w += (t - out) / spec.engine_inertia * dt
	rpm = maxf(w * 30.0 / PI, 300.0)
	return out * k * 0.94
