class_name SlowFrames
extends Node
## Start the game with --slow=40 and the log names every picture longer than 40 ms with where its time went, and every 5 seconds the
## means: for faults that only a real graphics card shows. Costs nothing without the option. The parts, in milliseconds:
##   steps    scripts of the physics steps         physics  the physics server (Jolt), with the shapes of new bodies
##   scripts  every _process                       sync     what waited for the drawing: messages, changes given to the renderer
##   draw     culling and recording                rest     waiting for the card, the screen or the frame limit, and input
##   own      this count and its lines in the log, for the picture before
## and `each`: the scripts that took 1 ms or more in that picture, all physics steps together, and what they noted themselves.
## Godot's own TIME_PROCESS and TIME_PHYSICS_PROCESS are the worst of the last second, and the first has the drawing in it.

enum { STEPS, PHYSICS, SCRIPTS, SYNC, DRAW, REST, OWN }
const NAMES: PackedStringArray = ["steps", "physics", "scripts", "sync", "draw", "rest", "own"]
const TELL_US := 5000000
const TELL_EACH := 300                  # us

var world: TicinoWorld
var limit := 40.0
var _last := 0                           # us, when the part before ended
var _now := PackedInt64Array([0, 0, 0, 0, 0, 0, 0])
var _sum := PackedInt64Array([0, 0, 0, 0, 0, 0, 0])
var _steps := 0
var _pictures := 0
var _long := 0
var _worst := 0
var _began := 0
var _had := {}
var _marks := {}                         # [node, in the physics steps?] -> its Mark
var _mark_us := 0
var _look := 0
var _scripts := {}                       # nodes with a script of their own for every picture or step
var _fresh := true
## Called by SlowWatch: no lines of its own, only sums since start_over().
var quiet := false
var _all := {}                           # what -> us since then
static var each := {}                    # what -> us in this picture
static var on := false


## Called right after one node's script. The nodes get priorities 2, 4, 6... in the order they had, their marks 3, 5, 7...: nothing is
## called in another order, and a node that is switched off and on stays its own master.
class Mark extends Node:
	var of: SlowFrames
	var what := ""

	func _process(_dt: float) -> void:
		of._mark(what)

	func _physics_process(_dt: float) -> void:
		of._mark(what)


## A part of a script that wants its own name in the list.
static func note(what: String, since: int) -> void:
	if on:
		each[what] = each.get(what, 0) + Time.get_ticks_usec() - since


func _mark(what: String) -> void:
	var t := Time.get_ticks_usec()
	each[what] = each.get(what, 0) + t - _mark_us
	_mark_us = t


## Every node with a script, as it comes: looking through the whole tree took 40 to 65 ms every two seconds, and the count did not see it.
func _comes(n: Node) -> void:
	if n.get_script() != null and not n is Mark and n != self and (n.has_method("_process") or n.has_method("_physics_process")) and not _scripts.has(n):
		_scripts[n] = true
		_fresh = true


static func _name_of(n: Node) -> String:
	var file := (n.get_script() as Script).resource_path.get_file().get_basename()
	return file if file else str(n.name)     # a class inside another file has no path


## What goes on after an `await` runs before the first script: a jump of the map was counted as the first script's, which was Sound.
func _first_mark() -> void:
	var m := Mark.new()
	m.of = self
	m.what = "after waiting"
	m.process_priority = -(1 << 20)
	m.process_physics_priority = -(1 << 20)
	m.process_mode = PROCESS_MODE_ALWAYS
	add_child(m)


func _rank() -> void:
	if not _fresh:
		return
	_fresh = false
	for n: Variant in _scripts.keys():
		if not is_instance_valid(n):
			_scripts.erase(n)
	for k: Array in _marks.keys():
		if not is_instance_valid(k[0]):
			_marks[k].queue_free()
			_marks.erase(k)
	for steps: bool in [false, true]:
		var list := []
		var fresh := false
		for n: Variant in _scripts:
			if not is_instance_valid(n) or not n.has_method("_physics_process" if steps else "_process"):
				continue
			var was: int = n.get_meta("rank_s" if steps else "rank", n.process_physics_priority if steps else n.process_priority)
			n.set_meta("rank_s" if steps else "rank", was)
			list.append([was, list.size(), n])
			fresh = fresh or not _marks.has([n, steps])
		if not fresh:
			continue
		list.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0] or a[0] == b[0] and a[1] < b[1])
		for i in list.size():
			var n: Node = list[i][2]
			var m: Mark = _marks.get([n, steps])
			if m == null:
				m = Mark.new()
				m.of = self
				m.what = ("step " if steps else "") + _name_of(n)
				add_child(m)
				m.set_process(not steps)
				m.set_physics_process(steps)
				_marks[[n, steps]] = m
			if steps:
				n.process_physics_priority = i * 2
				m.process_physics_priority = i * 2 + 1
			else:
				n.process_priority = i * 2
				m.process_priority = i * 2 + 1


