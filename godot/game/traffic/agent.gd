class_name TrafficAgent
extends RefCounted
## One car of the traffic. `s` is its front bumper, metres along the link it is on.

enum { INSIDE, OUT, IN }               ## where it goes: anywhere, to a customs post, from one

var id := 0
var kind := 0                           ## number in TrafficKinds.ALL
var paint := 0.0
var plate := -1                         ## its number; a million and more: an Italian one
var long := 4.3
var link := 0
var s := 0.0
var v := 0.0
var a := 0.0
var goal := INSIDE
var pace := 1.0                         ## of the speed that is usual there
var headway := 1.3                      ## s
var push := 1.6                         ## m/s2
var next := -2                          ## the way across it will take; -1: its road ends there, -2: not chosen yet
var trail := PackedInt32Array()         ## links behind it, the last one first: long cars still stand on them
var holds := []                         ## ways across that are kept free for it: [way, metres since it was left or -1]
var asked := -1                         ## link at whose end it may go on
var waited := 0.0                       ## s at a line
var gave_at := -100.0                   ## when it last let somebody in from the side
var post_at := -1.0                     ## when the customs lets it go
var change_in := 0.0                    ## s until it thinks of changing lane again
var turn := 0                           ## -1 left, 1 right: the indicator
var shift := Vector3.ZERO               ## the rest of a change of lane, fades
var lift := 0.0                         ## what a ray found the road higher than the file says
var body := false                       ## not driven: the player, or a car that was hit and is a body of the physics now
var held_up := 0.0                      ## s it has been standing behind the player or a wreck
var kept := 0.0                         ## s it has been standing because somebody is in its way (_guard)
var free_till := -1.0                   ## and until when it does not look at that, so that nobody waits for ever
var soon: Array = []                    ## its places in the next moments, made when `soon_at` is not this step
var soon_at := -1.0
var around := 0.0                       ## metres it still has to go to be past what stands in its lane
var wide_of := 2.7                      ## how far it has to pull out for that (m)
var beside := 0.0                       ## of a body: how far to the right of the lane's middle it stands (m)
var aside := 0.0                        ## how far to the left it drives for that (m)
var veer := 0.0                         ## change of that for each metre
var roll := 0.0                         ## how far its wheels have turned (rad)
var lamp := 0.0                         ## brake lamps
var far2 := 0.0                         ## squared distance to the player
var gone := false
## Places in the last two steps: middle of the axles, the way it looks; metres from the corner of tile `base`.
var p0 := Vector3.ZERO
var d0 := Vector3.FORWARD
var p1 := Vector3.ZERO
var d1 := Vector3.FORWARD
var born := true


## What the shader gets: lamps (1 brake, 2 left, 4 right) and the plate. Many who cross the border come from Italy.
func signs(lamps: int) -> float:
	if plate < 0:
		var h := absi(hash(id * 7 + 1))
		plate = h % 1000000 + (1000000 if (h / 1000000) % 100 < (0 if kind == TrafficKinds.BUS else (60 if goal != INSIDE else 12)) else 0)
	return lamps + plate * 8.0
