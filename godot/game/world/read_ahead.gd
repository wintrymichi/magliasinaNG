class_name ReadAhead
extends Node
## Reads the packages round the car from end to end, so that the system keeps them in memory. A start in Lugano opens
## files 24,000 times: a hard disk needs about 10 ms for each jump, but only some seconds for a whole package in one go.
## On an SSD it costs a few seconds of quiet reading. What is read is thrown away: the system's file cache is what counts,
## and that memory is free for whoever needs it.

const PIECE := 4 << 20
const LOOK_S := 60.0                     ## how far ahead in time the car's way is looked at
const NEAR_TILES := 14                   ## packages farther than this from the car are left alone
const SHARE := 0.5                       ## of the memory that is free at the start

var world: TicinoWorld
var _thread := Thread.new()
var _lock := Mutex.new()
var _wake := Semaphore.new()
var _todo := PackedStringArray()
var _stop := false
var _budget := 0
var _areas := {}                         # zone -> Rect2i of its tiles
var _clock := 0.0
var read := {}                           ## package -> bytes, what has been read, the oldest first


func _ready() -> void:
	_budget = int(OS.get_memory_info().get("available", 0) * SHARE)
	for t: Vector2i in world.index.tiles:
		var z: String = world.index.tiles[t]
		_areas[z] = _areas[z].expand(t).expand(t + Vector2i.ONE) if _areas.has(z) else Rect2i(t, Vector2i.ONE)
	_thread.start(_work, Thread.PRIORITY_LOW)


func _exit_tree() -> void:
	_lock.lock()
	_stop = true
	_lock.unlock()
	_wake.post()
	if _thread.is_started():
		_thread.wait_to_finish()


func _process(dt: float) -> void:
	_clock -= dt
	if _clock > 0.0:
		return
	if world.loaded.is_empty():
		return                              # the car has no place yet
	_clock = 2.0
	var files := wanted(WorldOrigin.tile_at(world.focus), WorldOrigin.tile_at(world.focus + world.velocity * LOOK_S))
	_lock.lock()
	_todo = files
	_lock.unlock()
	_wake.post()


## The packages for a car at tile `here` that will be at `there`, the most urgent first.
func wanted(here: Vector2i, there: Vector2i) -> PackedStringArray:
	var far := {}
	for z: String in _areas:
		var d := mini(_dist(_areas[z], here), _dist(_areas[z], there) + 1)
		if d <= NEAR_TILES:
			far[z] = d
	var zones := far.keys()
	zones.sort_custom(func(a: String, b: String) -> bool: return far[a] < far[b])
	var out := PackedStringArray()
	for start: String in zones.slice(0, 1) + ["textures", "far"] + zones.slice(1):
		for f: String in world.index.files:
			var n := f.get_file()
			if n == start + ".pck" or n.begins_with(start + ".part") or start == "textures" and n.begins_with("textures"):
				out.append(f)
	return out


static func _dist(r: Rect2i, t: Vector2i) -> int:
	return maxi(maxi(r.position.x - t.x, t.x - r.end.x + 1), maxi(maxi(r.position.y - t.y, t.y - r.end.y + 1), 0))


# ---------------------------------------------------------------- its own thread
func _work() -> void:
	while true:
		_wake.wait()
		while true:
			_lock.lock()
			var end := _stop
			var next := ""
			for f in _todo:
				if not read.has(f):
					next = f
					break
			var keep := _todo.duplicate()
			_lock.unlock()
			if end:
				return
			if next == "" or not _room(next, keep):
				break
			_read(next)


## Forgets packages that are no longer near when the memory for them is used up; the system has let them go by then.
func _room(file: String, keep: PackedStringArray) -> bool:
	var f := FileAccess.open(file, FileAccess.READ)
	if f == null:
		read[file] = 0
		return true
	var need := f.get_length()
	for old: String in read.keys():
		if _sum() + need <= _budget:
			break
		if not old in keep:
			read.erase(old)
	return _sum() + need <= _budget


func _sum() -> int:
	return read.values().reduce(func(a: int, b: int) -> int: return a + b, 0)


func _read(file: String) -> void:
	var f := FileAccess.open(file, FileAccess.READ)
	if f == null:
		return
	while f.get_position() < f.get_length():
		f.get_buffer(PIECE)
		if _stop:
			return
	read[file] = f.get_length()
