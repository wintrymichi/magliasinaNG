class_name Ride
extends Node3D
## Something the player moves that is not a car on four wheels: the jet, a boat, a motorbike, a person (garage/README.md). It answers for the
## car in Game: where it starts, what it does in every step and picture, its keys and its view. The game's one body goes on being game.car.

var game: Game
var spec: CarSpec
var on := false
var paint := Color.WHITE
var only_words := true                 ## no speedometer of the car: it has its own, or none


func _init(g: Game) -> void:
	game = g


## Reads its files beside everything else, before board() (load() on the main thread could wait for the map's threads for ever).
func fetch() -> void:
	pass


## It takes the car's place: game.car.fly(mover, spec, boxes), its own model is seen. Call super first.
func board() -> void:
	on = true
	game.destruction.on = false
	game.damage.set_mode(CarDamage.OFF)
	game.car_sound.away = true
	game.camera.mode = 0
	game.body.visible = false


## Something else takes its place. Returns where that must go, {}: it can stand where this one stood. Call super.
func leave() -> Dictionary:
	on = false
	game.car.fly(null)
	game.destruction.on = Driving.get_option("breaking") == 1
	game.damage.set_mode(Driving.get_option("damage"))
	game.car_sound.away = false
	game.camera.mode = 0
	game.body.visible = true
	return {}


## Where it starts when it is chosen in the menu.
func home() -> Dictionary:
	return game._safe if game._safe else game._find_spawn("magliaso_paese")


## Where it goes when the menu says `place`.
func place_for(place: Dictionary) -> Dictionary:
	return place


func before_jump(_place: Dictionary) -> void:
	pass


## Puts it there (`at` is on the ground if there is one). Returns the speeds that it has when the game lets it go, []: none.
func put(at: Vector3, place: Dictionary) -> Array:
	game.car.place(at, place.yaw)
	return []


## The map must be there first.
func must_wait() -> bool:
	return not game.world.ready_at(game.car.global_position)


func airborne() -> bool:
	return false


## May the player get out or change now?
func may_leave() -> bool:
	return game.car.linear_velocity.length() < 2.0


## Every physics step, before the body's own.
func tick(_dt: float) -> void:
	pass


## Every picture: the model, the view, the sound. `t`: the body between two steps.
func show_at(_t: Transform3D, _dt: float) -> void:
	pass


## The inputs, every picture.
func hands(_dt: float) -> void:
	pass


## The pressed keys that are its own. True if it took the event.
func takes(_e: InputEvent) -> bool:
	return false


## The key "reset".
func back() -> void:
	game.jump_to(home())


## A model of it that stands there while the player is elsewhere, or null.
func standing(_paint: Color) -> Node3D:
	return null


## For the motion blur: {"car": its box's Transform3D, "half": Vector3}, {}: none.
func blur_box() -> Dictionary:
	return {}
