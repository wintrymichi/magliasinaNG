class_name MapPlaces
extends RefCounted
## What can be looked for on the map: every address of Ticino with its number, villages, passes, mountains and lakes (godot/export/map/places.py
## makes the file), and the starting places of the zones that are installed.

const FILE := "res://ui/map/places.bin"
const SHORT := {"v": "via", "pza": "piazza", "pzza": "piazza", "vle": "viale", "str": "strada", "sta": "santa", "s": "san"}

## The starting places of the map (beamng/ticino/dati/spots.json) as a traveller writes them.
const SPOTS := {"lugano_lungolago": "Lugano, lungolago", "lugano_lac": "Lugano, LAC", "lugano_terminale": "Lugano, terminale dei bus",
	"lugano_cornaredo": "Lugano, Cornaredo", "paradiso": "Paradiso", "gandria": "Gandria", "melide": "Melide", "morcote": "Morcote",
	"riva_san_vitale": "Riva San Vitale", "mendrisio": "Mendrisio, centro storico", "foxtown": "Mendrisio, outlet", "serfontana": "Morbio, Serfontana",
	"chiasso": "Chiasso, corso e dogana", "agno_aeroporto": "Agno, aeroporto", "manno": "Manno", "rivera": "Rivera", "cadenazzo": "Cadenazzo, semafori",
	"bellinzona_castelgrande": "Bellinzona, Castelgrande", "bellinzona_collegiata": "Bellinzona, Collegiata", "montebello": "Bellinzona, Montebello",
	"sasso_corbaro": "Bellinzona, Sasso Corbaro", "locarno": "Locarno, Piazza Grande", "locarno_castello": "Locarno, Castello Visconteo",
	"madonna_del_sasso": "Orselina, Madonna del Sasso", "ascona": "Ascona", "verzasca": "Diga della Verzasca", "corippo": "Corippo",
	"lavertezzo": "Lavertezzo", "sonogno": "Sonogno", "foroglio": "Foroglio", "bosco_gurin": "Bosco Gurin", "mogno": "Mogno", "biasca": "Biasca",
	"giornico": "Giornico", "faido": "Faido", "ambri": "Ambrì, Gottardo Arena", "airolo": "Airolo", "gottardo": "Passo del San Gottardo"}
## How the name of a mountain begins in Italian: the register has many in dialect or German beside it.
const PEAKS := ["Monte ", "Pizzo ", "Piz ", "Cima ", "Poncione ", "Motto ", "Madone ", "Corno ", "Punta ", "Sasso ", "Denti "]

var _a := {}
var _streets := PackedStringArray()
var _towns := PackedStringArray()        # "6983 Magliaso"
var _numbers := PackedStringArray()
var _names := PackedStringArray()        # of villages and the like
var _kinds := PackedStringArray()
var _keys := PackedStringArray()         # of each street, as it is compared: " via cantonale 6983 magliaso"
var _name_keys := PackedStringArray()
var _bare_streets := PackedStringArray()
var _spots: Array[Dictionary] = []       # starting places: title, key, at, place


## Takes some tenths of a second: call it on a worker thread.
func load_file() -> bool:
	var f := FileAccess.open(FILE, FileAccess.READ)
	if f == null:
		return false
	var size := f.get_32()
	var b := f.get_buffer(f.get_length() - 4).decompress(size, FileAccess.COMPRESSION_GZIP)
	if b.size() != size or b.slice(0, 4).get_string_from_ascii() != "MRDS" or b.decode_s32(4) != 1:
		return false
	var at := 12
	for i in b.decode_s32(8):
		var n := b.decode_s32(at + 20)
		var kind := char(b[at + 16])
		var bytes: int = n * {"i": 4, "h": 2, "b": 1}[kind]
		var raw := b.slice(at + 24, at + 24 + bytes)
		_a[b.slice(at, at + 16).get_string_from_ascii()] = raw.to_int32_array() if kind == "i" else raw
		at += 24 + bytes
	var text := b.slice(at + 4).get_string_from_utf8().split("\n")
	var c: PackedInt32Array = _a.counts
	var towns := PackedStringArray()         # each with its commune, which is looked through too
	_streets = text.slice(0, c[0])
	towns = text.slice(c[0], c[0] + c[1])
	_numbers = text.slice(c[0] + c[1], c[0] + c[1] + c[2])
	_names = text.slice(c[0] + c[1] + c[2], c[0] + c[1] + c[2] + c[3])
	_kinds = text.slice(c[0] + c[1] + c[2] + c[3], c[0] + c[1] + c[2] + c[3] + c[4])
	var bare_towns := PackedStringArray()
	for t in towns:
		_towns.append(t.get_slice("\t", 0))
		bare_towns.append(MapRoads.bare(t.replace("\t", " ")))
	for i in _streets.size():
		_bare_streets.append(MapRoads.bare(_streets[i]))
		_keys.append(" %s %s" % [_bare_streets[i], bare_towns[_a.town[i]]])
	for n in _names:
		_name_keys.append(" " + MapRoads.bare(n))
	towns()                                  # here, or two threads might fill the list at once
	return true


