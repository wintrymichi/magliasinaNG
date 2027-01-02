# The garage: everything the player can move

One file a vehicle, `<id>.gd`. The game finds it by folder (`Garage`, car/garage.gd): there is no list to edit, so threads do not clash.
The three cars of the beginning are still in `CarSpec.all()`.

```gdscript
extends RefCounted

static func spec() -> CarSpec:           # the numbers, the name and the text for the menu
	var s := CarSpec.new()
	s.name = "Fuoristrada"
	s.kind = "car"                       # car, jet, boat, bike, foot
	s.order = 10                         # place in the menu, after the cars of CarSpec.all()
	...
	return s

static func ride(game: Game) -> Ride:    # only for what does not drive on four wheels
	return Boat.new(game)
```

## With four wheels (kind "car")

Everything is in `CarSpec`: engine and drive as always, and the size: `wheelbase`, `track`, `hub`, `radius`, `travel`, `wheel_inertia`, `hull`, `cab`
(what collides), `file` (car/models/<file>.glb), `eyes`, `dials`, `rim`, `blocks`, `rim_colour`, `pipes`, `pops`, `tread`, `chase`, `circle`. Left alone they are the compact
car's. `races = false` keeps it out of the hill climbs.

## All else: a `Ride` (car/ride.gd)

The game has ONE moving body, `game.car` (RigidBody3D). Map, origin, things that break, traffic and sounds follow it. A ride puts a `Mover`
(car/mover.gd) in the place of wheels and engine, as the jet does (air/jet.gd, air/flight.gd): in `board()` it calls
`game.car.fly(mover, spec, boxes)`; then the body has the mass, the boxes and the forces of the ride. This holds for a person on foot too: what was driven stays
behind as a `Parked`, and the person's small body is the moving one. So lamps, walls and traffic need to know nothing new.

`game.ride` is the ride in use, null in a car. Ask `game.ride.airborne()` and the like, never the name of a ride.

## Getting out and in

- `game.step_out()`: the vehicle stays as a `Parked`, the player stands beside it (kind "foot"; without one it says so).
- `Parked`: a body that stands, in the group "enterable", with `spec`, `paint` and `door()`. Anything in that group with these three can be got into.
- `game.step_in(parked)`, `game.nearest_to_enter(metres)`.
- `game.board(spec, paint, at)`: changes to any vehicle on the spot, `at` is a Transform3D in the scene.
- Action "enter" (key N): `game.enter()` does either of the two. A gamepad may call it in its own way.
- A `Parked` looks as new: dents of the car that was left are not kept yet. The last six stay; a jump to another place clears them.

## Controls

Actions of a ride begin with its kind and `_` (`jet_`, `boat_`, `bike_`, `foot_`): keys may mean something else in each (`Controls.group_of`).
