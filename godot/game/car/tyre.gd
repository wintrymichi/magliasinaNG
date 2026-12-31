class_name Tyre
extends RefCounted
## One wheel: suspension state, spin and a brush tyre with a relaxation length.
##
## The contact patch is a spring that the slip stretches and the rolling renews. Rolling, it gives the usual
## slip curve; standing still it is a real spring, so a parked car holds on a slope without a special case.

const RELAX_M := 0.3           ## metres of rolling that renew the patch
const PEAK_SLIP := 0.115       ## slip (ratio, or tangent of the angle) of the most grip
const PEAK_M := RELAX_M * PEAK_SLIP
const SLIDE_AT := 4.0          ## slips, in peaks, from which the tyre only slides
const NOMINAL_LOAD := 3300.0

## Grip and rolling resistance by the ground types of the BeamNG map.
const GROUND := {
	"default": [0.95, 0.013], "ASPHALT": [1.05, 0.012], "ASPHALT_OLD": [1.0, 0.014], "COBBLESTONE": [0.88, 0.018],
	"CONCRETE": [1.0, 0.013], "DIRT": [0.68, 0.035], "GRASS": [0.52, 0.06], "GRAVEL": [0.62, 0.04],
	"LEAVES_STRONG": [0.5, 0.06], "LEAVES_THIN": [0.55, 0.05], "METAL": [0.7, 0.012], "PLASTIC": [0.7, 0.013],
	"ROCK": [0.8, 0.03], "WOOD": [0.75, 0.015], "GLASS": [0.6, 0.012], "WATER": [0.3, 0.2],
}

var hub := Vector3.ZERO        ## top of the travel, in the car's axes
var radius := 0.32
var inertia := 1.1
var steers := false
var driven := false
var spring := 33000.0
var bump := 2300.0
var rebound := 3400.0

var spin := 0.0                ## rad/s, positive forwards
var angle := 0.0               ## of the wheel, only for the drawing
var steer := 0.0
var length := 0.0              ## of the suspension now
var compression := 0.0
var contact := false
var point := Vector3.ZERO      ## relative to the car's centre: no scene position is kept between two steps
var normal := Vector3.UP
var load := 0.0
var ground := "default"
var slip := 0.0                ## in peaks: 1 is the most grip, above it slides
var stretch := Vector2.ZERO    ## of the contact patch: along, across


static func curve(s: float) -> float:
	if s < 1.0:
		return 1.5 * s - 0.5 * s * s * s
	return lerpf(1.0, 0.82, clampf((s - 1.0) / (SLIDE_AT - 1.0), 0.0, 1.0))


## One substep. `v` is the velocity of the car at the contact (along, across), `drive` and `brake` torques in Nm.
## Returns the force on the car (along, across).
func step(dt: float, v: Vector2, drive: float, brake: float) -> Vector2:
	if not contact or load <= 0.0:
		stretch = Vector2.ZERO
		slip = 0.0
		spin += drive / inertia * dt
		spin = move_toward(spin, 0.0, (brake / inertia + 0.2) * dt)
		return Vector2.ZERO
	var g: Array = GROUND.get(ground, GROUND.default)
	var grip: float = g[0] * (1.0 - 0.08 * clampf(load / NOMINAL_LOAD - 1.0, -1.0, 2.5)) * load
	var vs := Vector2(spin * radius - v.x, -v.y)
	stretch = (stretch + vs * dt) / (1.0 + absf(v.x) * dt / RELAX_M)
	slip = stretch.length() / PEAK_M
	if slip > SLIDE_AT:
		stretch *= SLIDE_AT / slip
		slip = SLIDE_AT
	var f := Vector2.ZERO
	if slip > 1e-6:
		f = stretch / (slip * PEAK_M) * curve(slip) * grip
	# the rubber's own damping, which only matters when nearly still
	var still := 1.0 / (1.0 + absf(v.x) * 2.0)
	f += vs * 3500.0 * still * (1.0 - minf(slip, 1.0))
	f = f.limit_length(grip)
	spin += (drive - f.x * radius) / inertia * dt
	spin = move_toward(spin, 0.0, (brake + g[1] * load * radius) / inertia * dt)
	return f
