extends RefCounted
## The tank: 56 tonnes on two tracks, a turret that looks where the player looks, a 120 mm gun (tank/, model in godot/tank).


static func spec() -> CarSpec:
	var s := CarSpec.new()
	s.name = "Carro armato"
	s.kind = "tank"
	s.order = 60
	s.about = "56 tonnellate su due cingoli: passa attraverso le case e sopra le auto, e gira sul posto. La torretta segue dove guardi, il cannone fa il resto."
	s.sub = "Diesel, due cingoli"
	s.facts = "1500 CV, 56 t, 70 km/h"
	s.sim = "Semi-truck Diesel"
	s.paint = Color(0.345, 0.365, 0.225)
	s.mass = 56000.0
	s.com = Vector3(0, 1.05, 0.05)
	s.inertia = Vector3(270000, 313000, 78000)
	s.hull = [Vector3(3.62, 1.05, 7.30), Vector3(0, 1.02, 0)]
	s.chase = Vector2(10.5, 3.1)
	s.circle = Vector2(11.5, 1.3)
	s.idle = 650.0
	s.limit = 2150.0
	s.pops = 0.0
	s.tread = 0.58
	s.races = false
	return s


static func ride(game: Game) -> Ride:
	return Tank.new(game, spec())
