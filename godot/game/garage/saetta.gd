extends RefCounted
## The small supersport with four cylinders: 120 hp, all of it above 10,000. The numbers are in bike/bike_spec.gd, the model in godot/bikes/saetta.py.


static func spec() -> CarSpec:
	return BikeSpec.sport_600()


static func ride(game: Game) -> Ride:
	return BikeRide.new(game, spec())
