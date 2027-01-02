extends RefCounted
## A learner's naked with a four-stroke of 15 hp: everything has to be wrung out of it. The numbers are in bike/bike_spec.gd, the model in godot/bikes/grillo.py.


static func spec() -> CarSpec:
	return BikeSpec.naked_125()


static func ride(game: Game) -> Ride:
	return BikeRide.new(game, spec())
