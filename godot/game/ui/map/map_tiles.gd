class_name MapTiles
extends RefCounted
## swisstopo's national map in squares of 512 pixels at seven scales, out of .tmap files (godot/export/map/fetch_swisstopo.py makes them
## and says what is in them). overview.tmap comes with the game; the large one with all scales, ticino.tmap, lies beside the zones.
##
## Squares are read and unpacked on worker threads; until one is there, the coarser one stands in.

const OVERVIEW := "res://ui/map/overview.tmap"
const DETAIL := "ticino.tmap"
const KEEP := 220                        ## squares on the card, a megabyte and a half each
const AT_ONCE := 4

## Coarse first: m (metres a pixel), x0, y0 (west and north edge), cols, rows, px, at (packed offset and length of each square), file
var levels: Array[Dictionary] = []
var _there := {}                         # [level, square] packed in an int -> [texture, when it was used last]
var _asked := {}                         # the same key -> true while a worker has it
var _want: Array[int] = []
var _done: Array = []
var _lock := Mutex.new()
var _clock := 0

signal arrived


## Opens the files: on a worker thread. `dirs` are the folders of the zones.
func open(dirs: PackedStringArray) -> void:
	var found: Array[Dictionary] = []
	for d in dirs:
		if FileAccess.file_exists(d.path_join(DETAIL)):
			found += _read_head(d.path_join(DETAIL))
			break
	for l in _read_head(OVERVIEW):
		if not found.any(func(f: Dictionary) -> bool: return is_equal_approx(f.m, l.m)):
			found.append(l)
	found.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.m > b.m)
	levels = found


static func _read_head(path: String) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null or f.get_buffer(4).get_string_from_ascii() != "TMAP":
		return out
	var n := f.get_32()
	var head: Variant = JSON.parse_string(f.get_buffer(n).get_string_from_utf8())
	if head is not Dictionary or head.get("format") != 1.0:
		push_error("%s: not a map of format 1" % path)
		return out
	for l: Dictionary in head.levels:
		var at := PackedInt64Array()
		for s: Array in l.at:
			at.append(int(s[0]) + 8 + n)
			at.append(int(s[1]))
		out.append({"m": float(l.m), "x0": float(l.x0), "y0": float(l.y0), "cols": int(l.cols), "rows": int(l.rows), "px": int(head.px),
				"at": at, "file": path})
	return out


## Once a frame: what the workers have finished goes to the card, two squares a frame.
func tick() -> void:
	_clock += 1
	_lock.lock()
	var got := _done.slice(0, 2)
	_done = _done.slice(2)
	_lock.unlock()
	for g: Array in got:
		_asked.erase(g[0])
		_there[g[0]] = [ImageTexture.create_from_image(g[1]) if g[1] else null, _clock]
	if got:
		arrived.emit()
	if _there.size() > KEEP:
		var old := _there.keys()
		old.sort_custom(func(a: int, b: int) -> bool: return _there[a][1] < _there[b][1])
		for k: int in old.slice(0, _there.size() - KEEP):
			if _there[k][1] < _clock - 2:
				_there.erase(k)
	while _want and _asked.size() < AT_ONCE:
		var k: int = _want.pop_front()
		if not _asked.has(k) and not _there.has(k):
			_asked[k] = true
			var l := levels[k >> 32]
			var i := k & 0xffffffff
			WorkerThreadPool.add_task(_load.bind(k, l.file, l.at[i * 2], l.at[i * 2 + 1]), true, "map square")


func _load(key: int, path: String, at: int, size: int) -> void:
	var f := FileAccess.open(path, FileAccess.READ)
	var im: Image = null
	if f:
		f.seek(at)
		im = Image.new()
		if im.load_webp_from_buffer(f.get_buffer(size)) != OK:
			im = null
		else:
			im.generate_mipmaps()
	_lock.lock()
	_done.append([key, im])
	_lock.unlock()


func busy() -> bool:
	return not _want.is_empty() or not _asked.is_empty()


## The scale that fits a view of `m` metres a pixel: the coarsest one that is not blurred.
func level_for(m: float) -> int:
	for i in levels.size():
		if levels[i].m <= m * 1.35:
			return i
	return levels.size() - 1


