extends Node
## The car radio (autoload Radio): songs, and between them the people of the station, whose lines are recordings or, as long as
## there are none, subtitles (voices.gd).
##
##   radio/songs.json      the stations and their songs: title, performer, licence and source of each
##   radio/programme.json  what is said: pieces of one or more lines; written for ElevenLabs, [directions] in brackets
##   radio/music/          the songs, Ogg Vorbis, read as they are (no import)
##
## It plays while the game says so (run), pauses in the menu, and goes on in the jet. Whoever wants to be heard calls duck(true).
## --radio=0: silent and out of sight, for tests; a test that wants it asks with --radio=1.

const DIR := "res://audio/radio/"
const FILE := "user://radio.cfg"
const OFF := -1
const LOUD := 0.0                        ## dB of a song at the volume the player chose: a bit under the engine at full throttle
const BED := -17.0                       ## of the music under a voice, compared with a song
const DUCKED := -14.0                    ## while somebody in the game speaks
const CARD := 6.0                        ## seconds that the title stays
const TURNS := ["ident", "ad", "news", "ident", "talk", "ad", "traffic"]      ## what comes between two songs, over and over
## As in the other pages of the menu: key -> [name, choices, default]
const OPTIONS := {"subtitles": ["Sottotitoli della radio", ["Sempre", "Solo senza voce", "Mai"], 0]}

signal changed(key: String)

var stations := []                       ## [{key, name, songs...}]
var songs := {}                          ## id -> {title, artist, ...}
var station := 0                         ## OFF: switched off
var speakers := {}                       # voice -> name
var _pieces := {}                        # kind -> [piece]
var _intro := {}                         # song -> [piece]
var _bags := {}                          # what is still to come, by kind: nothing twice before all was heard
var _turn := 0
var _song := AudioStreamPlayer.new()
var _bed := AudioStreamPlayer.new()
var _voice := AudioStreamPlayer.new()
var _next := ""                          # the song after the talk
var playing := ""                        ## the song that one hears, "" while somebody speaks
var _queue := []                         # lines still to say: [id, voice, text]
var _line := []                          # the line being said
var _left := 0.0                         # of it, seconds
var _parts := PackedStringArray()
var _long := 0.0
var _with_voice := false
var _waits := false                      # for a file
var _talking := false
var _rest := 0.0                         # seconds until the next thing
var _ask := 0                            # only the last request counts
var _runs := false
var _gain := 0.0                         # 0 silent ... 1
var _bed_gain := 0.0
var _low := 0.0                          # 0 ... 1, ducked
var _ducks := 0
var _dead := Game.option("radio") == "0"      # or there are no songs
var _layer := CanvasLayer.new()
var _sub := PanelContainer.new()
var _who := Label.new()
var _said := Label.new()
var _card := PanelContainer.new()
var _name := Label.new()
var _title := Label.new()
var _shown := 0.0
var _subtitles := get_option("subtitles")


func _ready() -> void:
	var s: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(DIR + "songs.json"))
	stations = s.stations
	songs = s.songs
	var p: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(DIR + "programme.json"))
	speakers = p.voices
	for key: String in p.pieces:
		var piece: Dictionary = p.pieces[key]
		piece.key = key
		if piece.kind == "song":
			_intro.get_or_add(piece.song, []).append(piece)
		else:
			_pieces.get_or_add(piece.kind, []).append(piece)
	var cfg := ConfigFile.new()
	cfg.load(FILE)
	_dead = _dead or stations.is_empty()
	station = clampi(int(cfg.get_value("radio", "station", 0)), OFF, stations.size() - 1)
	for a: AudioStreamPlayer in [_song, _bed, _voice]:
		a.bus = "Radio"
		add_child(a)
	_song.finished.connect(_talk)
	_voice.finished.connect(func() -> void: _left = minf(_left, 0.25))
	_draw()


func get_option(key: String) -> int:
	var cfg := ConfigFile.new()
	cfg.load(FILE)
	return clampi(int(cfg.get_value("radio", key, OPTIONS[key][2])), 0, OPTIONS[key][1].size() - 1)


func set_option(key: String, choice: int) -> void:
	_save(key, choice)
	_subtitles = choice
	changed.emit(key)


