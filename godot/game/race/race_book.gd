class_name RaceBook
extends RefCounted
## The hill climbs and stages (races.json, made by `python -m shared.races` out of BeamNG's missions) and the player's
## best runs: user://races/times.json and one ghost a race. `--times=<folder>` keeps a test away from the player's own.

const FILE := "res://race/races.json"
const KEEP := 5                           ## best runs kept of each race
const KINDS := {"climb": "Cronoscalate", "rally": "Prove speciali"}
const MEDALS := ["gold", "silver", "bronze"]
const MEDAL_NAMES := {"gold": "Oro", "silver": "Argento", "bronze": "Bronzo", "": ""}
const MEDAL_COLOURS := {"gold": Color("e8b83a"), "silver": Color("c3ccd4"), "bronze": Color("c07a45"), "": Color("a9b7c2")}

var races: Array = []
var show_ghost := true
var _times := {}                          # race id -> [{t, splits, car, day, penalty}], the best first
var _dir := ""


func _init() -> void:
	races = JSON.parse_string(FileAccess.get_file_as_string(FILE)).races
	for r: Dictionary in races:
		for g: Dictionary in [r.start] + r.gates:
			g.tile = Vector2i(int(g.tile[0]), int(g.tile[1]))
			g.p = Vector3(g.p[0], g.p[1], g.p[2])
	_dir = Game.option("times", "user://races")
	DirAccess.make_dir_recursive_absolute(_dir)
	var kept: Variant = null
	if FileAccess.file_exists(_dir.path_join("times.json")):
		kept = JSON.parse_string(FileAccess.get_file_as_string(_dir.path_join("times.json")))
	if kept is Dictionary:
		_times = kept.get("times", {})
		show_ghost = kept.get("ghost", true)


func find(part: String) -> Dictionary:
	for r: Dictionary in races:
		if part.to_lower() in str(r.id).to_lower():
			return r
	return {}


## The whole road is in the installed zones.
func playable(r: Dictionary, index: ZoneIndex) -> bool:
	return r.tiles.all(func(k: String) -> bool: return index.tiles.has(ZoneIndex.key(k)))


func best(id: String) -> Array:
	return _times.get(id, [])


## Keeps a run if it is among the best ones. Returns its rank, 0 for the best, or -1.
func add(id: String, run: Dictionary) -> int:
	var all: Array = _times.get_or_add(id, [])
	var at := all.find_custom(func(b: Dictionary) -> bool: return run.t < b.t)
	if at < 0:
		at = all.size()
	if at >= KEEP:
		return -1
	all.insert(at, run)
	all.resize(mini(all.size(), KEEP))
	save()
	return at


func set_ghost(on: bool) -> void:
	show_ghost = on
	save()


func save() -> void:
	# first beside it: a game that is closed in the middle does not lose the times
	var file := _dir.path_join("times.json")
	var f := FileAccess.open(file + ".new", FileAccess.WRITE)
	if f == null:
		push_error("cannot write " + file)
		return
	f.store_string(JSON.stringify({"version": 1, "ghost": show_ghost, "times": _times}, "\t"))
	f.close()
	DirAccess.rename_absolute(file + ".new", file)


func save_ghost(id: String, g: RaceGhost.Tape) -> void:
	g.save(_dir.path_join(id + ".ghost"))


func ghost(id: String) -> RaceGhost.Tape:
	return RaceGhost.Tape.read(_dir.path_join(id + ".ghost"))


static func medal(r: Dictionary, t: float) -> String:
	for m: String in MEDALS:
		if t <= r[m]:
			return m
	return ""


## 95.234 -> "1:35.23"
static func clock(t: float, digits := 2) -> String:
	var unit := int(pow(10, digits))
	var n := floori(t * unit + 0.0001)      # as a stopwatch: never better than it was
	var s := "%d:%02d" % [n / unit / 60, n / unit % 60]
	return s + "." + str(n % unit).pad_zeros(digits) if digits > 0 else s


static func gap(d: float, digits := 2) -> String:
	return ("+" if d >= 0.0 else "−") + String.num(absf(d), digits).pad_decimals(digits)
