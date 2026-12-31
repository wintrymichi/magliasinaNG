class_name SlowFrames
extends Node
## Start the game with --slow=40 and the log names every frame longer than 40 ms and what it was busy with: for faults that only a
## real graphics card shows. Costs nothing without the option.

var world: TicinoWorld
var limit := 40.0
var _last := 0                           # us, the end of the scripts of the frame before
var _pre := 0                            # drawing begins, ends
var _post := 0
var _begin := 0                          # the first script of the frame
var _had := {}


class First extends Node:
	var of: SlowFrames
	func _process(_dt: float) -> void:
		of._begin = Time.get_ticks_usec()


func _init(w: TicinoWorld, ms: float) -> void:
	world = w
	limit = ms
	process_priority = 1 << 20
	process_mode = PROCESS_MODE_ALWAYS


func _ready() -> void:
	var f := First.new()
	f.of = self
	f.process_priority = -(1 << 20)
	f.process_mode = PROCESS_MODE_ALWAYS
	add_child(f)
	RenderingServer.frame_pre_draw.connect(func() -> void: _pre = Time.get_ticks_usec())
	RenderingServer.frame_post_draw.connect(func() -> void: _post = Time.get_ticks_usec())
	_had = _count()


## Everything here is of one round: end of the scripts, drawing, physics steps, scripts.
func _process(_dt: float) -> void:
	var now := Time.get_ticks_usec()
	var ms := (now - _last) / 1000.0
	var has := _count()
	if _last > 0 and ms > limit:
		var more := PackedStringArray()
		for k: String in has:
			if has[k] != _had[k]:
				more.append("%s %+d" % [k, has[k] - _had[k]])
		print("slow: %.1f s, frame of %.0f ms: to drawing %.1f, drawing %.1f, physics and input %.1f, scripts %.1f; world %s us (tiles, far, jobs, adding), adding at worst %.1f %s; %s; far %d, tiles %d, at %s, origin %s" % [
				now / 1e6, ms, (_pre - _last) / 1000.0, (_post - _pre) / 1000.0, (_begin - _post) / 1000.0, (now - _begin) / 1000.0, world.took,
				world.stats.worst_add_ms, world.stats.worst_kind, ", ".join(more), world.index.far.nodes.size(), world.loaded.size(), WorldOrigin.tile_at(world.focus), WorldOrigin.tile])
	_had = has
	_last = Time.get_ticks_usec()


static func _count() -> Dictionary:
	return {
		"steps": Engine.get_physics_frames(), "origin moves": WorldOrigin.shifts, "nodes": int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)),
		"pipelines drawn": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW),
		"pipelines surface": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE),
		"pipelines mesh": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH),
		"pipelines special": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION),
		"card MB": int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0),
	}
