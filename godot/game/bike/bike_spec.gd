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
	tread = 0.085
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
	return [single_350(), naked_125(), sport_125(), motard_300(), naked_800(), sport_600(), sport_1000()]


## After michi's own bike: a modern single of 350 cc and 39 hp with a classic look. Tested figures of that class (inSella 2022):
## 0-100 km/h in 6.4 s, 400 m in 14.9 s, 151 km/h, 100-0 km/h in 39 m, 188 kg with fuel.
static func single_350() -> BikeSpec:
	var s := BikeSpec.new()
	s.name = "Gekko 350"
	s.file = "gekko"
	s.pipes = [Vector3(0.178, 0.440, 0.58)]
	s.pops = 0.35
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


## A learner's naked with a four-stroke of 15 hp: everything has to be wrung out of it.
static func naked_125() -> BikeSpec:
	var s := BikeSpec.new()
	s.name = "Grillo 125"
	s.file = "grillo"
	s.pull = 400.0
	s.pipes = [Vector3(0.168, 0.420, 0.54)]
	s.pops = 0.1
	s.order = 41
	s.sub = "Naked, quattro tempi"
	s.about = "15 CV e 140 chili: si guida tenendola sempre su di giri. Perfetta per cominciare."
	s.sim = "Single 125"
	s.paint = Color(0.05, 0.30, 0.03)
	s.rim_colour = Color(0.02, 0.02, 0.022)
	s.wheelbase = 1.345
	s.tyres = Vector2(0.290, 0.300)
	s.round_r = Vector2(0.050, 0.065)
	s.rake = 0.43
	s.trail = 0.098
	s.max_lean = 0.82
	s.roll_rate = 2.3
	s.mass = 140.0 + RIDER
	s.com = Vector3(0, 0.64, 0.07)
	s.inertia = Vector3(46, 26, 25)
	s.drag = 0.3
	s.drag_tucked = 0.84
	s.curve = [Vector2(0, 4), Vector2(1500, 6), Vector2(3000, 8), Vector2(5000, 9.8), Vector2(6500, 10.9), Vector2(8000, 11.5),
			Vector2(9000, 11.3), Vector2(10000, 10.5), Vector2(10800, 8.6), Vector2(11400, 0)]
	s.idle = 1600.0
	s.limit = 10800.0
	s.lazy_rpm = Vector2(4500.0, 6500.0)
	s.launch_rpm = 6800.0
	s.engine_inertia = 0.0032
	s.friction = Vector2(0.7, 0.00022)
	s.gears = [3.2, 2.05, 1.55, 1.28, 1.11, 1.02]
	s.final_drive = 9.5
	s.clutch_nm = 32.0
	s.grip = 1.1
	s.rear_grip = 1.03
	s.give = Vector2(0.13, 0.13)
	s.preload_n = Vector2(400, 440)
	s.spring = Vector2(12500, 17000)
	s.bump = Vector2(620, 800)
	s.rebound = Vector2(1150, 1500)
	s.spins = Vector2(0.34, 0.46)
	s.brakes = Vector2(700, 260)
	s.handbrake = 330.0
	s.seat = Vector3(0, 0.80, 0.27)
	s.grips = Vector3(0.32, 1.01, -0.30)
	s.pegs = Vector3(0.195, 0.355, 0.215)
	s.back = 0.27
	return s


