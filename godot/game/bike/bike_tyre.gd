class_name BikeTyre
extends Tyre
## A motorbike's tyre: round across, so it also pushes to the side it leans to (camber thrust), with the same brush model as Tyre.

const RELAX := 0.20                    ## m
const PEAK := 0.110                    ## slip of the most grip
const CAMBER := 0.50                   ## peaks of slip that a radian of lean is worth
const LIGHT := 1250.0                  ## N, the load its grip is given for

var cross := 0.06                      ## radius of the round section
var camber := 0.0                      ## rad, + leans to the right
var most := 0.0                        ## N, the most it can give now
var turn_acc := 0.0                    ## rad/s2 of the wheel in the last step
var force := Vector2.ZERO


func grip_now() -> float:
	return grip * (GROUND.get(ground, GROUND.default) as Array)[0] * (0.6 if flat else 1.0)


## Rolls on a smaller circle when it leans.
func rolls_on() -> float:
	return radius - cross * (1.0 - cos(camber))


## The slip (tangent of the angle) that gives this force to the side, as a rider feels it out.
func slip_for(side: float) -> float:
	if most <= 0.0:
		return 0.0
	var g: Array = GROUND.get(ground, GROUND.default)
	return (2.0 * sin(asin(clampf(side / most, -1.0, 1.0)) / 3.0) - CAMBER * camber / g[2]) * PEAK * g[2]


func step(dt: float, v: Vector2, drive: float, brake: float) -> Vector2:
	var before := spin
	if not contact or load <= 0.0:
		stretch = Vector2.ZERO
		slide = Vector2.ZERO
		slip = 0.0
		most = 0.0
		force = Vector2.ZERO
		spin += drive / inertia * dt
		spin = move_toward(spin, 0.0, (brake / inertia + 0.2) * dt)
		turn_acc = (spin - before) / dt
		return force
	var g: Array = GROUND.get(ground, GROUND.default)
	most = grip * (0.6 if flat else 1.0) * g[0] * (1.0 - 0.045 * clampf(load / LIGHT - 1.0, -1.0, 3.0)) * load
	var r := rolls_on()
	var vs := Vector2(spin * r - v.x, -v.y)
	slide = vs
	var peak: float = PEAK * g[2] * RELAX
	stretch = (stretch + vs * dt) / (1.0 + absf(v.x) * dt / RELAX)
	if stretch.length() > SLIDE_AT * peak:
		stretch = stretch.limit_length(SLIDE_AT * peak)
	# the lean stretches the patch sideways by itself, also without any slip; not under a locked wheel
	var rolls := clampf(absf(spin) * r / maxf(absf(v.x), 0.5), 0.0, 1.0) if absf(v.x) > 0.5 else 1.0
	var s := stretch / peak + Vector2(0, camber * CAMBER / g[2] * rolls)
	slip = s.length()
	var f := Vector2.ZERO
	if slip > 1e-6:
		f = s / slip * curve(slip, g[3]) * most
	# the rubber's own damping, which only matters when nearly still
	f += vs * 700.0 / (1.0 + absf(v.x) * 2.0) * (1.0 - minf(slip, 1.0))
	f = f.limit_length(most)
	spin += (drive - f.x * r) / inertia * dt
	spin = move_toward(spin, 0.0, (brake + (g[1] + (0.06 if flat else 0.0)) * load * r) / inertia * dt)
	turn_acc = (spin - before) / dt
	force = f
	return f