func set_spots(spawns: Array[Dictionary]) -> void:
	_spots.clear()
	for s in spawns:
		# only the chosen ones: the villages are in the list of names, and the others have names of the building ("mid", "race_101")
		if not s.name.begins_with("spot_"):
			continue
		var t := GameMenu.pretty(s.name)
		_spots.append({"title": t, "key": " " + MapRoads.bare(t), "at": MapRoads.from_tile(s.tile, s.p), "place": s})


func spots() -> Array[Dictionary]:
	return _spots


## The best finds for what was typed, best first. Each: title, sub (town or kind), at (map metres), m (how near the map should go),
## and street, number (an address) or place (a starting place, for Game.jump_to).
func search(text: String, here: Vector2, most := 8) -> Array[Dictionary]:
	var words := PackedStringArray()
	var number := ""
	for w in MapRoads.bare(text.to_lower().replace("p.zza", "piazza").replace("p.za", "piazza")).split(" ", false):
		if number == "" and words and w[0].is_valid_int() and (w.length() < 4 or not w.is_valid_int()):
			number = w
		elif number and w.length() == 1 and number.is_valid_int() and not w.is_valid_int():
			number += w                          # "12 a"
		else:
			words.append(w)
	if words.is_empty():
		return []
	for i in words.size() - 1:                   # the last word may not be finished yet
		words[i] = SHORT.get(words[i], words[i])
	if words.size() == 1 and words[0].length() < 2:
		return []
	var found := []                              # [cost, kind, number in its list]
	for i in _keys.size():
		if _all_in(words, _keys[i]):
			var mid := _middle(i)
			var cost := minf(mid.distance_to(here) / 1000.0, 60.0)
			if not (" " + words[0]) in " " + _bare_streets[i]:
				cost += 80.0                         # only the town was named
			elif _bare_streets[i].begins_with(words[0]):
				cost -= 10.0
			var typed := " ".join(words)
			if typed == _bare_streets[i] or typed.begins_with(_bare_streets[i] + " "):
				cost -= 40.0
			if number and _find_number(i, number) < 0:
				cost += 45.0
			found.append([cost, 0, i])
	if number == "":
		for i in _names.size():
			if _all_in(words, _name_keys[i]):
				var cost := minf(_place_at(i).distance_to(here) / 1000.0, 60.0) * 0.5 - float(_a.rank[i]) * 12.0 + 20.0
				if _name_keys[i].strip_edges() == " ".join(words):
					cost -= 60.0
				found.append([cost, 1, i])
		for i in _spots.size():
			if _all_in(words, _spots[i].key):
				found.append([minf(_spots[i].at.distance_to(here) / 1000.0, 60.0) * 0.5 - 30.0, 2, i])
	found.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	var out: Array[Dictionary] = []
	var seen := {}
	for f: Array in found:
		var r := _result(f[1], f[2], number)
		var k := "%s|%s" % [r.title, r.sub]
		if not seen.has(k):
			seen[k] = true
			out.append(r)
			if out.size() == most:
				break
	return out


static func _all_in(words: PackedStringArray, key: String) -> bool:
	for w in words:
		if not (" " + w) in key:
			return false
	return true


func _result(kind: int, i: int, number: String) -> Dictionary:
	if kind == 2:
		return {"title": _spots[i].title, "sub": "Punto di partenza", "at": _spots[i].at, "m": 2.5, "place": _spots[i].place}
	if kind == 1:
		return {"title": _names[i], "sub": _kinds[_a.kind[i]], "at": _place_at(i), "m": WIDE.get(_kinds[_a.kind[i]], 2.5)}
	var r := {"title": _streets[i], "sub": _towns[_a.town[i]], "street": _streets[i], "at": _middle(i), "m": 2.5, "line": i}
	if number:
		var n := _find_number(i, number)
		if n >= 0:
			r.number = _numbers[n]
			r.title += " " + r.number
			r.at = _address_at(n)
			r.m = 0.6
		else:
			r.sub += ", il numero %s non c'è" % number.to_upper()
	return r


