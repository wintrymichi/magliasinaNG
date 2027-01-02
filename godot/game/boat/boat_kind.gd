class_name BoatKind
extends RefCounted
## The numbers of one boat; its hull comes from BoatLines (godot/boats). Our own boats, no copies of real ones.

var id := ""                           ## of BoatLines and of models/<id>.glb
var title := ""
var about := ""
var engine_line := ""                  ## for the menu's card
var power := 200000.0                  ## W that reach the water
var pull := 9000.0                     ## N, the most at a standstill
var top := 30.0                        ## m/s at which the propeller gives nothing any more
var turn := 0.50                       ## rad, of the drive or the rudder
var vector := 1.0                      ## part of the thrust that turns with it (1 outboard and outdrive, 0 a rudder behind a fixed propeller)
var fin := 0.10                        ## m2 of rudder or leg under water
var drag := 0.0042                     ## friction of the wet hull
var lift := 1.15                       ## of the bottom that is pressed into the water
var lean := 0.55                       ## how much it leans into a bend
var nose := 0.0                        ## m the centre of mass lies before the middle of the water it pushes away at rest
var high := 0.30                       ## of the centre of mass over the water
var sim := "Muscle V8"                 ## engine of godot/engine_sim, only for the sound
var idle := 700.0
var limit := 5200.0
var paint := Color(0.82, 0.83, 0.82)
var painted := true                    ## has the colours of the menu
var spray := 1.0


static func named(n: String) -> BoatKind:
	var k := BoatKind.new()
	k.id = n
	match n:
		"classica":
			k.title = "Motoscafo in mogano"
			k.about = "Legno e cromature come sul lago negli anni Sessanta. Morbido e comodo: alza la prua, poi plana."
			k.engine_line = "V8 entrobordo"
			k.power = 165000.0
			k.pull = 12500.0
			k.top = 25.0
			k.vector = 0.35
			k.fin = 0.085
			k.paint = Color(0.36, 0.12, 0.05)
			k.painted = false
		"offshore":
			k.title = "Motoscafo sportivo"
			k.about = "Carena a V profonda e due eliche: vola sulle onde. In curva si piega, a tutto gas salta."
			k.engine_line = "V8 compresso, due eliche"
			k.power = 330000.0
			k.pull = 19000.0
			k.top = 41.0
			k.turn = 0.42
			k.sim = "Supercharged V8"
			k.limit = 6000.0
			k.drag = 0.0034
			k.spray = 1.35
		"pesca":
			k.title = "Barca da pesca"
			k.about = "Leggera, con il fuoribordo: gira su sé stessa e arriva anche vicino a riva."
			k.engine_line = "Fuoribordo 60 CV"
			k.power = 30000.0
			k.pull = 3000.0
			k.top = 17.5
			k.turn = 0.62
			k.fin = 0.035
			k.high = 0.26
			k.sim = "Hot Hatch Four"
			k.idle = 800.0
			k.limit = 5600.0
			k.paint = Color(0.10, 0.36, 0.62)
			k.spray = 0.7
	return k
