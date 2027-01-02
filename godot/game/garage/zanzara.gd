extends RefCounted
## The 125 two-strokes of the nineties: 34 hp from a narrow band at the top, nothing below it. The numbers are in bike/bike_spec.gd, the model in godot/bikes/zanzara.py.


static func spec() -> CarSpec:
	return BikeSpec.sport_125()


static func ride(game: Game) -> Ride:
	return BikeRide.new(game, spec())
