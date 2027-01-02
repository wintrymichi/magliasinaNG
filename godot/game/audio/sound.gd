extends Node
## Volumes, buses and the sound files (autoload Sound). All files are cut out of recordings by make_sounds.py.
##
##   Master (limiter) <- Mondo (echo in tunnels) <- Motore, Cabina (these know themselves how it sounds inside the car)
##                                               <- Fuori (muffled inside the car) <- Strada <- Urti (BlowSound), Ambiente
##                                               <- Gente (people on the street)
##                    <- Menu
##                    <- Radio (radio.gd fades itself in the menu)
##
## --mute=1 on the command line: no sound at all, for tests on a player's PC.

const FILE := "user://sound.cfg"
const PRE := 0.1                         ## seconds before the loop in every loop file (make_sounds.py)
## key -> [name for the settings page, bus]
const BUSES := {"generale": ["Generale", "Master"], "motore": ["Motore", "Motore"], "strada": ["Gomme, vento e urti", "Strada"],
		"ambiente": ["Ambiente", "Ambiente"], "radio": ["Radio", "Radio"], "gente": ["Voci della gente", "Gente"], "menu": ["Menu", "Menu"]}
## key -> name for the settings page
var VOLUMES := {}

## Hour of the day (0-24), for birds or crickets: whoever moves the sun sets it.
var hour := 14.0
var _files := {}
var _counts := {}
var _volume := {}
var _ui := AudioStreamPlayer.new()
var inside_now := 0.0                    ## 0 outside the car, 1 in it
var _echo := 0.0
var _hush := 1.0
var _hush_to := 1.0
var _low := AudioEffectLowPassFilter.new()
var _reverb := AudioEffectReverb.new()


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for b: Array in [["Mondo", "Master"], ["Fuori", "Mondo"], ["Motore", "Mondo"], ["Strada", "Fuori"], ["Ambiente", "Fuori"], ["Menu", "Master"], ["Cabina", "Mondo"], ["Urti", "Strada"], ["Radio", "Master"], ["Gente", "Mondo"]]:
		var i := AudioServer.bus_count
		AudioServer.add_bus(i)
		AudioServer.set_bus_name(i, b[0])
		AudioServer.set_bus_send(i, b[1])
	var world := AudioServer.get_bus_index("Mondo")
	_low.cutoff_hz = 20000.0
	_low.resonance = 0.4
	AudioServer.add_bus_effect(AudioServer.get_bus_index("Fuori"), _low)
	_reverb.room_size = 0.75
	_reverb.damping = 0.35
	_reverb.predelay_msec = 25.0
	_reverb.hipass = 0.15
	_reverb.wet = 0.0
	AudioServer.add_bus_effect(world, _reverb)
	AudioServer.set_bus_effect_enabled(AudioServer.get_bus_index("Fuori"), 0, false)
	AudioServer.set_bus_effect_enabled(world, 0, false)
	# a crash pushes engine and surroundings back for a moment: that makes it big without making it louder
	for b: Array in [["Motore", -20.0, 5.0], ["Ambiente", -26.0, 6.0]]:
		var duck := AudioEffectCompressor.new()
		duck.sidechain = &"Urti"
		duck.threshold = b[1]
		duck.ratio = b[2]
		duck.attack_us = 4000.0
		duck.release_ms = 450.0
		AudioServer.add_bus_effect(AudioServer.get_bus_index(b[0]), duck)
	var limit := AudioEffectHardLimiter.new()
	limit.ceiling_db = -0.5
	AudioServer.add_bus_effect(0, limit)
	AudioServer.set_bus_mute(0, "--mute=1" in OS.get_cmdline_user_args())

	var cfg := ConfigFile.new()
	cfg.load(FILE)
	for k: String in BUSES:
		VOLUMES[k] = BUSES[k][0]
		_volume[k] = clampf(float(cfg.get_value("volume", k, 0.8)), 0.0, 1.0)
		_apply(k)
	# blows/ comes last: its files take the place of the older ones of car/ with the same name; they are not in git (audio/CREDITS.md)
	# everything is read now: a load() later could wait for ever for the map's threads (world.gd)
	for dir in ["car", "world", "menu", "jet", "rain", "tank", "blows"]:
		for f in ResourceLoader.list_directory("res://audio/" + dir):
			if f.ends_with(".ogg"):
				var s: AudioStreamOggVorbis = load("res://audio/%s/%s" % [dir, f])
				_files[f.get_basename()] = _unpacked(s) if dir == "blows" and not f.begins_with("scrape") or f.get_slice("_", 0) in ["hit", "pop", "bang"] else s
	_ui.bus = "Menu"
	add_child(_ui)