## False where the finest square would be blown up more than four times: with the overview alone, close by. Then the roads are drawn instead.
func sharp(m: float) -> bool:
	return not levels.is_empty() and levels[-1].m <= m * 4.0


## Draws what is round `mid` (map metres) on `on`, whose transform must turn map metres round `mid`, y to the south, into pixels.
## `reach` is half the side of the square that is seen. Returns false where only a coarse square, or none, was there.
func draw(on: CanvasItem, mid: Vector2, reach: Vector2, m: float) -> bool:
	if levels.is_empty():
		return false
	var fit := level_for(m)
	var all := true
	_want.clear()
	for i in fit + 1:
		# the coarsest stays under everything; of the others only the last three, or the same place is painted seven times
		if i > 0 and i < fit - 2:
			continue
		var l := levels[i]
		var side: float = l.m * l.px
		var c0 := maxi(0, floori((mid.x - reach.x - l.x0) / side))
		var c1 := mini(l.cols - 1, floori((mid.x + reach.x - l.x0) / side))
		var r0 := maxi(0, floori((l.y0 - mid.y - reach.y) / side))
		var r1 := mini(l.rows - 1, floori((l.y0 - mid.y + reach.y) / side))
		for r in range(r0, r1 + 1):
			for c in range(c0, c1 + 1):
				var n: int = r * l.cols + c
				if l.at[n * 2 + 1] == 0:
					continue
				var k: int = i << 32 | n
				if _there.has(k):
					_there[k][1] = _clock
					if _there[k][0]:
						# a hair larger, or the background shows between two squares
						on.draw_texture_rect(_there[k][0], Rect2(l.x0 + c * side - mid.x, mid.y - l.y0 + r * side, side, side).grow(m * 0.3), false)
				else:
					all = all and i != fit
					_want.append(k)
	# the squares in the middle first, and the fitting scale before the ones that stand in
	_want.sort_custom(func(a: int, b: int) -> bool: return _rank(a, mid, fit) < _rank(b, mid, fit))
	return all


func _rank(k: int, mid: Vector2, fit: int) -> float:
	var l := levels[k >> 32]
	var n := k & 0xffffffff
	var side: float = l.m * l.px
	var at := Vector2(l.x0 + (n % l.cols + 0.5) * side, l.y0 - (n / l.cols + 0.5) * side)
	return at.distance_to(mid) / side + (0.0 if k >> 32 == 0 else 1000.0 + 4.0 * (fit - (k >> 32)))


## A part of the map as one picture, `px` large, `m` metres a pixel, round `mid`: for a screen that stands still, as the loading screen.
## Reads the disk at once: some 10 ms a square. Null without a map.
func picture(mid: Vector2, px: Vector2i, m: float) -> Image:
	if levels.is_empty():
		return null
	var l := levels[level_for(m)]
	var side: float = l.m * l.px
	var whole := Vector2i(ceili(px.x * m / l.m), ceili(px.y * m / l.m))
	var out := Image.create_empty(whole.x, whole.y, false, Image.FORMAT_RGB8)
	out.fill(MapStyle.PAPER)
	var west: float = mid.x - whole.x * l.m / 2.0
	var north: float = mid.y + whole.y * l.m / 2.0
	var f := FileAccess.open(l.file, FileAccess.READ)
	for r in range(maxi(0, floori((l.y0 - north) / side)), mini(l.rows - 1, floori((l.y0 - north + whole.y * l.m) / side)) + 1):
		for c in range(maxi(0, floori((west - l.x0) / side)), mini(l.cols - 1, floori((west - l.x0 + whole.x * l.m) / side)) + 1):
			var n: int = r * l.cols + c
			if l.at[n * 2 + 1] == 0:
				continue
			f.seek(l.at[n * 2])
			var im := Image.new()
			if im.load_webp_from_buffer(f.get_buffer(l.at[n * 2 + 1])) == OK:
				im.convert(Image.FORMAT_RGB8)
				out.blit_rect(im, Rect2i(0, 0, l.px, l.px), Vector2i(roundi((l.x0 + c * side - west) / l.m), roundi((north - l.y0 + r * side) / l.m)))
	if whole != px:
		out.resize(px.x, px.y, Image.INTERPOLATE_LANCZOS)
	return out
