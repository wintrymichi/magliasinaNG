extends Node
## How the car is driven, and in how much traffic: gearbox, clutch, aids, drift mode (autoload Driving), kept in user://driving.cfg.
## The same shape as Settings and Graphics, so that the menu makes its page from OPTIONS. The game puts it on the car.

signal changed(key: String)

const FILE := "user://driving.cfg"
const AUTOMATIC := 0
const SEQUENTIAL := 1
const LEVER := 2
const AIDS := ["abs", "traction", "stability"]
## key -> [Italian name, names of the choices, default, what it does]
const OPTIONS := {
	"mode": ["Modalità di guida", ["Normale", "Drift"], 0,
			"Drift: più sterzo, freno a mano più forte, retro più leggero; trazione e stabilità restano spente."],
	"gearbox": ["Cambio", ["Automatico", "Sequenziale", "Leva ad H"], 0,
			"Sequenziale: una marcia su o giù. Leva ad H: un tasto per ogni marcia, anche di un cambio da volante."],
	"clutch": ["Frizione", ["Automatica", "Manuale"], 0,
			"Manuale: per cambiare va premuta, e il motore si può spegnere. Vale solo senza il cambio automatico."],
	"abs": ["ABS", ["No", "Sì"], 1, "Le ruote non si bloccano in frenata, così l'auto continua a sterzare."],
	"traction": ["Controllo di trazione", ["No", "Sì"], 1, "Toglie gas quando le ruote pattinano."],
	"stability": ["Controllo di stabilità", ["No", "Sì"], 1, "Frena una ruota quando l'auto comincia a girarsi."],
	"steer_help": ["Aiuto al controsterzo", ["No", "Sì"], 1,
			"Quando il retro scivola, lo sterzo gira un po' da solo dalla parte giusta. Utile con la tastiera."],
	"wet_grip": ["Strada bagnata più scivolosa", ["No", "Sì"], 1,
			"Con la pioggia si frena più lungo e si tiene meno in curva. In galleria la strada resta asciutta."],
	"jet_assist": ["Aiuto al volo (caccia)", ["No", "Sì"], 1,
			"Il caccia si raddrizza da solo, non va in stallo e tira su prima di toccare terra. Senza, si possono fare le acrobazie."],
	"bike_aid": ["Aiuto alla guida (moto)", ["No", "Sì"], 1,
			"Il pilota dosa gas, freni e piega: impennate e stoppie restano in equilibrio. Senza, se esageri ti ribalti o scivoli."],
	"damage": ["Danni all'auto", ["No", "Solo da vedere", "Completi"], 2,
			"Completi: un urto forte rovina anche sterzo, gomme e motore. Rimettere l'auto in strada la ripara."],
	"breaking": ["Distruzione", ["No", "Sì"], 1,
			"Muri delle case, guardrail, alberi, pali e cartelli si rompono se l'urto è abbastanza forte."],
	"traffic": ["Traffico", ["No", "Poco", "Normale", "Tanto", "Ora di punta"], 2,
			"Cambia con l'ora del giorno. Ora di punta: sempre come alle 17:30, con la coda alla dogana di Ponte Tresa. Nelle gare la strada è chiusa."],
	"people": ["Gente per strada", ["Nessuno", "Poca", "Normale", "Tanta"], 2,
			"Passanti sui marciapiedi: parlano, si spaventano, rispondono al clacson. A piedi ci si può fermare a chiacchierare."],
}

var _cfg := ConfigFile.new()


func _ready() -> void:
	_cfg.load(FILE)


func get_option(key: String) -> int:
	return clampi(int(_cfg.get_value("driving", key, OPTIONS[key][2])), 0, OPTIONS[key][1].size() - 1)


func set_option(key: String, choice: int) -> void:
	_cfg.set_value("driving", key, choice)
	_cfg.save(FILE)
	changed.emit(key)


## The next choice of `key`; returns its Italian name.
func turn(key: String) -> String:
	var names: Array = OPTIONS[key][1]
	set_option(key, (get_option(key) + 1) % names.size())
	return names[get_option(key)]


## Puts all the choices on a car.
func apply(car: Car) -> void:
	car.engine.automatic = get_option("gearbox") == AUTOMATIC
	car.engine.own_clutch = get_option("clutch") == 1 and not car.engine.automatic
	car.abs_aid = get_option("abs") == 1
	car.traction_aid = get_option("traction") == 1
	car.stability_aid = get_option("stability") == 1
	car.steer_aid = get_option("steer_help") == 1
	car.drift = get_option("mode") == 1
