extends RefCounted
## The 350 single, after michi's own bike. The numbers are in bike/bike_spec.gd, the model in godot/bikes/gekko.py.


static func spec() -> CarSpec:
	return BikeSpec.single_350()


static func ride(game: Game) -> Ride:
	return BikeRide.new(game, spec())
