class_name MapRoads
extends RefCounted
## Every road of the map in straight pieces, also the small ones (godot/export/map/roads.py makes the file and says what each list is).
## Answers two questions: what is the nearest road, and what is it called.
##
## "Map metres" here and in the other files of this folder: Vector2(x to the east, y to the NORTH) from the corner of tile 0_0.

const FILE := "res://ui/map/roads.bin"
const CELL := 128.0
enum { ONE_WAY = 1, TUNNEL = 2 }

var names := PackedStringArray([""])
var _a := {}                             # name of a list -> the list
var _first := {}                         # cell -> its place in `first`


## Takes half a second: call it on a worker thread.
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
	names = b.slice(at + 4).get_string_from_utf8().split("\n")
	var cells: PackedInt32Array = _a.cell
	for i in cells.size():
		_first[cells[i]] = i
	return true


func ready() -> bool:
	return not _first.is_empty()


func name_of(piece: int) -> String:
	return names[(_a.name as PackedByteArray).decode_u16(piece * 2)] if piece >= 0 else ""


## The pieces whose middle is in a cell, as [first, end).
func _in_cell(cx: int, cy: int) -> Vector2i:
	var i: int = _first.get((cy + 512) * 4096 + cx + 512, -1)
	return Vector2i(_a.first[i], _a.first[i + 1]) if i >= 0 else Vector2i.ZERO


## The nearest road to `p` within `reach` m, {} if there is none. What can be asked besides:
##   high     altitude of the one who asks: a road on another level (a bridge above, a tunnel below) counts as farther away
##   heading  where it looks, in map metres: of a road with two directions the lane that goes the same way
##   street   a name: a road of that name wins over a nearer one that is not more than `rather` m nearer
## Returns piece, at (map metres, on the right-hand lane), high, dir (the way to drive), dist (to the middle of the road), name.
func nearest(p: Vector2, reach := 400.0, high := NAN, heading := Vector2.ZERO, street := "", rather := 60.0) -> Dictionary:
	if not ready():
		return {}
	var ax: PackedInt32Array = _a.ax
	var ay: PackedInt32Array = _a.ay
	var az: PackedInt32Array = _a.az
	var bx: PackedInt32Array = _a.bx
	var by: PackedInt32Array = _a.by
	var bz: PackedInt32Array = _a.bz
	var kinds: PackedByteArray = _a.kind
	var want := bare(street)
	var c := Vector2i(floori(p.x / CELL), floori(p.y / CELL))
	var best := reach
	var found := -1
	var t_found := 0.0
	var ring := 0
	# a piece reaches 30 m out of its cell at most, and the ring before this one has been looked at
	while (ring - 1) * CELL - 30.0 < best + (rather if want else 0.0):
		for cy in range(c.y - ring, c.y + ring + 1):
			for cx in range(c.x - ring, c.x + ring + 1):
				if maxi(absi(cx - c.x), absi(cy - c.y)) != ring:
					continue
				var span := _in_cell(cx, cy)
				for i in range(span.x, span.y):
					var a := Vector2(ax[i] * 0.01, -az[i] * 0.01)
					var d := Vector2(bx[i] * 0.01, -bz[i] * 0.01) - a
					var t := clampf((p - a).dot(d) / maxf(d.length_squared(), 1e-6), 0.0, 1.0)
					var far := (a + d * t).distance_to(p)
					if far >= best + rather:
						continue
					var cost := far
					if not is_nan(high):
						cost += maxf(absf((ay[i] + (by[i] - ay[i]) * t) * 0.01 - high) - 2.0, 0.0) * 4.0
					var cls := kinds[i] >> 2
					if cls == 0:
						cost = cost * 1.3 + 6.0                # a track only where there is no road
					if kinds[i] & TUNNEL and is_nan(high):
						cost += 200.0                          # nobody means the tunnel under the place
					if want and bare(name_of(i)) != want:
						cost += rather
					if cost < best:
						best = cost
						found = i
						t_found = t
		ring += 1
		if ring > 1 + int(reach / CELL) + 1:
			break
	if found < 0:
		return {}
	return _place_on(found, t_found, p, heading)


func _place_on(i: int, t: float, p: Vector2, heading: Vector2) -> Dictionary:
	var a := Vector2(_a.ax[i] * 0.01, -_a.az[i] * 0.01)
	var b := Vector2(_a.bx[i] * 0.01, -_a.bz[i] * 0.01)
	var mid := a.lerp(b, t)
	var dir := (b - a).normalized()
	var wide: float = _a.width[i] * 0.1
	var aside := 0.0
	if not _a.kind[i] & ONE_WAY:
		# the same way as before, and in front of a house the lane on its side
		if heading != Vector2.ZERO:
			if heading.dot(dir) < 0.0:
				dir = -dir
		elif Vector2(dir.y, -dir.x).dot(p - mid) < 0.0:
			dir = -dir
		if wide >= 4.4:
			aside = wide / 4.0
	return {"piece": i, "at": mid + Vector2(dir.y, -dir.x) * aside, "high": lerpf(_a.ay[i], _a.by[i], t) * 0.01, "dir": dir, "aside": aside,
			"dist": mid.distance_to(p), "name": name_of(i)}


