class_name BikeSpec
extends CarSpec
## The numbers of one motorbike with its rider. Of the CarSpec it uses engine, gearbox, mass, springs and brakes; of the pairs
## (front, rear) each is for the one wheel. Our own bikes: the figures are those of their class, the looks are not a maker's.

const RIDER := 75.0                    ## kg, in `mass` too

var rake := 0.43                       ## rad, of the fork
var trail := 0.10
var tyres := Vector2(0.30, 0.312)      ## radius of the wheels with their tyres
var round_r := Vector2(0.055, 0.075)   ## how round the tyres are across: the contact walks sideways on them
var give := Vector2(0.13, 0.13)        ## m, travel of the springs
var preload_n := Vector2(480, 560)     ## N with which the springs are held in already
var spins := Vector2(0.42, 0.62)        ## kg m2 of the wheels
var max_lean := 0.84                   ## rad, where the pegs touch the road
var roll_rate := 2.0                   ## rad/s with which the rider throws it over at town speed
var seat := Vector3(0, 0.80, 0.22)     ## where the rider sits, holds on and has the feet (right side), at rest
var grips := Vector3(0.34, 1.02, -0.42)
var pegs := Vector3(0.20, 0.34, 0.20)
var second := Color(0, 0, 0, 0)         ## linear, the colour beside the paint; left alone it is the model's black
var pull := 300.0                      ## Nm of the arms and legs that help the front up
var back := 0.25                       ## rad, how far the rider's back leans forward
var drag_tucked := 0.85                ## part of the drag that is left behind the screen


func _init() -> void:
	kind = "bike"
	races = false
	order = 40
	track = 0.5
	hull = [Vector3(0.62, 0.50, 1.90), Vector3(0, 0.62, 0)]
	chase = Vector2(4.1, 1.05)
	circle = Vector2(4.2, 0.65)
	front_drive = 0.0
	turbo = 0.0
	downforce = 0.0
	reverse = -20.0                    # never used: a bike is pushed back with the feet
	lazy_rpm = Vector2(3000.0, 4300.0)
	idle_hold = 0.10
	shift_s = 0.08
	shift_before = 600.0
	driveline = 0.95


static func bikes() -> Array[CarSpec]:
	return [single_350()]


## After michi's own bike: a modern single of 350 cc and 39 hp with a classic look. Tested figures of that class (inSella 2022):
## 0-100 km/h in 6.4 s, 400 m in 14.9 s, 151 km/h, 100-0 km/h in 39 m, 188 kg with fuel.
static func single_350() -> BikeSpec:
	var s := BikeSpec.new()
	s.name = "Gekko 350"
	s.file = "gekko"
	s.wheelbase = 1.39
	s.sub = "Neo-retrò, monocilindrica"
	s.about = "Monocilindrica da 39 CV, leggera e sincera. Per impennare serve il corpo indietro: ci pensa la frizione."
	s.sim = "Single 350"
	s.paint = Color(0.01, 0.07, 0.55)
	s.mass = 188.0 + RIDER
	s.com = Vector3(0, 0.64, 0.07)
	s.inertia = Vector3(60, 34, 32)
	s.drag = 0.385
	s.curve = [Vector2(0, 10), Vector2(1500, 19), Vector2(3000, 25), Vector2(4500, 28.5), Vector2(6000, 31), Vector2(7500, 32.5),
			Vector2(9000, 30.8), Vector2(9700, 27.5), Vector2(10300, 0)]
	s.idle = 1500.0
	s.limit = 9900.0
	s.engine_inertia = 0.0085
	s.friction = Vector2(1.6, 0.00055)
	s.gears = [2.75, 1.90, 1.46, 1.20, 1.04, 0.94]
	s.final_drive = 7.4
	s.clutch_nm = 90.0
	s.grip = 1.13
	s.rear_grip = 1.03
	s.spring = Vector2(16000, 21000)
	s.bump = Vector2(800, 1000)
	s.rebound = Vector2(1500, 1900)
	s.brakes = Vector2(900, 330)
	s.handbrake = 420.0
	return s