func _init(w: TicinoWorld, ms: float) -> void:
	world = w
	limit = ms
	on = true
	process_priority = 1 << 20               # after every other node
	process_physics_priority = 1 << 20
	process_mode = PROCESS_MODE_ALWAYS


func _ready() -> void:
	for n in get_tree().root.find_children("*", "Node", true, false):
		_comes(n)
	get_tree().node_added.connect(_comes)
	_first_mark()
	_last = Time.get_ticks_usec()
	_began = _last
	get_tree().physics_frame.connect(func() -> void:
		_part(PHYSICS if _steps > 0 else REST)
		_steps += 1
		_mark_us = _last)
	get_tree().process_frame.connect(func() -> void:
		_part(PHYSICS if _steps > 0 else REST)
		_mark_us = _last)
	RenderingServer.frame_pre_draw.connect(func() -> void: _part(SYNC))
	RenderingServer.frame_post_draw.connect(func() -> void: _part(DRAW))
	_had = _count()


func _part(i: int) -> void:
	var t := Time.get_ticks_usec()
	_now[i] += t - _last
	_last = t


func _physics_process(_dt: float) -> void:
	_part(STEPS)


## A round ends here: drawing, waiting, physics steps, scripts.
func _process(_dt: float) -> void:
	_part(SCRIPTS)
	var all := 0
	for i in _now.size():
		all += _now[i]
		_sum[i] += _now[i]
	_pictures += 1
	_worst = maxi(_worst, all)
	if quiet:
		for k: String in each:
			_all[k] = _all.get(k, 0) + each[k]
		_end_round()
		return
	var has := _count()
	if all > limit * 1000.0:
		_long += 1
		var more := PackedStringArray()
		for k: String in has:
			if has[k] != _had[k]:
				more.append("%s %+d" % [k, has[k] - _had[k]])
		print("slow: %.1f s, frame of %.0f ms: %s; world %s us (tiles, far, jobs, adding), adding at worst %.1f %s; %s; draws %d, far %d, tiles %d, at %s, origin %s; each %s" % [
				_last / 1e6, all / 1000.0, _told(_now, 1), world.took, world.stats.worst_add_ms, world.stats.worst_kind, ", ".join(more),
				RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), world.index.far.nodes.size(),
				world.loaded.size(), WorldOrigin.tile_at(world.focus), WorldOrigin.tile, _each()])
	if _last - _began > TELL_US:
		print("slow: %.1f s, mean of %.1f fps: %s; longest %.0f ms, %d over %.0f ms, at %s" % [_last / 1e6, _pictures * 1e6 / (_last - _began),
				_told(_sum, _pictures), _worst / 1000.0, _long, limit, WorldOrigin.tile_at(world.focus)])
		_sum.fill(0)
		_pictures = 0
		_long = 0
		_worst = 0
		_began = _last
	_had = has
	_end_round()


func _end_round() -> void:
	each.clear()
	_look -= 1
	if _look < 0:
		_look = 120
		_rank()
	_now.fill(0)
	_steps = 0
	_part(OWN)                           # belongs to the next picture's line


func start_over() -> void:
	_sum.fill(0)
	_all.clear()
	_pictures = 0
	_worst = 0
	_began = _last


## The means of a picture since start_over, and the three dearest scripts.
func means() -> String:
	var n := maxi(_pictures, 1)
	var ks := _all.keys()
	ks.sort_custom(func(a: String, b: String) -> bool: return _all[a] > _all[b])
	return "%s; longest %.0f ms; most in %s" % [_told(_sum, n), _worst / 1000.0, ", ".join(ks.slice(0, 3).map(func(k: String) -> String: return "%s %.1f" % [k, _all[k] / 1000.0 / n]))]


func _exit_tree() -> void:
	on = false


func _each() -> String:
	var ks := each.keys().filter(func(k: String) -> bool: return each[k] >= TELL_EACH)
	ks.sort_custom(func(a: String, b: String) -> bool: return each[a] > each[b])
	return ", ".join(ks.slice(0, 20).map(func(k: String) -> String: return "%s %.1f" % [k, each[k] / 1000.0]))


func _told(t: PackedInt64Array, by: int) -> String:
	var out := PackedStringArray()
	for i in t.size():
		out.append("%s %.1f" % [NAMES[i], t[i] / 1000.0 / by])
	return ", ".join(out)


func _count() -> Dictionary:
	return {
		"walls broken": int(world.get_parent().destruction.stats.walls) if "destruction" in world.get_parent() and world.get_parent().destruction else 0,
		"steps": Engine.get_physics_frames(), "origin moves": WorldOrigin.shifts, "nodes": int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)),
		"pipelines drawn": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW),
		"pipelines surface": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE),
		"pipelines mesh": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH),
		"pipelines special": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION),
		"card MB": int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0),
	}
