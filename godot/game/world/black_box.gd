class_name BlackBox
extends Node
## What the log must hold when the game stops for good or the graphics card is reset: the settings at the start, every few seconds
## the place, the speed and the memory, and, from a thread of its own, that the pictures stand still and since when.
## project.godot writes every line to the disk at once (application/run/flush_stdout_on_print).

const EVERY := 10.0
const STILL_MS := 6000                   # no new picture for so long: the thread says so, once for each stop

var game: Game
var _in := 1.0
var _beat := 0                           # ms, the last frame
var _where := "at the start"
var _thread := Thread.new()
var _stop := false


func _init(g: Game) -> void:
	game = g
	process_mode = PROCESS_MODE_ALWAYS


func _ready() -> void:
	var s := PackedStringArray()
	for k: String in Graphics.OPTIONS:
		s.append("%s %d" % [k, Graphics.get_option(k)])
	for k: String in Settings.OPTIONS:
		s.append("%s %d" % [k, Settings.get_option(k)])
	print("box: game %s, Godot %s, %s %s, %s, driver %s; %s" % [Time.get_datetime_string_from_unix_time(FileAccess.get_modified_time(OS.get_executable_path())),
			Engine.get_version_info().string, RenderingServer.get_current_rendering_driver_name(), RenderingServer.get_video_adapter_api_version(),
			RenderingServer.get_video_adapter_name(), " ".join(OS.get_video_adapter_driver_info()), ", ".join(s)])
	Graphics.changed.connect(func(k: String) -> void: print("box: %s is now %d" % [k, Graphics.get_option(k)]))
	_beat = Time.get_ticks_msec()
	_thread.start(_watch)


func _exit_tree() -> void:
	_stop = true
	_thread.wait_to_finish()


func _process(dt: float) -> void:
	_beat = Time.get_ticks_msec()
	_in -= dt
	if _in > 0.0:
		return
	_in = EVERY
	var w := game.world
	var p := game.car.global_position
	var at := WorldOrigin.local_at(p)
	_where = "tile %s, %.0f %.0f %.0f, %d km/h, card %.0f MB (pictures %.0f, buffers %.0f), %d fps, tiles %d, far %d, being loaded %d, %s" % [WorldOrigin.tile_at(p), at.x, at.y, at.z,
			roundi(absf(game.car.speed) * 3.6), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576.0,
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED) / 1048576.0,
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_BUFFER_MEM_USED) / 1048576.0, Engine.get_frames_per_second(),
			w.loaded.size(), w.index.far.nodes.size(), w._jobs.size(), "window" if get_window().mode == Window.MODE_WINDOWED else "full screen"]
	print("box: %d s, %s" % [_beat / 1000, _where])


## Its own thread: also speaks when the main thread waits for the graphics card.
func _watch() -> void:
	var told := false
	while not _stop:
		OS.delay_msec(200)
		var still := Time.get_ticks_msec() - _beat
		if still > STILL_MS and not told:
			told = true
			print("box: NO NEW PICTURE for %d s; last known: %s" % [still / 1000, _where])
		elif still < 1000 and told:
			told = false
			print("box: the pictures go on")
