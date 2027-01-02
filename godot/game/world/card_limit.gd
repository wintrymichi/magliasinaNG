class_name CardLimit
extends Node
## Keeps the game clearly below the memory of the graphics card. When a card is full, Windows moves pictures and meshes to the PC's
## own memory and back, and a fast drive, where new tiles come all the time, falls to a few pictures a second.
##
## The game at its highest settings needs 10 GB in the middle of Lugano, most of it not for what the meshes hold: with Direct3D 12
## each buffer takes whole blocks of 64 KB, and 57,000 small ones of 1.1 GB fill 4 GB. So the distances of the detail levels
## shrink step by step (TicinoWorld.set_detail): from 1.6 to 1.0 there are 20,000 buffers and 1.4 GB less. What the
## player has chosen stays as it is, and comes back when there is room.
##
## The engine tells what its blocks take, not what is in them: what is let go leaves holes that the next tiles fill, and the
## number hardly falls. That is why it goes one step further only at the next, higher mark.

const MARKS: Array[float] = [0.89, 0.91, 0.925]        ## parts of the card's memory
const KEEP: Array[float] = [1.0, 0.8, 0.62, 0.45]       ## what is left of the distances of the detail levels
## Below this a step is taken back. Just under the mark it went up and down: each step fills the card by 3 %, and after the way back of the free
## camera, when the engine's blocks are full of holes, that brought it back to the mark. A jump to another place begins with all that was chosen (anew).
const BACK := 0.80
## Above BACK, where the engine's blocks with holes keep the number for good (90 % after two ways back, 46): one step is tried when the number has
## stood still for STILL_S and is clearly below the mark that the step brings back. If it comes to the mark after that, it isn't tried again before the next loading screen.
const TRY := 0.02
const STILL_S := 30.0
const STILL := 0.005
const CALM_S := 12.0                                    ## after a loading screen: what the card holds then is partly still the old map
const LOOK_S := 1.0
const DOWN_S := 6.0                                     ## after a step the next one waits: the tiles need some time to go
const UP_S := 20.0
const AGAIN_S := 120.0                                  ## back at the mark this soon after a step was taken back: the next time it waits twice as long
const UP_MOST_S := 480.0
const FULL := 0.93                                      ## from here on only what is near is loaded, until it is below ROOM
const ROOM := 0.915
const UNKNOWN_MB := 12288.0
const KEY := "HKLM\\SYSTEM\\CurrentControlSet\\Control\\Class\\{4d36e968-e325-11ce-bfc1-08002be10318}"

signal changed(step: int)
signal filled(full: bool)

var step := 0
var full := false
var card_mb := UNKNOWN_MB
var used_mb := func() -> float: return RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576.0
var loads := func() -> bool: return false              ## a loading screen is there
var _calm := 0.0
var _wait := 0.0
var _room := 0.0                         # s there has been room for the step before
var _up_s := UP_S
var _since := INF                        # s since a step was taken back
var _still := 0.0                        # s the number has stood still
var _stood := 0.0                        # and where
var _tried := false
var _may_try := true
var _asked := -1
var _found := 0.0


func _ready() -> void:
	var given := Game.option("card_mb").to_float()
	if given > 0.0:
		card_mb = given
	elif OS.get_name() == "Windows":
		_asked = WorkerThreadPool.add_task(func() -> void: _found = _ask_windows())


## The engine does not know how large the card is. Windows keeps it with the driver. The largest one counts: it is the one that draws.
static func _ask_windows() -> float:
	var out := []
	OS.execute("reg", ["query", KEY, "/s", "/v", "HardwareInformation.qwMemorySize"], out)
	return largest("".join(out))


## MB in the answer of `reg query`, 0.0 if there is nothing in it.
static func largest(text: String) -> float:
	var most := 0.0
	for l in text.split("\n"):
		var at := l.find("REG_QWORD")
		if at >= 0:
			most = maxf(most, l.substr(at + 9).strip_edges().hex_to_int() / 1048576.0)
	return most


func _process(dt: float) -> void:
	if _asked >= 0 and WorkerThreadPool.is_task_completed(_asked):
		Pool.wait(_asked)
		_asked = -1
		if _found >= 1024.0:
			card_mb = _found
		print("card: %.0f MB%s, kept below %.0f" % [card_mb, "" if _found >= 1024.0 else " (not known)", card_mb * MARKS[-1]])
	_wait -= dt
	if _wait <= 0.0 or not full and used_mb.call() > card_mb * FULL:
		look(LOOK_S)


## `s`: seconds since the last time.
func look(s: float) -> void:
	_wait = LOOK_S
	_since += s
	var part: float = used_mb.call() / card_mb
	if part > (ROOM if full else FULL) != full:
		full = not full
		print("card: %.0f %% of %.0f MB in use, %s" % [part * 100.0, card_mb, "far things wait" if full else "far things come again"])
		filled.emit(full)
	if loads.call():
		_calm = CALM_S
		_up_s = UP_S                         # a new place is judged anew
		_since = INF
		_room = 0.0
		_may_try = true
		_tried = false
	else:
		_calm -= s
	if absf(part - _stood) > STILL or _calm > 0.0:
		_stood = part
		_still = 0.0
	else:
		_still += s
	# not above FULL: what Windows once moved off the card stays slow. Build 45b after two ways back: 99 % at the peak, then 53 pictures a second instead of 64
	if _calm > 0.0 and part <= FULL:
		return
	if step < MARKS.size() and part > MARKS[step]:
		_room = 0.0
		if _tried:
			_may_try = false
		if _since < AGAIN_S:
			_up_s = minf(_up_s * 2.0, UP_MOST_S)
		elif _since < INF:
			_up_s = UP_S
		_since = INF
		_go(MARKS.size() if full else step + 1, part)
		_wait = DOWN_S
	elif step > 0 and part < BACK:
		_room += s
		if _room >= _up_s:
			_room = 0.0
			_since = 0.0
			_go(step - 1, part)
	elif step > 0 and _may_try and _still >= STILL_S and part < MARKS[step - 1] - TRY:
		_room = 0.0
		_still = 0.0
		_since = 0.0
		_tried = true
		_go(step - 1, part)
	else:
		_room = 0.0


## The map is loaded from nothing at another place: what the last one needed says nothing about it.
func anew() -> void:
	_room = 0.0
	_up_s = UP_S
	_since = INF
	_may_try = true
	_tried = false
	if step > 0:
		_go(0, used_mb.call() / card_mb)


func keep() -> float:
	return KEEP[step]


func _go(to: int, part: float) -> void:
	step = to
	print("card: %.0f %% of %.0f MB in use, detail distances now %.0f %%" % [part * 100.0, card_mb, keep() * 100.0])
	changed.emit(step)


func _exit_tree() -> void:
	if _asked >= 0:
		Pool.wait(_asked)
