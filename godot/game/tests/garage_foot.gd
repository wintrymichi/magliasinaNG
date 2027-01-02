extends RefCounted
## The least that a Ride needs: a person who stands and slides where the test says. Stands in until garage/foot.gd is there, and is an example.


class Legs extends Mover:
	var walk := Vector3.ZERO

	func step(car: Car, _dt: float) -> void:
		car.linear_velocity = Vector3(walk.x, car.linear_velocity.y, walk.z)
		car.speed = walk.length()


class Foot extends Ride:
	var legs := Legs.new()

	func board() -> void:
		super()
		var c := CapsuleShape3D.new()
		c.radius = 0.25
		c.height = 1.75
		game.car.fly(legs, spec, [[c, Vector3(0, 0.88, 0)]])
		game.car.axis_lock_angular_x = true
		game.car.axis_lock_angular_y = true
		game.car.axis_lock_angular_z = true

	func show_at(t: Transform3D, _dt: float) -> void:
		game.camera.global_transform = t * Transform3D(Basis(), Vector3(0, 1.8, 3.0))


static func spec() -> CarSpec:
	var s := CarSpec.new()
	s.name = "A piedi"
	s.kind = "foot"
	s.races = false
	s.mass = 80.0
	s.com = Vector3(0, 0.9, 0)
	s.inertia = Vector3(20, 4, 20)
	s.hull = [Vector3(0.5, 1.75, 0.5), Vector3(0, 0.88, 0)]
	return s


static func ride(game: Game) -> Ride:
	return Foot.new(game)
