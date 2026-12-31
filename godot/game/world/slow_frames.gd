class_name SlowFrames
extends Node
## Start the game with --slow=40 and the log names every picture longer than 40 ms with where its time went, and every 5 seconds the
## means: for faults that only a real graphics card shows. Costs nothing without the option. The parts, in milliseconds:
##   steps    scripts of the physics steps         physics  the physics server (Jolt), with the shapes of new bodies
##   scripts  every _process                       sync     what waited for the drawing: messages, changes given to the renderer
##   draw     culling and recording                rest     waiting for the card, the screen or the frame limit, and input
## Godot's own TIME_PROCESS and TIME_PHYSICS_PROCESS are the worst of the last second, and the first has the drawing in it.

enum { STEPS, PHYSICS, SCRIPTS, SYNC, DRAW, REST }
const NAMES: PackedStringArray = ["steps", "physics", "scripts", "sync", "draw", "rest"]
const TELL_US := 5000000

var world: TicinoWorld
var limit := 40.0
var _last := 0                           # us, when the part before ended
var _now := PackedInt64Array([0, 0, 0, 0, 0, 0])
var _sum := PackedInt64Array([0, 0, 0, 0, 0, 0])
var _steps := 0
var _pictures := 0
var _long := 0
var _worst := 0
var _began := 0
var _had := {}


func _init(w: TicinoWorld, ms: float) -> void:
	world = w
	limit = ms
	process_priority = 1 << 20               # after every other node
	process_physics_priority = 1 << 20
	process_mode = PROCESS_MODE_ALWAYS


func _ready() -> void:
	_last = Time.get_ticks_usec()
	_began = _last
	get_tree().physics_frame.connect(func() -> void:
		_part(PHYSICS if _steps > 0 else REST)
		_steps += 1)
	get_tree().process_frame.connect(func() -> void: _part(PHYSICS if _steps > 0 else REST))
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
	var has := _count()
	if all > limit * 1000.0:
		_long += 1
		var more := PackedStringArray()
		for k: String in has:
			if has[k] != _had[k]:
				more.append("%s %+d" % [k, has[k] - _had[k]])
		print("slow: %.1f s, frame of %.0f ms: %s; world %s us (tiles, far, jobs, adding), adding at worst %.1f %s; %s; draws %d, far %d, tiles %d, at %s, origin %s" % [
				_last / 1e6, all / 1000.0, _told(_now, 1), world.took, world.stats.worst_add_ms, world.stats.worst_kind, ", ".join(more),
				RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), world.index.far.nodes.size(),
				world.loaded.size(), WorldOrigin.tile_at(world.focus), WorldOrigin.tile])
	if _last - _began > TELL_US:
		print("slow: %.1f s, mean of %.1f fps: %s; longest %.0f ms, %d over %.0f ms, at %s" % [_last / 1e6, _pictures * 1e6 / (_last - _began),
				_told(_sum, _pictures), _worst / 1000.0, _long, limit, WorldOrigin.tile_at(world.focus)])
		_sum.fill(0)
		_pictures = 0
		_long = 0
		_worst = 0
		_began = _last
	_had = has
	_now.fill(0)
	_steps = 0
	_last = Time.get_ticks_usec()


func _told(t: PackedInt64Array, by: int) -> String:
	var out := PackedStringArray()
	for i in t.size():
		out.append("%s %.1f" % [NAMES[i], t[i] / 1000.0 / by])
	return ", ".join(out)


static func _count() -> Dictionary:
	return {
		"steps": Engine.get_physics_frames(), "origin moves": WorldOrigin.shifts, "nodes": int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)),
		"pipelines drawn": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW),
		"pipelines surface": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE),
		"pipelines mesh": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH),
		"pipelines special": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION),
		"card MB": int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0),
	}