## The 125 two-strokes of the nineties: 34 hp from a narrow band at the top, nothing below it.
static func sport_125() -> BikeSpec:
	var s := BikeSpec.new()
	s.name = "Zanzara 125"
	s.file = "zanzara"
	s.pipes = [Vector3(0.178, 0.700, 0.76)]
	s.pops = 0.3
	s.order = 42
	s.sub = "Sportiva anni '90, due tempi"
	s.about = "34 CV da un 125 due tempi: sotto i 7000 giri dorme, sopra punge. Da tenere in coppia col cambio."
	s.sim = "Two-stroke 125"
	s.paint = Color(0.0, 0.22, 0.25)
	s.rim_colour = Color(0.65, 0.65, 0.66)
	s.second = Color(0.35, 0.01, 0.12)
	s.wheelbase = 1.365
	s.tyres = Vector2(0.290, 0.302)
	s.round_r = Vector2(0.050, 0.070)
	s.rake = 0.42
	s.trail = 0.097
	s.max_lean = 0.9
	s.roll_rate = 2.4
	s.mass = 140.0 + RIDER
	s.com = Vector3(0, 0.61, 0.03)
	s.inertia = Vector3(45, 27, 23)
	s.drag = 0.255
	s.drag_tucked = 0.8
	s.curve = [Vector2(0, 3), Vector2(2000, 6), Vector2(4000, 8.5), Vector2(6000, 11), Vector2(7000, 14), Vector2(8000, 18),
			Vector2(9000, 20.5), Vector2(10500, 22), Vector2(11300, 21.2), Vector2(12000, 17), Vector2(12700, 0)]
	s.idle = 1500.0
	s.limit = 12100.0
	s.lazy_rpm = Vector2(7000.0, 9000.0)
	s.launch_rpm = 8800.0
	s.engine_inertia = 0.0026
	s.friction = Vector2(0.5, 0.00016)
	s.gears = [2.6, 1.85, 1.48, 1.25, 1.08, 0.965]
	s.final_drive = 8.0
	s.clutch_nm = 58.0
	s.grip = 1.16
	s.rear_grip = 1.03
	s.give = Vector2(0.12, 0.13)
	s.preload_n = Vector2(420, 440)
	s.spring = Vector2(14000, 19000)
	s.bump = Vector2(700, 900)
	s.rebound = Vector2(1300, 1700)
	s.spins = Vector2(0.35, 0.50)
	s.brakes = Vector2(780, 260)
	s.handbrake = 330.0
	s.seat = Vector3(0, 0.775, 0.33)
	s.grips = Vector3(0.275, 0.765, -0.415)
	s.pegs = Vector3(0.178, 0.425, 0.30)
	s.back = 0.72
	return s


## An off-road two-stroke of 300 cc on road wheels: 50 hp at 112 kg, tall and short-tempered.
static func motard_300() -> BikeSpec:
	var s := BikeSpec.new()
	s.name = "Calabrone 300"
	s.file = "calabrone"
	s.pipes = [Vector3(0.118, 0.845, 0.64)]
	s.pops = 0.35
	s.order = 43
	s.sub = "Motard, due tempi"
	s.about = "50 CV per 112 chili, molle lunghe e ruote da strada. Si alza da sola: la regina delle impennate."
	s.sim = "Two-stroke 300"
	s.paint = Color(0.72, 0.24, 0.0)
	s.rim_colour = Color(0.02, 0.02, 0.02)
	s.wheelbase = 1.465
	s.tyres = Vector2(0.297, 0.305)
	s.round_r = Vector2(0.052, 0.070)
	s.rake = 0.455
	s.trail = 0.112
	s.max_lean = 0.88
	s.roll_rate = 2.5
	s.mass = 112.0 + RIDER
	s.com = Vector3(0, 0.70, 0.04)
	s.inertia = Vector3(42, 24, 24)
	s.drag = 0.42
	s.drag_tucked = 0.92
	s.curve = [Vector2(0, 10), Vector2(2000, 18), Vector2(3500, 25), Vector2(5000, 32), Vector2(6500, 39.5), Vector2(7500, 42),
			Vector2(8700, 40.5), Vector2(9300, 34), Vector2(10000, 0)]
	s.idle = 1500.0
	s.limit = 9400.0
	s.lazy_rpm = Vector2(3800.0, 5200.0)
	s.launch_rpm = 5600.0
	s.engine_inertia = 0.005
	s.friction = Vector2(0.9, 0.00030)
	s.gears = [2.5, 1.85, 1.5, 1.25, 1.1, 1.0]
	s.final_drive = 7.4
	s.clutch_nm = 110.0
	s.grip = 1.14
	s.rear_grip = 1.03
	s.give = Vector2(0.27, 0.27)
	s.preload_n = Vector2(260, 300)
	s.spring = Vector2(7500, 9500)
	s.bump = Vector2(560, 720)
	s.rebound = Vector2(950, 1250)
	s.spins = Vector2(0.36, 0.48)
	s.brakes = Vector2(700, 240)
	s.handbrake = 330.0
	s.seat = Vector3(0, 0.92, 0.20)
	s.grips = Vector3(0.34, 1.19, -0.285)
	s.pegs = Vector3(0.19, 0.38, 0.15)
	s.back = 0.12
	return s


