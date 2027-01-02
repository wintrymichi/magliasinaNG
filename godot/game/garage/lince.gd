extends RefCounted
## A naked with three cylinders in a row and 118 hp: torque everywhere. The numbers are in bike/bike_spec.gd, the model in godot/bikes/lince.py.


static func spec() -> CarSpec:
	return BikeSpec.naked_800()


static func ride(game: Game) -> Ride:
	return BikeRide.new(game, spec())