## How wide the map shows a large thing, metres a pixel.
const WIDE := {"Lago": 15.0, "Valle": 10.0, "Regione": 20.0, "Montagna": 5.0, "Ghiacciaio": 5.0, "Zona": 5.0, "Passo": 5.0, "Paese": 4.0}


func _place_at(i: int) -> Vector2:
	return Vector2(_a.px[i], _a.py[i]) * 0.1


## The villages and lakes of Ticino, each once: [map metres, name, lake or not], for a map without the printed sheet. Of the several names a
## place has in the register (Lugano, Ligiaun) the one the post uses.
func towns() -> Array:
	if _labels.is_empty():
		var post := {}
		for t in _towns:
			post[t.get_slice("\t", 0).substr(5)] = true
		for i in _names.size():
			var kind := _kinds[_a.kind[i]]
			if post.has(_names[i]) and kind == "Paese" or kind == "Lago" and _names[i].begins_with("Lago "):
				_labels.append([_place_at(i), _names[i], kind == "Lago", _a.rank[i]])
				post.erase(_names[i])
		_labels.sort_custom(func(a: Array, b: Array) -> bool: return a[3] > b[3])
	return _labels


var _labels := []


## What a map of a few kilometres shows by name, the most important first: [map metres, name, "town", "lake", "part" or "peak"].
func labels(r: Rect2) -> Array:
	var out := []
	for t: Array in _labels:
		if r.has_point(t[0]):
			out.append([t[0], t[1], "lake" if t[2] else "town"])
	var rest := []
	for i in _names.size():
		var kind := _kinds[_a.kind[i]]
		if kind != "Quartiere" and (kind != "Montagna" and kind != "Collina" or _a.rank[i] < 3):
			continue
		if r.has_point(_place_at(i)) and (kind == "Quartiere" or PEAKS.any(func(b: String) -> bool: return _names[i].begins_with(b))):
			rest.append([_place_at(i), _names[i], "part" if kind == "Quartiere" else "peak", _a.rank[i] + (0 if kind == "Quartiere" else 2)])
	rest.sort_custom(func(a: Array, b: Array) -> bool: return a[3] > b[3])
	var seen := {}                               # a part of a town can have two points
	return (out + rest).filter(func(l: Array) -> bool:
		var first := not seen.has(l[1])
		seen[l[1]] = true
		return first)


## The village nearest to `p`, "" where there is none for `reach` metres.
func town_near(p: Vector2, reach: float) -> String:
	var out := ""
	for t: Array in _labels:
		if not t[2] and p.distance_to(t[0]) < reach:
			reach = p.distance_to(t[0])
			out = t[1]
	return out


func _address_at(n: int) -> Vector2:
	return Vector2(_a.ax[n], _a.ay[n]) * 0.1


## The address in the middle of the street's list: on the street, which the mean of a bent one is not.
func _middle(i: int) -> Vector2:
	return _address_at((_a.first[i] + _a.first[i + 1]) / 2)


func _find_number(i: int, number: String) -> int:
	for n in range(_a.first[i], _a.first[i + 1]):
		if _numbers[n].to_lower() == number:
			return n
	for n in range(_a.first[i], _a.first[i + 1]):
		if number.is_valid_int() and _numbers[n].begins_with(number) and not _numbers[n].substr(number.length(), 1).is_valid_int():
			return n                         # 12 is looked for, and there are 12a and 12b
	return -1


## The addresses in a rectangle of map metres, for the house numbers on the map: [at, number]. The lists are sorted by street, so a grid is
## made the first time.
var _grid := {}


func numbers_in(r: Rect2, most := 400) -> Array:
	if _grid.is_empty():
		for n in _numbers.size():
			var c := Vector2i(floori(_a.ax[n] / 2560.0), floori(_a.ay[n] / 2560.0))
			if not _grid.has(c):
				_grid[c] = PackedInt32Array()
			_grid[c].append(n)
	var out := []
	for cy in range(floori(r.position.y / 256.0), floori(r.end.y / 256.0) + 1):
		for cx in range(floori(r.position.x / 256.0), floori(r.end.x / 256.0) + 1):
			for n: int in _grid.get(Vector2i(cx, cy), PackedInt32Array()):
				var at := _address_at(n)
				if r.has_point(at) and _numbers[n] and not "." in _numbers[n]:      # 960b.99 is a shed
					out.append([at, _numbers[n]])
					if out.size() >= most:
						return out
	return out


func ready() -> bool:
	return not _a.is_empty()
