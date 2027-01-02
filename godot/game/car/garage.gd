class_name Garage
## Everything the player can choose: the cars of CarSpec.all() and one file each in garage/ (garage/README.md).

const FOLDER := "res://garage/"
static var _scripts: Array[GDScript] = []
static var _by_name := {}                ## name of the spec -> script


static func _find() -> void:
	if not _scripts.is_empty():
		return
	for f in ResourceLoader.list_directory(FOLDER):        # also finds them in an exported game, where they have other names
		if f.ends_with(".gd"):
			_take(load(FOLDER + f))


static func _take(s: GDScript) -> void:
	_scripts.append(s)
	_by_name[s.spec().name] = s


## One more, from elsewhere (a test, later a mod).
static func add(s: GDScript) -> void:
	_find()
	if not s in _scripts:
		_take(s)


static func specs() -> Array[CarSpec]:
	_find()
	var more: Array[CarSpec] = []
	for s in _scripts:
		more.append(s.spec())
	more.sort_custom(func(a: CarSpec, b: CarSpec) -> bool: return a.order < b.order if a.order != b.order else a.name < b.name)
	return CarSpec.all() + more


## On four wheels.
static func cars() -> Array[CarSpec]:
	return specs().filter(func(s: CarSpec) -> bool: return s.kind == "car")


static func find(name: String) -> CarSpec:
	for s in specs():
		if s.name == name:
			return s
	return null


static func of_kind(kind: String) -> CarSpec:
	for s in specs():
		if s.kind == kind:
			return s
	return null


## A new one for this game; Game.ride_of keeps it.
static func make(game: Game, s: CarSpec) -> Ride:
	_find()
	return _by_name[s.name].ride(game) if s.kind != "car" else null
