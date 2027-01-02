extends RefCounted
## The litre superbike: 205 hp at 199 kg. Held back by the front wheel, not by the engine. The numbers are in bike/bike_spec.gd, the model in godot/bikes/tempesta.py.


static func spec() -> CarSpec:
	return BikeSpec.sport_1000()


static func ride(game: Game) -> Ride:
	return BikeRide.new(game, spec())