func _save(key: String, v: int) -> void:
	var cfg := ConfigFile.new()
	cfg.load(FILE)
	cfg.set_value("radio", key, v)
	cfg.save(FILE)


## The game calls it every picture: is somebody in a car (or the jet), and no menu over it?
func run(on: bool) -> void:
	if on and not _runs:
		Voices.look()
	_runs = on and not _dead


func runs() -> bool:
	return _runs


## Turned down while somebody else speaks. Calls count: each duck(true) needs its duck(false).
func duck(on: bool) -> void:
	_ducks = maxi(_ducks + (1 if on else -1), 0)


## The button: next station, after the last one off.
func turn() -> void:
	if _dead:
		return
	station += 1
	if station >= stations.size():
		station = OFF
	_save("station", station)
	_silence()
	_show_card()


func next_song() -> void:
	if station == OFF or _dead:
		turn()
		return
	_silence()
	_play(_draw_song())


func _silence() -> void:
	_ask += 1
	_waits = false
	for a: AudioStreamPlayer in [_song, _bed, _voice]:
		a.stream_paused = false
		a.stop()
	_queue = []
	_line = []
	_talking = false
	_rest = 0.0
	playing = ""
	_next = ""
	_sub.visible = false


## The next one of a bag: shuffled, and filled again when it is empty, without the last one first.
func _from(bag: String, all: Array) -> Variant:
	if all.is_empty():
		return null
	var b: Array = _bags.get_or_add(bag, [])
	if b.is_empty():
		b.append_array(all)
		b.shuffle()
		if b.size() > 1 and b[-1] == _bags.get(bag + " last"):
			b.push_front(b.pop_back())
	var got: Variant = b.pop_back()
	_bags[bag + " last"] = got
	return got


func _draw_song() -> String:
	var st: Dictionary = stations[station]
	return _from("songs " + st.key, st.songs)


## May this be said at this hour and on this station? "hours": [from, to], also over midnight.
func fits(piece: Dictionary) -> bool:
	if piece.has("station") and piece.station != stations[station].key:
		return false
	if not piece.has("hours"):
		return true
	var h := fposmod(Sound.hour, 24.0)
	var a: float = piece.hours[0]
	var b: float = piece.hours[1]
	return h >= a and h < b if a < b else h >= a or h < b


func _piece(kind: String) -> Dictionary:
	for i in _pieces.get(kind, []).size():
		var p: Dictionary = _from(kind, _pieces[kind])
		if fits(p):
			return p
	return {}


## Between two songs: one piece in its turn, then what there is to say about the next song.
func _talk() -> void:
	playing = ""
	_next = _draw_song()
	var kind: String = TURNS[_turn % TURNS.size()]
	_turn += 1
	_queue = []
	var p := _piece(kind)
	if p.is_empty():
		p = _piece("ident")
	var say := [p] if p else []
	if _intro.has(_next):
		say.append(_from("intro " + _next, _intro[_next]))
	for piece: Dictionary in say:
		for i in piece.lines.size():
			_queue.append(["radio_%s_%d" % [piece.key, i + 1], piece.lines[i][0], piece.lines[i][1]])
	if _queue.is_empty():
		_play(_next)
		return
	_bed_gain = 0.0
	_talking = true
	_rest = 1.2
	_load(DIR + "music/" + songs[stations[station].bed].file, func(s: AudioStream) -> void:
		if s is AudioStreamOggVorbis:
			s.loop = true
		_bed.stream = s
		_bed.play())


func _load(path: String, then: Callable) -> void:
	_ask += 1
	_waits = true
	var mine := _ask
	Voices.read(path, func(s: AudioStream) -> void:
		if mine == _ask:
			_waits = false
			if s:
				then.call(s))


## `into`: 0...1, where to begin; switched on, a radio is in the middle of something.
func _play(song: String, into := 0.0) -> void:
	_next = song
	_load(DIR + "music/" + songs[song].file, func(s: AudioStream) -> void:
		playing = song
		_song.stream = s
		_song.play(s.get_length() * into)
		_bed_gain = 0.0
		_show_card())


func _say() -> void:
	_line = _queue.pop_front()
	_parts = Voices.in_pieces(_line[2])
	_waits = true
	_ask += 1
	var mine := _ask
	Voices.fetch(_line[0], func(s: AudioStream) -> void:
		if mine != _ask:
			return
		_waits = false
		_with_voice = s != null
		_long = s.get_length() + 0.25 if s else Voices.say_seconds(_line[2])
		_left = _long
		if s:
			_voice.stream = s
			_voice.play())


