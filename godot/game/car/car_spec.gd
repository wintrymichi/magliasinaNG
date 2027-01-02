class_name CarSpec
extends RefCounted
## The numbers of one car: engine, gearbox, drive, springs, brakes. Our own cars, not copies of real models.

var name := ""
var kind := "car"                      ## car, or what has a Ride: jet, boat, bike, foot (garage/README.md). Of those only name, about, mass, com, inertia and hull count
var order := 100                       ## in the menu, after the cars of all()
var races := true                      ## may drive the hill climbs
var sub := ""                          ## the same in place of "Trazione anteriore"
var facts := ""                        ## the line under the name in the menu, in place of power and weight
var about := ""                        ## how it drives, for the menu
var sim := "2.0 TSI EA888"             ## which engine of godot/engine_sim it sounds like; never shown
var paint := Color(0.55, 0.045, 0.04)
var mass := 1290.0
var com := Vector3(0, 0.50, -0.14)     ## centre of mass; -z is forwards
var inertia := Vector3(1850, 2050, 460)

# size: left alone it is the compact car's
var wheelbase := 2.60
var track := 1.54
var hub := 0.42                        ## height of the suspension's upper end
var travel := 0.20
var radius := 0.32
var wheel_inertia := 1.1
var hull: Array[Vector3] = [Vector3(1.68, 0.50, 3.95), Vector3(0, 0.55, 0)]      ## size and place of the two boxes that collide
var cab: Array[Vector3] = [Vector3(1.35, 0.55, 2.1), Vector3(0, 1.08, 0.35)]

# looks: CarBody has those of the first three cars
var file := ""                         ## car/models/<file>.glb
var eyes: Array[Vector3] = []          ## bonnet, driver
var dials := []                        ## as CarBody.DIALS; [] if the model has none of that kind
var rim := 0.228                       ## m, radius of the rim inside the tyre
var blocks := false                    ## tyres for loose ground
var rim_colour := Color(0, 0, 0, 0)    ## linear
var pipes: Array[Vector3] = []         ## ends of the tail pipes; [] as in Exhaust.PIPES; pops = 0 for none
var tread := 0.185                     ## m, width of the tyre marks
var chase := Vector2(5.9, 1.15)        ## camera: m behind, height of what it looks at
var circle := Vector2(6.6, 0.75)       ## the same round the car in the menu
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
var driveline := 0.94                  ## part of the engine's torque that reaches the wheels
var lazy_rpm := Vector2(1650, 2300)    ## the automatic with a light foot: shifts down below the first, up above the second
var shift_before := 250.0              ## rpm under the limit at which the automatic shifts up at the latest
var idle_hold := 0.9                   ## Nm per rpm with which the engine is kept from falling below its idle speed
var launch_rpm := 0.0                  ## revs at which the clutch bites with full gas; 0: by the idle speed
var pops := 0.35                       ## how much the exhaust bangs, 0 to 1 (car/exhaust.gd)

var front_drive := 1.0                 ## part of the torque that goes to the front axle
var lock_front := 40.0                 ## Nm per rad/s between the wheels of an axle, and the most it holds
var lock_rear := 0.0
var lock_centre := 0.0
var lock_max := 250.0

var grip := 1.0
var loose := 1.0                       ## more grip on loose ground (gravel, earth, grass): tyres with lugs
var rear_grip := 1.0                   ## the rear tyres' over the front ones': wider ones have more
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
	return [compact(), sport(), rally()]                      # Garage.specs() has them all


## The fighter (garage/jet.gd).
static func jet() -> CarSpec:
	var s := CarSpec.new()
	s.name = "Caccia"
	s.kind = "jet"
	s.order = 900
	s.sub = "Un motore, postbruciatore"
	s.facts = "%d km/h, da pilotare" % JetFlight.MOST_KMH
	s.races = false
	s.hull = [Vector3(1.5, 1.2, 12.6), Vector3(0, 1.95, -0.6)]
	s.circle = Vector2(15.0, 1.6)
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


## A six-cylinder with two big turbos and rear-wheel drive: 1000 metric horsepower (michi's wish, 31.12.2026). The boost
## needs a moment and high revs, wide rear tyres, a wing and long gears keep it on the road; without the aids it is wild.
static func sport() -> CarSpec:
	var s := CarSpec.new()
	s.name = "Sportiva"
	s.about = "Mille cavalli e trazione posteriore: con gli aiuti accesi si guida, senza va domata. La migliore per il drift."
	s.sim = "Turbo Straight-six"
	s.paint = Color(0.03, 0.10, 0.30)
	s.mass = 1390.0
	s.com = Vector3(0, 0.45, 0.06)
	s.inertia = Vector3(1980, 2160, 480)
	s.drag = 0.45
	s.downforce = 0.70
	s.curve = [Vector2(0, 130), Vector2(1000, 260), Vector2(2500, 560), Vector2(4000, 960), Vector2(5500, 1040),
			Vector2(7000, 1003.4), Vector2(7600, 900), Vector2(8000, 0)]
	s.turbo = 0.62
	s.boost_s = 0.60
	s.idle = 900.0
	s.limit = 7600.0
	s.engine_inertia = 0.17
	s.friction = Vector2(22.0, 0.0095)
	s.reverse = -3.9
	s.gears = [2.90, 1.95, 1.45, 1.12, 0.88, 0.70]
	s.final_drive = 3.1
	s.clutch_nm = 1500.0
	s.shift_s = 0.10
	s.pops = 1.0
	s.front_drive = 0.0
	s.lock_front = 0.0
	s.lock_rear = 90.0
	s.lock_max = 800.0
	s.grip = 1.20
	s.rear_grip = 1.12
	s.spring = Vector2(44000, 48000)
	s.bump = Vector2(3000, 3200)
	s.rebound = Vector2(4400, 4600)
	s.roll_bar = Vector2(23000, 9000)
	s.brakes = Vector2(3600, 1900)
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
	s.pops = 0.85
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