## The roads of class `least` and above in a rectangle as pairs of points, where the printed map is missing: [thin ones, wide ones].
func lines(r: Rect2, most := 6000, least := 0) -> Array[PackedVector2Array]:
	var out: Array[PackedVector2Array] = [PackedVector2Array(), PackedVector2Array()]
	if not ready():
		return out
	for cy in range(floori(r.position.y / CELL), floori(r.end.y / CELL) + 1):
		for cx in range(floori(r.position.x / CELL), floori(r.end.x / CELL) + 1):
			var span := _in_cell(cx, cy)
			for i in range(span.x, span.y):
				if _a.kind[i] >> 2 < least:
					continue
				var to := out[1 if _a.kind[i] >> 2 >= 2 else 0]
				to.append(Vector2(_a.ax[i] * 0.01, -_a.az[i] * 0.01))
				to.append(Vector2(_a.bx[i] * 0.01, -_a.bz[i] * 0.01))
			if out[0].size() + out[1].size() > most * 2:
				return out
	return out


## The pieces of class `least` and above whose middle lies in a rectangle of whole cells: [one end, the other, class + 4 in a tunnel], the
## small roads first.
func pieces(r: Rect2, least := 0) -> Array:
	var by: Array = [[], [], [], []]
	for cy in range(floori(r.position.y / CELL + 0.01), floori(r.end.y / CELL - 0.01) + 1):
		for cx in range(floori(r.position.x / CELL + 0.01), floori(r.end.x / CELL - 0.01) + 1):
			var span := _in_cell(cx, cy)
			for i in range(span.x, span.y):
				var c: int = mini(_a.kind[i] >> 2, 3)
				if c >= least:
					by[c].append([Vector2(_a.ax[i] * 0.01, -_a.az[i] * 0.01), Vector2(_a.bx[i] * 0.01, -_a.bz[i] * 0.01),
							c + (4 if _a.kind[i] & TUNNEL else 0)])
	return by[0] + by[1] + by[2] + by[3]


## The pieces with a name in a rectangle: [name, one end, the other], tunnels left out.
func named_in(r: Rect2, most := 2500) -> Array:
	var out := []
	for cy in range(floori(r.position.y / CELL), floori(r.end.y / CELL) + 1):
		for cx in range(floori(r.position.x / CELL), floori(r.end.x / CELL) + 1):
			var span := _in_cell(cx, cy)
			for i in range(span.x, mini(span.y, span.x + most - out.size())):
				var n := name_of(i)
				if n and not _a.kind[i] & TUNNEL:
					out.append([n, Vector2(_a.ax[i] * 0.01, -_a.az[i] * 0.01), Vector2(_a.bx[i] * 0.01, -_a.bz[i] * 0.01)])
	return out


## A name as it is compared: small letters, no accents, no marks, short words written out.
static func bare(s: String) -> String:
	s = s.to_lower()
	for k: String in PLAIN:
		if k in s:
			s = s.replace(k, PLAIN[k])
	return " ".join(s.split(" ", false))


const PLAIN := {"à": "a", "á": "a", "â": "a", "ä": "a", "è": "e", "é": "e", "ê": "e", "ë": "e", "ì": "i", "í": "i", "î": "i", "ò": "o",
	"ó": "o", "ô": "o", "ö": "o", "ù": "u", "ú": "u", "û": "u", "ü": "u", "ç": "c", "'": " ", "’": " ", "-": " ", ".": " ", ",": " ", "/": " ",
	"(": " ", ")": " "}


static func from_tile(tile: Vector2i, p: Vector3) -> Vector2:
	return Vector2(tile.x * 384.0 + p.x, tile.y * 384.0 - p.z)


static func from_scene(p: Vector3) -> Vector2:
	return from_tile(WorldOrigin.tile, p)


## A place for Game.jump_to out of one of nearest().
static func place(road: Dictionary, called: String) -> Dictionary:
	var at: Vector2 = road.at
	var tile := Vector2i(floori(at.x / 384.0), floori(at.y / 384.0))
	return {"name": called, "tile": tile, "p": Vector3(at.x - tile.x * 384.0, road.high + 0.3, -(at.y - tile.y * 384.0)),
			"yaw": atan2(-road.dir.x, road.dir.y), "aside": road.aside}
