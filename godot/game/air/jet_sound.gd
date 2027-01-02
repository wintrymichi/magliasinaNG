class_name JetSound
extends Node3D
## What is heard of the jet: the whine of its compressor, the roar behind it, the afterburner, the wind on the canopy.
## All cut out of recordings of a real one (audio/make_sounds.py, jet).

var jet: Jet
var _whine: AudioStreamPlayer3D
var _roar: AudioStreamPlayer3D
var _burner: AudioStreamPlayer3D
var _cabin: AudioStreamPlayer
var _wind: AudioStreamPlayer
var _blast: AudioStreamPlayer
var _bumps: AudioStreamPlayer
var _gun: AudioStreamPlayer
var _gun_end: AudioStreamPlayer
var _rolled := 0


func _init(j: Jet) -> void:
	jet = j


func _ready() -> void:
	_whine = _far("jet_whine", Vector3(0, 1.9, -4.0), 16.0)
	_roar = _far("jet_roar", JetBody.NOZZLE + Vector3(0, 0, 1.0), 22.0)
	_burner = _far("jet_burner", JetBody.NOZZLE + Vector3(0, 0, 2.5), 26.0)
	_cabin = _near("jet_whine", "Cabina", true)
	_wind = _near("wind", "Motore", true)
	_blast = _near("jet_blast", "Strada", false)
	_bumps = _near("hit_thump_0", "Strada", false)
	_gun = _near("jet_gun", "Motore", true)
	_gun_end = _near("jet_gun_end", "Motore", false)


func _far(file: String, at: Vector3, size: float) -> AudioStreamPlayer3D:
	var p := AudioStreamPlayer3D.new()
	p.stream = Sound.stream(file, true)
	p.position = at
	p.bus = "Motore"
	p.unit_size = size
	p.max_db = 3.0
	p.attenuation_filter_cutoff_hz = 20500.0
	p.panning_strength = 0.6
	add_child(p)
	return p


func _near(file: String, bus: String, loop: bool) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	p.stream = Sound.stream(file, loop)
	p.bus = bus
	add_child(p)
	return p


static func _voice(p: Node, volume: float, pitch: float) -> void:
	if volume < 0.001:
		if p.playing:
			p.stop()
		return
	Sound.loud(p, linear_to_db(volume))
	p.pitch_scale = clampf(pitch, 0.1, 3.0)
	if not p.playing:
		p.play(randf() * 2.0)


func blast() -> void:
	_blast.volume_db = 3.0
	_blast.play()


func update(_dt: float, playing: bool) -> void:
	var f := jet.flight
	var on := jet.on and playing and jet.over <= 0.0
	var e := f.engine if on else 0.0
	var into := Sound.inside_now
	var out := 1.0 - 0.75 * into              # the bus of the engine is not muffled in the cabin: that is done here
	_voice(_whine, (0.25 + 0.55 * e) * out if on else 0.0, 0.72 + 0.62 * e)
	_voice(_roar, pow(e, 1.6) * 1.5 * out, 0.72 + 0.36 * e)
	_voice(_burner, (0.35 * pow(e, 2.0) + 1.6 * f.heat) * out * (1.0 + 0.6 * into) if on else 0.0, 0.9 + 0.15 * f.heat)
	_voice(_cabin, 0.30 * (0.4 + 0.6 * e) * into if on else 0.0, 0.5 + 0.3 * e)
	var shoots := on and jet.gun.fires
	if shoots != _gun.playing:
		if shoots:
			_gun.play()
		else:
			_gun.stop()
			if on:
				_gun_end.volume_db = _gun.volume_db
				_gun_end.play()
	if shoots:
		Sound.loud(_gun, linear_to_db(0.9 * (1.0 - 0.45 * into)))
	var v := f.speed
	_voice(_wind, (0.7 * pow(clampf(v / 230.0, 0.0, 1.2), 1.6) + 0.25 * f.gear * smoothstep(30.0, 90.0, v) + 0.35 * f.plate * smoothstep(40.0, 130.0, v)) if on else 0.0,
			0.6 + v / 260.0)
	if f.on_wheels > _rolled and v > 20.0 and on:
		_bumps.stream = Sound.stream("hit_thump_%d" % (randi() % Sound.count("hit_thump")))
		_bumps.volume_db = -4.0
		_bumps.play()
	_rolled = f.on_wheels


func _exit_tree() -> void:
	for p: Node in get_children():
		p.stop()