func _process(dt: float) -> void:
	dt = minf(dt, 0.1)
	var on := _runs and station != OFF
	_gain = move_toward(_gain, 1.0 if on else 0.0, dt * (4.0 if _runs else 8.0))
	_low = move_toward(_low, 1.0 if _ducks else 0.0, dt * 4.0)
	var still := not on and _gain == 0.0
	for a: AudioStreamPlayer in [_song, _bed, _voice]:
		if a.stream_paused != still:
			a.stream_paused = still
	_layer.visible = _runs
	if _runs:
		_shown = maxf(_shown - dt, 0.0)
		_card.modulate.a = minf(_shown, 1.0)
		_card.visible = _shown > 0.0
	if not on:
		return
	var loud := linear_to_db(maxf(_gain * _gain, 0.00001)) + LOUD + DUCKED * _low
	Sound.loud(_song, loud)
	Sound.loud(_voice, loud)
	_bed_gain = move_toward(_bed_gain, 1.0 if _line or _queue else 0.0, dt * 0.8)
	Sound.loud(_bed, loud + BED + linear_to_db(maxf(_bed_gain, 0.00001)))
	if _waits:
		return
	if _line:
		_left -= dt
		_show_line()
		if _left <= 0.0:
			_line = []
			_rest = 0.35
			_sub.visible = false
		return
	_rest -= dt
	if _rest > 0.0:
		return
	if _queue:
		_say()
	elif _talking:
		if _bed_gain <= 0.0:
			_talking = false
			_bed.stop()
			_play(_next)
	elif not _song.playing:
		_rest = 1.0                          # no haste when a file cannot be read
		_play(_draw_song(), randf_range(0.1, 0.5))


func _show_line() -> void:
	_sub.visible = _subtitles == 0 or _subtitles == 1 and not _with_voice
	if not _sub.visible:
		return
	# each part as long as its share of the letters
	var all := 0
	for p in _parts:
		all += p.length()
	var at := (1.0 - _left / _long) * all
	var text := _parts[-1]
	for p in _parts:
		if at < p.length():
			text = p
			break
		at -= p.length()
	if _said.text != text:
		_said.text = text
		_sub.reset_size()
	_who.text = speakers.get(_line[1], "")


func _show_card() -> void:
	_name.text = "Radio spenta" if station == OFF else stations[station].name
	var s: Dictionary = songs.get(playing, {})
	_title.text = "%s\n%s" % [s.title, s.artist] if s else ("" if station == OFF else stations[station].slogan)
	_title.visible = _title.text != ""
	_card.reset_size()
	_shown = CARD


func _draw() -> void:
	_layer.layer = 2
	_layer.visible = false
	add_child(_layer)
	# above the line of the people on the street, which has the lowest 150 pixels
	_sub.add_theme_stylebox_override("panel", StyleBoxEmpty.new())
	_sub.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	_sub.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_sub.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_sub.offset_bottom = -150
	_sub.offset_top = -150
	_sub.visible = false
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 0)
	_sub.add_child(v)
	_font(_who, 16, 800, UiTheme.PAPER)
	_font(_said, 23, 500, UiTheme.PAPER)
	_said.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_said.custom_minimum_size.x = 760
	for l: Label in [_who, _said]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		v.add_child(l)
	_layer.add_child(_sub)
	_card.add_theme_stylebox_override("panel", StyleBoxEmpty.new())
	_card.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	_card.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_card.offset_right = -28
	_card.offset_left = -28
	_card.offset_top = 28
	_card.visible = false
	var c := VBoxContainer.new()
	c.add_theme_constant_override("separation", 2)
	_card.add_child(c)
	_font(_name, 21, 800, UiTheme.PAPER)
	_font(_title, 17, 500, UiTheme.PAPER)
	_name.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	c.add_child(_name)
	c.add_child(_title)
	_layer.add_child(_card)


static func _font(l: Label, size: int, wght: int, color: Color) -> void:
	l.add_theme_font_override("font", UiTheme.font(wght))
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.75))       # no box, as the words of the Hud
	l.add_theme_constant_override("outline_size", size / 6 + 3)
