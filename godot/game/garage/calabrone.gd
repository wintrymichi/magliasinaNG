extends RefCounted
## An off-road two-stroke of 300 cc on road wheels: 50 hp at 112 kg, tall and short-tempered. The numbers are in bike/bike_spec.gd, the model in godot/bikes/calabrone.py.


static func spec() -> CarSpec:
	return BikeSpec.motard_300()


static func ride(game: Game) -> Ride:
	return BikeRide.new(game, spec())
