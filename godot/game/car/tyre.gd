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

## By the ground types of the BeamNG map: grip, rolling resistance, how much more slip the most grip needs (loose
## ground), what is left when it slides, height (m) of the small bumps, which no mesh has.
const GROUND := {
	"default": [0.95, 0.013, 1.0, 0.82, 0.0], "ASPHALT": [1.05, 0.012, 1.0, 0.80, 0.0008],
	"ASPHALT_OLD": [1.0, 0.014, 1.05, 0.82, 0.002], "COBBLESTONE": [0.88, 0.018, 1.1, 0.84, 0.0045],
	"CONCRETE": [1.0, 0.013, 1.0, 0.82, 0.001], "DIRT": [0.70, 0.035, 1.9, 0.94, 0.008],
	"GRASS": [0.52, 0.06, 1.7, 0.88, 0.010], "GRAVEL": [0.64, 0.04, 2.2, 0.96, 0.007],
	"LEAVES_STRONG": [0.5, 0.06, 1.8, 0.88, 0.009], "LEAVES_THIN": [0.55, 0.05, 1.7, 0.88, 0.007],
	"METAL": [0.7, 0.012, 1.0, 0.78, 0.001], "PLASTIC": [0.7, 0.013, 1.0, 0.78, 0.0], "ROCK": [0.8, 0.03, 1.1, 0.88, 0.014],
	"WOOD": [0.75, 0.015, 1.0, 0.80, 0.003], "GLASS": [0.6, 0.012, 1.0, 0.78, 0.0], "WATER": [0.3, 0.2, 1.5, 0.9, 0.0],
	"SOFT_COLLISION_GENERAL": [0.6, 0.05, 1.5, 0.9, 0.0],
}

## What full wetness leaves of the grip: hard ground loses more than loose ground, smooth paving most.
const WET := {"COBBLESTONE": 0.62, "METAL": 0.5, "WOOD": 0.55, "GRASS": 0.75, "DIRT": 0.80, "GRAVEL": 0.92, "ROCK": 0.75}
const WET_ROAD := 0.72
static var wet := 0.0          ## how wet the ground under the player's car is, 0 to 1 (world/weather.gd)

var hub := Vector3.ZERO        ## top of the travel, in the car's axes
var radius := 0.32
var inertia := 1.1
var steers := false
var share := 0.0               ## of the engine's torque
var grip := 1.0                ## of the tyre itself
var loose := 1.0               ## more of it on loose ground
var toe := 0.0                 ## rad, + to the right: bent by a blow
var flat := false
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
var way := 0.0                 ## metres rolled, for the bumps
var rough := 0.0               ## height of the bumps now
var slide := Vector2.ZERO      ## m/s of the rubber over the ground: along, across
var slip := 0.0                ## in peaks: 1 is the most grip, above it slides
var stretch := Vector2.ZERO    ## of the contact patch: along, across


static func curve(s: float, left := 0.82) -> float:
	if s < 1.0:
		return 1.5 * s - 0.5 * s * s * s
	return lerpf(1.0, left, clampf((s - 1.0) / (SLIDE_AT - 1.0), 0.0, 1.0))


## Height of the ground's small bumps under the wheel: a few waves that never repeat together. They hang on the way and
## not on the time, so a parked car stays still.
func bumps(dt: float, v: float) -> float:
	var g: Array = GROUND.get(ground, GROUND.default)
	way = fposmod(way + v * dt, 6283.1853)
	rough = move_toward(rough, g[4] if contact else 0.0, absf(v) * dt * 0.02)
	if rough <= 0.0:
		return 0.0
	# whole numbers per 2 pi x 1000 m, so that the wrap does not show
	# a big wheel rolls over what a small one falls into
	return rough * minf(0.32 / radius, 1.0) * (sin(way * 1.303 + hub.x * 5.0) + 0.7 * sin(way * 3.419 + hub.x * 9.0) + 0.45 * sin(way * 8.707 + hub.x * 3.0))


## One substep. `v` is the velocity of the car at the contact (along, across), `drive` and `brake` torques in Nm.
## Returns the force on the car (along, across).
func step(dt: float, v: Vector2, drive: float, brake: float) -> Vector2:
	if not contact or load <= 0.0:
		stretch = Vector2.ZERO
		slide = Vector2.ZERO
		slip = 0.0
		spin += drive / inertia * dt
		spin = move_toward(spin, 0.0, (brake / inertia + 0.2) * dt)
		return Vector2.ZERO
	var g: Array = GROUND.get(ground, GROUND.default)
	var most: float = grip * (loose if g[2] > 1.4 else 1.0) * (0.6 if flat else 1.0) * g[0] * (1.0 - 0.08 * clampf(load / NOMINAL_LOAD - 1.0, -1.0, 2.5)) * load
	if wet > 0.0:
		most *= lerpf(1.0, WET.get(ground, WET_ROAD), wet)
	var vs := Vector2(spin * radius - v.x, -v.y)
	slide = vs
	var peak: float = PEAK_M * g[2]
	stretch = (stretch + vs * dt) / (1.0 + absf(v.x) * dt / RELAX_M)
	slip = stretch.length() / peak
	if slip > SLIDE_AT:
		stretch *= SLIDE_AT / slip
		slip = SLIDE_AT
	var f := Vector2.ZERO
	if slip > 1e-6:
		f = stretch / (slip * peak) * curve(slip, g[3]) * most
	# the rubber's own damping, which only matters when nearly still
	var still := 1.0 / (1.0 + absf(v.x) * 2.0)
	f += vs * 3500.0 * still * (1.0 - minf(slip, 1.0))
	f = f.limit_length(most)
	spin += (drive - f.x * radius) / inertia * dt
	spin = move_toward(spin, 0.0, (brake + (g[1] + (0.06 if flat else 0.0)) * load * radius) / inertia * dt)
	return f
