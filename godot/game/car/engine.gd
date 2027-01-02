class_name CarEngine
extends RefCounted
## Engine with turbo lag, clutch and gearbox. It gives one torque for all driven wheels; car.gd shares it out.

## A shift is over and `gear` is in; `down` if it was a lower one.
signal shifted(gear: int, down: bool)

const KICKDOWN := 0.85         ## gas from which the automatic looks for the most power

var spec: CarSpec
var rpm := 850.0
var holds_on := INF                  ## Nm at the wheel at which the clutch lets go, when it drives and when it brakes
var holds_back := INF
var gear := 1                  ## -1 reverse, 0 neutral, 1...
var automatic := true
var keep := false              ## no shift down now: the car slides
var eager := false             ## the automatic keeps the revs high (drift mode)
var own_clutch := false:       ## the driver has a clutch pedal: gears need it, and the engine can stall
	set(on):
		if on and not own_clutch and rpm < spec.idle * 1.5:
			gear = 0               # standing in gear with the clutch up it would stall at once
			shifting = 0.0
		own_clutch = on
var clutch := 0.0              ## the pedal, 1 is down
var open := false              ## the handbrake opens the clutch, as in a rally car
var slipping := false          ## pulling away with the pedal: the clutch takes what the engine gives, not more
var stalled := false
var starting := 0.0            ## seconds left of the starter
var refused := ""              ## why the last asked shift did not happen, for the player
var throttle := 0.0
var health := 1.0              ## part of the torque that is left after blows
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


## A shift asked for by the driver, one gear up or down. A second one during a shift counts too.
func shift_by(d: int, shaft: float) -> bool:
	return shift_into((_next if shifting > 0.0 else gear) + d, shaft)


## A gear asked for by the driver: not one that would break the engine.
func shift_into(g: int, shaft: float) -> bool:
	refused = ""
	if g < -1 or g > spec.gears.size() or g == gear and shifting <= 0.0:
		return false
	if g == -1 and shaft > 3.0:
		refused = "Per la retromarcia fermati prima"
	elif g > 0 and rpm_in(g, shaft) > spec.limit * 1.04:
		refused = "Troppo veloce per quella marcia"
	elif own_clutch and g != 0 and clutch < 0.5:
		refused = "Premi la frizione per cambiare"
	if refused:
		return false
	if own_clutch:                   # the driver does what the gearbox does by itself below
		var from := gear
		gear = g
		_next = g
		_since = 0.0
		shifted.emit(gear, g < from)
	elif shifting > 0.0:
		_next = g
	else:
		shift_to(g)
	return true


func restart() -> void:
	if stalled:
		stalled = false
		starting = 0.8


## Once per physics step. `shaft`: mean speed of the driven wheels (rad/s); `grip_ok`: they are not spinning freely.
func update(dt: float, shaft: float, grip_ok: bool, braking := 0.0) -> void:
	_since += dt
	var want := throttle * smoothstep(1300.0, 2700.0, rpm) if shifting <= 0.0 else boost * 0.85
	boost = move_toward(boost, want, dt / (spec.boost_s if want > boost else 0.25))
	if stalled and (gear == 0 or clutch > 0.6 or not own_clutch):
		restart()
	starting = maxf(starting - dt, 0.0)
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
	var red := spec.limit - spec.shift_before
	# lazy with a light foot, up to the limiter with a heavy one
	var foot := maxf(throttle, 0.85) if eager else throttle
	var up := lerpf(spec.lazy_rpm.y, red, pow(foot, 1.3))
	if gear < spec.gears.size() and r > up and braking < 0.05 and (grip_ok or r > red) and _since > 0.45:
		shift_to(gear + 1)
	elif gear > 1 and not keep and not (eager and gear == 2 and shaft > 12.0) and _since > (0.45 if throttle < KICKDOWN else 0.15):
		# after the shift down the revs must stay well below those of the next shift up
		var most := lerpf(spec.lazy_rpm.x, spec.limit * 0.74, pow(foot, 1.3))
		if braking > 0.25:
			most = maxf(most, lerpf(spec.lazy_rpm.x * 1.45, spec.limit * 0.62, braking))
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
		t = full * health * throttle * (1.0 - spec.turbo * (1.0 - boost))
	t -= (spec.friction.x + rpm * spec.friction.y) * (1.0 - throttle * (0.0 if cut else 1.0))
	if rpm < spec.idle:
		# with a clutch pedal the idle control is only as strong as a real one, so the engine can be stalled
		t += (spec.idle - rpm) * spec.idle_hold if not own_clutch else minf((spec.idle - rpm) * minf(spec.idle_hold, 0.4), 50.0)
	if stalled or starting > 0.0:
		t = 0.0
	load = lerpf(load, clampf(t / maxf(full, 20.0 if spec.kind == "bike" else 60.0), -1.0, 1.0), minf(dt * 25.0, 1.0))
	var w := rpm * PI / 30.0
	var out := 0.0
	var k := ratio()
	if k != 0.0:
		var wg := shaft * k
		# the clutch opens by itself near the idle speed, and slips to pull away with more revs when asked to
		var bite := 1.0
		if wg * 30.0 / PI < spec.idle * 1.6:
			bite = smoothstep(spec.idle * (0.95 + throttle * 0.9), spec.idle * (1.9 + throttle * 2.2), rpm)
		if spec.launch_rpm > 0.0 and not own_clutch and gear <= 1:
			# an engine with nothing below: the clutch slips so much that the revs stay where it pulls
			var at := lerpf(spec.idle * 1.4, spec.launch_rpm, minf(throttle * 1.5, 1.0))
			bite = 1.0 if wg * 30.0 / PI > at else clampf(maxf(t + (rpm - at) * 0.05, 0.0) / spec.clutch_nm, 0.0, 1.0)
		if own_clutch:
			bite = 1.0 - smoothstep(0.15, 0.75, clutch)
			if slipping:
				bite = minf(bite, maxf(t + (rpm - maxf(spec.idle * (1.4 + 1.9 * throttle), spec.launch_rpm * throttle)) * 0.2, 0.0) / spec.clutch_nm)
		if open:
			bite = 0.0
		var both := 1.0 / (dt * (1.0 / spec.engine_inertia + k * k * give))
		out = clampf((w - wg) * both * 0.7, -minf(spec.clutch_nm * bite, holds_back / absf(k)), minf(spec.clutch_nm * bite, holds_on / absf(k)))
	w += (t - out) / spec.engine_inertia * dt
	if starting > 0.0:
		w = move_toward(w, spec.idle * PI / 30.0, 160.0 * dt)
	elif stalled:
		w = move_toward(w, 0.0, 60.0 / spec.engine_inertia * dt)
		if w * 30.0 / PI > spec.idle * 0.7:
			stalled = false              # pushed or rolling downhill, it catches again
	rpm = maxf(w * 30.0 / PI, 0.0 if own_clutch or stalled else 300.0)
	if own_clutch and k != 0.0 and rpm < spec.idle * 0.4 and not stalled and starting <= 0.0 and clutch < 0.6 and not open:
		stalled = true
	return out * k * spec.driveline
