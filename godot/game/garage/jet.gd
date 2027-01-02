extends RefCounted
## The fighter (air/).

static func spec() -> CarSpec:
	return CarSpec.jet()


static func ride(game: Game) -> Ride:
	return game.jet
