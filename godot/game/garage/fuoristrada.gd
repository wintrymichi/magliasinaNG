extends RefCounted
## The off-road buggy: tubes, mud tyres of a metre, arms and dampers that move (godot/cars/fuoristrada.py, the same sizes there).


static func spec() -> CarSpec:
	var s := CarSpec.new()
	s.name = "Fuoristrada"
	s.order = 10
	s.about = "Telaio a tubi, gomme alte un metro e sospensioni lunghe: passa su prati, sterrati e gradini. Sull'asfalto è più lento e si corica in curva."
	s.sim = "Muscle V8"
	s.paint = Color(0.045, 0.048, 0.052)
	s.mass = 1480.0
	s.com = Vector3(0, 0.70, 0.10)
	s.inertia = Vector3(2100, 2350, 640)

	s.wheelbase = 2.84
	s.track = 1.84
	s.radius = 0.49
	s.hub = 0.754
	s.travel = 0.44
	s.wheel_inertia = 5.0
	# wide enough for the tyres, high enough to go over what they climb; the cabin with the spare wheel
	s.hull = [Vector3(2.10, 0.52, 3.84), Vector3(0, 0.76, 0)]
	s.cab = [Vector3(1.20, 0.72, 2.20), Vector3(0, 1.38, 0.62)]

	s.file = "fuoristrada"
	s.eyes = [Vector3(0, 1.42, -0.92), Vector3(-0.30, 1.325, 0.13)]
	s.dials = [Vector3(-0.368, 1.060, -0.512), 0.136, 240.0, 1.600]
	s.rim = 0.232
	s.blocks = true
	s.chase = Vector2(6.7, 1.40)
	s.circle = Vector2(7.4, 0.95)
	s.drag = 0.95
	s.downforce = 0.05

	s.curve = [Vector2(0, 260), Vector2(1000, 430), Vector2(2000, 540), Vector2(3200, 610), Vector2(4400, 625), Vector2(5600, 590),
			Vector2(6300, 510), Vector2(6700, 0)]
	s.idle = 750.0
	s.limit = 6400.0
	s.engine_inertia = 0.26
	s.friction = Vector2(26.0, 0.011)
	s.gears = [3.10, 2.10, 1.52, 1.16, 0.92]
	s.reverse = -3.3
	s.final_drive = 6.2
	s.clutch_nm = 950.0
	s.shift_s = 0.18

	s.front_drive = 0.42
	s.lock_front = 60.0
	s.lock_rear = 140.0
	s.lock_centre = 90.0
	s.lock_max = 900.0

	s.grip = 0.86
	s.loose = 1.48
	# soft: at rest the wheels have 18 cm to hang down and 26 cm to go up
	s.spring = Vector2(19200, 22050)
	s.bump = Vector2(1900, 2150)
	s.rebound = Vector2(3000, 3400)
	s.roll_bar = Vector2(9000, 7000)
	s.brakes = Vector2(3700, 2200)
	s.handbrake = 5200.0
	return s
