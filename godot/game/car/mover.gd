class_name Mover
extends RefCounted
## What moves the game's one body in place of wheels and engine: the jet's wings, a hull in the water, legs (garage/README.md).

var rolls := false                     ## on car.wheels with car.engine: then tyres leave marks and the exhaust bangs as a car's


## One physics step. Forces on `car`, and car.speed (m/s, forwards) must be set.
func step(_car: Car, _dt: float) -> void:
	pass