## A naked with three cylinders in a row and 118 hp: torque everywhere.
static func naked_800() -> BikeSpec:
	var s := BikeSpec.new()
	s.name = "Lince 800"
	s.file = "lince"
	s.pipes = [Vector3(0.170, 0.285, 0.36)]
	s.pops = 0.55
	s.order = 44
	s.sub = "Naked, tre cilindri"
	s.about = "Tre cilindri e 118 CV: coppia ovunque e manubrio largo. Impennate lunghe, curve svelte."
	s.sim = "Street Triple"
	s.paint = Color(0.10, 0.105, 0.11)
	s.rim_colour = Color(0.62, 0.11, 0.0)
	s.wheelbase = 1.405
	s.tyres = Vector2(0.300, 0.317)
	s.round_r = Vector2(0.058, 0.088)
	s.rake = 0.415
	s.trail = 0.097
	s.max_lean = 0.9
	s.roll_rate = 2.1
	s.mass = 188.0 + RIDER
	s.com = Vector3(0, 0.64, 0.05)
	s.inertia = Vector3(60, 34, 31)
	s.drag = 0.3
	s.drag_tucked = 0.84
	s.curve = [Vector2(0, 20), Vector2(1500, 46), Vector2(3000, 62), Vector2(5000, 72), Vector2(7500, 78), Vector2(9500, 80),
			Vector2(11500, 72.5), Vector2(12500, 62), Vector2(13200, 0)]
	s.idle = 1300.0
	s.limit = 12600.0
	s.lazy_rpm = Vector2(3000.0, 4500.0)
	s.engine_inertia = 0.0095
	s.friction = Vector2(2.2, 0.00060)
	s.gears = [2.35, 1.75, 1.42, 1.22, 1.09, 0.98]
	s.final_drive = 5.95
	s.clutch_nm = 210.0
	s.grip = 1.2
	s.rear_grip = 1.03
	s.give = Vector2(0.12, 0.13)
	s.preload_n = Vector2(500, 560)
	s.spring = Vector2(18000, 23000)
	s.bump = Vector2(950, 1200)
	s.rebound = Vector2(1750, 2200)
	s.spins = Vector2(0.46, 0.80)
	s.brakes = Vector2(1050, 330)
	s.handbrake = 420.0
	s.seat = Vector3(0, 0.80, 0.27)
	s.grips = Vector3(0.32, 1.02, -0.34)
	s.pegs = Vector3(0.195, 0.355, 0.215)
	s.back = 0.33
	return s


