class_name CarSpec
extends RefCounted
## The numbers of one car: engine, gearbox, drive, springs, brakes. Our own cars, not copies of real models.

var name := ""
var flies := false                     ## the jet (air/): of the rest only name, about, mass, com and inertia count
var about := ""                        ## how it drives, for the menu
var sim := "2.0 TSI EA888"             ## which engine of godot/engine_sim it sounds like; never shown
var paint := Color(0.55, 0.045, 0.04)
var mass := 1290.0
var com := Vector3(0, 0.50, -0.14)     ## centre of mass; -z is forwards
var inertia := Vector3(1850, 2050, 460)
var drag := 0.40                       ## N per (m/s)2
var downforce := 0.18

var curve: Array[Vector2] = []         ## [rpm, Nm] at full throttle and full boost
var turbo := 0.0                       ## part of the torque that needs boost
var boost_s := 0.5                     ## seconds to build it
var idle := 850.0
var limit := 6900.0
var engine_inertia := 0.16
var friction := Vector2(14.0, 0.0075)  ## Nm at 0 rpm, and more per rpm, with the throttle closed
var gears: Array[float] = []
var reverse := -3.4
var final_drive := 3.9
var clutch_nm := 420.0
var shift_s := 0.22

var front_drive := 1.0                 ## part of the torque that goes to the front axle
var lock_front := 40.0                 ## Nm per rad/s between the wheels of an axle, and the most it holds
var lock_rear := 0.0
var lock_centre := 0.0
var lock_max := 250.0

var grip := 1.0
var spring := Vector2(33000, 27000)    ## front, rear (N/m at the wheel)
var bump := Vector2(2300, 1900)
var rebound := Vector2(3400, 2900)
var roll_bar := Vector2(14000, 9000)
var brakes := Vector2(2300, 1050)      ## Nm a wheel
var handbrake := 2600.0


func power_kw() -> float:
	var most := 0.0
	for p in curve:
		most = maxf(most, p.x * PI / 30.0 * p.y / 1000.0)
	return most


func drive_name() -> String:
	return "Anteriore" if front_drive >= 0.99 else ("Posteriore" if front_drive <= 0.01 else "Integrale")


static func all() -> Array[CarSpec]:
	return [compact(), sport(), rally()]


## The fighter, for the menu's page and for the game; the races and the tests want the cars, so it is not in all().
static func jet() -> CarSpec:
	var s := CarSpec.new()
	s.name = "Caccia"
	s.flies = true
	s.about = "Parte dalla pista di Lugano-Agno. Con l'aiuto al volo si raddrizza da solo e non va in stallo; senza, fa le acrobazie."
	s.mass = JetFlight.MASS
	s.com = Vector3(0, 1.85, 0.62)
	s.inertia = Vector3(90000, 100000, 15000)
	return s


## The one the game starts with: a 1.5 turbo with front-wheel drive.
static func compact() -> CarSpec:
	var s := CarSpec.new()
	s.name = "Compatta"
	s.about = "Trazione anteriore, facile e sicura: nelle curve strette tira verso l'esterno."
	s.curve = [Vector2(0, 90), Vector2(1000, 150), Vector2(2000, 245), Vector2(3500, 262), Vector2(5000, 250),
			Vector2(6200, 215), Vector2(6900, 150), Vector2(7200, 0)]
	s.turbo = 0.42
	s.gears = [3.62, 2.12, 1.45, 1.09, 0.87, 0.72]
	return s


## A six-cylinder with rear-wheel drive: turns well, and the tail comes round if the gas comes too early.
static func sport() -> CarSpec:
	var s := CarSpec.new()
	s.name = "Sportiva"
	s.about = "Trazione posteriore, la più potente: con troppo gas in curva parte il retro. La migliore per il drift."
	s.sim = "Turbo Straight-six"
	s.paint = Color(0.03, 0.10, 0.30)
	s.mass = 1390.0
	s.com = Vector3(0, 0.47, 0.02)
	s.inertia = Vector3(1980, 2160, 480)
	s.drag = 0.38
	s.downforce = 0.30
	s.curve = [Vector2(0, 110), Vector2(1000, 200), Vector2(2500, 285), Vector2(4000, 330), Vector2(5500, 345),
			Vector2(6800, 325), Vector2(7600, 270), Vector2(8000, 0)]
	s.idle = 900.0
	s.limit = 7600.0
	s.engine_inertia = 0.15
	s.friction = Vector2(20.0, 0.0085)
	s.gears = [3.45, 2.20, 1.60, 1.24, 1.0, 0.82]
	s.final_drive = 3.6
	s.clutch_nm = 560.0
	s.shift_s = 0.15
	s.front_drive = 0.0
	s.lock_front = 0.0
	s.lock_rear = 60.0
	s.lock_max = 350.0
	s.grip = 1.06
	s.spring = Vector2(37000, 39000)
	s.bump = Vector2(2600, 2700)
	s.rebound = Vector2(3900, 4000)
	s.roll_bar = Vector2(19000, 7500)
	s.brakes = Vector2(2550, 1350)
	return s


## A five-cylinder turbo that drives all four wheels, soft and with short gears: for gravel and mountain roads.
static func rally() -> CarSpec:
	var s := CarSpec.new()
	s.name = "Rally 4x4"
	s.about = "Trazione integrale e marce corte: tiene anche su ghiaia e strade di montagna."
	s.sim = "Rally Five-cylinder"
	s.paint = Color(0.62, 0.64, 0.62)
	s.mass = 1340.0
	s.com = Vector3(0, 0.50, -0.06)
	s.inertia = Vector3(1900, 2080, 470)
	s.drag = 0.46
	s.downforce = 0.40
	s.curve = [Vector2(0, 90), Vector2(1000, 140), Vector2(2400, 300), Vector2(3500, 410), Vector2(5000, 400),
			Vector2(6200, 350), Vector2(7000, 280), Vector2(7400, 0)]
	s.turbo = 0.60
	s.boost_s = 0.65
	s.idle = 950.0
	s.limit = 7000.0
	s.friction = Vector2(16.0, 0.008)
	s.gears = [3.40, 2.30, 1.70, 1.33, 1.06, 0.86]
	s.final_drive = 4.1
	s.clutch_nm = 640.0
	s.shift_s = 0.13
	s.front_drive = 0.42
	s.lock_front = 35.0
	s.lock_rear = 60.0
	s.lock_centre = 50.0
	s.lock_max = 400.0
	s.spring = Vector2(31000, 29000)
	s.bump = Vector2(2700, 2500)
	s.rebound = Vector2(3900, 3700)
	s.roll_bar = Vector2(11000, 11500)
	s.brakes = Vector2(2450, 1250)
	s.handbrake = 3400.0
	return s
