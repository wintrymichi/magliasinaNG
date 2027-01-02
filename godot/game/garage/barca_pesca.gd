extends RefCounted
## A boat on the lakes (boat/).

static func spec() -> CarSpec:
	return Boat.make_spec("pesca")


static func ride(game: Game) -> Ride:
	return Boat.new(game, "pesca")