## The small supersport with four cylinders: 120 hp, all of it above 10,000.
static func sport_600() -> BikeSpec:
	var s := BikeSpec.new()
	s.name = "Saetta 600"
	s.file = "saetta"
	s.pipes = [Vector3(0.185, 0.470, 0.60)]
	s.pops = 0.55
	s.order = 45
	s.sub = "Supersport, quattro cilindri"
	s.about = "120 CV che arrivano in alto, a 13 500 giri. In curva è un bisturi."
	s.sim = "Supersport 600"
	s.paint = Color(0.60, 0.61, 0.63)
	s.rim_colour = Color(0.02, 0.02, 0.022)
	s.second = Color(0.01, 0.04, 0.30)
	s.wheelbase = 1.38
	s.tyres = Vector2(0.300, 0.315)
	s.round_r = Vector2(0.058, 0.085)
	s.rake = 0.415
	s.trail = 0.097
	s.max_lean = 0.96
	s.roll_rate = 2.2
	s.mass = 190.0 + RIDER
	s.com = Vector3(0, 0.61, 0.0)
	s.inertia = Vector3(57, 34, 29)
	s.drag = 0.245
	s.drag_tucked = 0.8
	s.curve = [Vector2(0, 16), Vector2(2000, 34), Vector2(4000, 46), Vector2(6000, 52), Vector2(8000, 58), Vector2(11000, 64),
			Vector2(13500, 62.5), Vector2(14500, 55), Vector2(15100, 46), Vector2(15800, 0)]
	s.idle = 1400.0
	s.limit = 15100.0
	s.lazy_rpm = Vector2(5000.0, 8000.0)
	s.launch_rpm = 8000.0
	s.engine_inertia = 0.0075
	s.friction = Vector2(2.0, 0.00048)
	s.gears = [2.4, 1.85, 1.52, 1.3, 1.13, 1.0]
	s.final_drive = 6.2
	s.clutch_nm = 170.0
	s.grip = 1.24
	s.rear_grip = 1.03
	s.give = Vector2(0.12, 0.13)
	s.preload_n = Vector2(520, 560)
	s.spring = Vector2(20000, 25000)
	s.bump = Vector2(1050, 1300)
	s.rebound = Vector2(1950, 2450)
	s.spins = Vector2(0.46, 0.80)
	s.brakes = Vector2(1100, 320)
	s.handbrake = 420.0
	s.seat = Vector3(0, 0.79, 0.33)
	s.grips = Vector3(0.275, 0.775, -0.425)
	s.pegs = Vector3(0.195, 0.425, 0.30)
	s.back = 0.78
	return s


## The litre superbike: 205 hp at 199 kg. Held back by the front wheel, not by the engine.
static func sport_1000() -> BikeSpec:
	var s := BikeSpec.new()
	s.name = "Tempesta 1000"
	s.file = "tempesta"
	s.pipes = [Vector3(-0.062, 0.815, 0.67), Vector3(0.062, 0.815, 0.67)]
	s.pops = 0.8
	s.order = 46
	s.sub = "Superbike, quattro cilindri"
	s.about = "205 CV per 199 chili, 299 all'ora. In prima, seconda e terza il limite è la ruota davanti che si alza."
	s.sim = "Superbike Four"
	s.paint = Color(0.42, 0.008, 0.010)
	s.rim_colour = Color(0.02, 0.02, 0.022)
	s.wheelbase = 1.425
	s.tyres = Vector2(0.300, 0.322)
	s.round_r = Vector2(0.058, 0.092)
	s.rake = 0.41
	s.trail = 0.096
	s.max_lean = 0.98
	s.roll_rate = 2.1
	s.mass = 199.0 + RIDER
	s.com = Vector3(0, 0.61, 0.0)
	s.inertia = Vector3(60, 35, 30)
	s.drag = 0.265
	s.drag_tucked = 0.8
	s.curve = [Vector2(0, 30), Vector2(2000, 62), Vector2(4000, 82), Vector2(6000, 94), Vector2(8000, 104), Vector2(10000, 111),
			Vector2(11500, 114), Vector2(13500, 107), Vector2(14300, 94), Vector2(15000, 0)]
	s.idle = 1300.0
	s.limit = 14300.0
	s.lazy_rpm = Vector2(3500.0, 6000.0)
	s.launch_rpm = 6000.0
	s.engine_inertia = 0.0105
	s.friction = Vector2(2.6, 0.00062)
	s.gears = [2.25, 1.75, 1.45, 1.25, 1.1, 1.0]
	s.final_drive = 5.65
	s.clutch_nm = 300.0
	s.grip = 1.26
	s.rear_grip = 1.03
	s.give = Vector2(0.12, 0.13)
	s.preload_n = Vector2(540, 580)
	s.spring = Vector2(21000, 27000)
	s.bump = Vector2(1100, 1400)
	s.rebound = Vector2(2050, 2600)
	s.spins = Vector2(0.47, 0.88)
	s.brakes = Vector2(1200, 330)
	s.handbrake = 430.0
	s.seat = Vector3(0, 0.795, 0.33)
	s.grips = Vector3(0.275, 0.778, -0.45)
	s.pegs = Vector3(0.20, 0.430, 0.30)
	s.back = 0.8
	return s