## 0...1, as on a slider.
func get_volume(key: String) -> float:
	return _volume.get(key, 0.8)


func set_volume(key: String, v: float) -> void:
	if not BUSES.has(key):
		return
	_volume[key] = clampf(v, 0.0, 1.0)
	_apply(key)
	var cfg := ConfigFile.new()
	cfg.load(FILE)
	cfg.set_value("volume", key, _volume[key])
	cfg.save(FILE)


func _apply(key: String) -> void:
	# the ear hears a square as even steps
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index(BUSES[key][1]), linear_to_db(maxf(pow(_volume[key], 2.0) * 1.5, 0.00001)))
	if key == "strada":
		AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Cabina"), linear_to_db(maxf(pow(_volume[key], 2.0) * 1.5, 0.00001)))


## The sound of a button: "hover", "click" or "back".
func ui(kind: String) -> void:
	_ui.stream = _files.get(kind)
	_ui.play()


func stream(file: String, loop := false) -> AudioStream:
	var s: AudioStream = _files.get(file)
	if s == null:
		push_error("no sound " + file)
	elif loop:
		s.loop = true
		s.loop_offset = PRE
	return s


## The sound of a blow or of the exhaust, decoded (one channel). To start an Ogg file takes half a millisecond, a blow starts four at once, and that in the
## physics step in which a wall breaks; this starts in some hundredths of one. All of them together take about 14 MB.
static func _unpacked(s: AudioStreamOggVorbis) -> AudioStream:
	var p := s.instantiate_playback()
	p.start(0.0)
	var a: PackedVector2Array = p.mix_audio(1.0, int(s.get_length() * AudioServer.get_mix_rate()))
	if a.is_empty():
		return s
	var data := PackedByteArray()
	data.resize(a.size() * 2)
	for i in a.size():
		data.encode_s16(i * 2, int(clampf(a[i].x, -1.0, 1.0) * 32767.0))
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = int(AudioServer.get_mix_rate())
	w.data = data
	return w


## How many files are called `name`_0, _1...
func count(file: String) -> int:
	if not _counts.has(file):
		var n := 0
		while _files.has("%s_%d" % [file, n]):
			n += 1
		_counts[file] = n
	return _counts[file]


## Where the listener is: `inside` the car (0 or 1), `echo` 0 in the open ... 1 in a tunnel.
func place(inside: float, echo: float, dt: float) -> void:
	var world := AudioServer.get_bus_index("Mondo")
	inside_now = move_toward(inside_now, inside, dt * 6.0)
	_echo = move_toward(_echo, echo, dt * 2.5)
	_low.cutoff_hz = 20000.0 * pow(1500.0 / 20000.0, inside_now)
	AudioServer.set_bus_effect_enabled(AudioServer.get_bus_index("Fuori"), 0, inside_now > 0.01)
	_reverb.wet = 0.42 * _echo * (1.0 - 0.6 * inside_now)
	_reverb.dry = 1.0 - 0.15 * _echo
	AudioServer.set_bus_effect_enabled(world, 0, _echo > 0.02)


## Sets a volume only when one can hear the difference. For each new one Godot makes a list that its audio thread reads without a
## lock and that is freed two frames later, so the fewer the better.
static func loud(p: Node, db: float) -> void:
	if absf(p.volume_db - db) > 0.15:
		p.volume_db = db


## Fades the world out (menu, loading) or in.
func hush(on: bool) -> void:
	_hush_to = 0.0 if on else 1.0


func _process(dt: float) -> void:
	_hush = move_toward(_hush, _hush_to, minf(dt, 0.1) * 3.0)
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Mondo"), linear_to_db(maxf(_hush, 0.00001)))
