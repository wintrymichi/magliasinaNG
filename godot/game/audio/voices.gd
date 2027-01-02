extends Node
## Recorded lines (autoload Voices): the radio's and those of the people on the street. Every line has an id (a-z, 0-9, _) and its file is called
## <id>.mp3, .ogg or .wav. They are looked for in this order, and a file found first wins:
##   --voices=<folder>, `voci` beside the program, user://voci, res://audio/voices
## with their sub-folders, so a new recording needs no new build. A name may go on after a space ("radio_saluto_1 take 2.mp3").
## What has no file yet is shown as a subtitle for say_seconds() of its text.
##
## Files are read by a thread of our own and not by ResourceLoader, which the map's threads can hold up.

const KINDS := ["mp3", "ogg", "wav"]
const LETTERS := 15.0                    ## a second, in a calm voice

var _files := {}                         # id -> path
var _thread := Thread.new()
var _wake := Semaphore.new()
var _lock := Mutex.new()
var _jobs := []                          # [path, what to call with the sound]
var _stop := false


func _ready() -> void:
	look()


## Lists the files anew (the radio does it each time the menu closes: files can come while the game runs).
func look() -> void:
	_files.clear()
	for dir: String in [Game.option("voices"), "" if OS.has_feature("editor") else OS.get_executable_path().get_base_dir().path_join("voci"),
			"user://voci", "res://audio/voices"]:
		if dir:
			_list(dir, 0)


func _list(dir: String, deep: int) -> void:
	if not DirAccess.dir_exists_absolute(dir):
		return
	for f in DirAccess.get_files_at(dir):
		var id := f.get_basename().to_lower().get_slice(" ", 0)
		if f.get_extension().to_lower() in KINDS and not _files.has(id):
			_files[id] = dir.path_join(f)
	if deep < 3:
		for d in DirAccess.get_directories_at(dir):
			_list(dir.path_join(d), deep + 1)


func has(id: String) -> bool:
	return _files.has(id)


## Calls `done` with the sound of the line, or with null at once when it has none. Later, on the main thread.
func fetch(id: String, done: Callable) -> void:
	if _files.has(id):
		read(_files[id], done)
	else:
		done.call(null)


## The same for any sound file, also one of the player's disk.
func read(path: String, done: Callable) -> void:
	_lock.lock()
	_jobs.append([path, done])
	_lock.unlock()
	if not _thread.is_started():
		_thread.start(_run)
	_wake.post()


func _run() -> void:
	while true:
		_wake.wait()
		if _stop:
			return
		_lock.lock()
		var job: Array = _jobs.pop_front()
		_lock.unlock()
		var s := open(job[0])
		_give.call_deferred(job[1], s)


func _give(done: Callable, s: AudioStream) -> void:
	if done.is_valid():                    # who asked may be gone
		done.call(s)


static func open(path: String) -> AudioStream:
	var b := FileAccess.get_file_as_bytes(path)
	var s: AudioStream = null
	# by what it is, not by its name: a renamed file is common
	if b.size() > 64:
		var head := b.slice(0, 4).get_string_from_ascii()
		if head == "OggS":
			s = AudioStreamOggVorbis.load_from_buffer(b)
		elif head == "RIFF":
			s = AudioStreamWAV.load_from_buffer(b)
		elif head.begins_with("ID3") or b[0] == 0xFF and b[1] & 0xE0 == 0xE0:
			s = AudioStreamMP3.new()
			s.data = b
	if s == null or s.get_length() <= 0.0:
		push_warning("not a sound that can be played: " + path)
		return null
	return s


## The text without the directions for the voice, which stand in square brackets.
static func plain(text: String) -> String:
	var r := RegEx.create_from_string("\\[[^\\]]*\\]\\s*")
	return r.sub(text, "", true).strip_edges()


## How long the subtitle of a line without a sound stays.
static func say_seconds(text: String) -> float:
	return clampf(plain(text).length() / LETTERS + 0.6, 1.6, 30.0)


## A long line in pieces that one can read at a glance, cut at the ends of sentences and then at commas and spaces.
static func in_pieces(text: String, most := 110) -> PackedStringArray:
	var out := PackedStringArray()
	var rest := plain(text)
	while rest.length() > most:
		var cut := -1
		for marks: String in [".!?…", ",;:", " "]:
			for i in range(most, most / 4, -1):
				if rest[i - 1] in marks and (i == rest.length() or rest[i] == " " or marks == " "):
					cut = i
					break
			if cut > 0:
				break
		if cut < 0:
			cut = most
		out.append(rest.left(cut).strip_edges())
		rest = rest.substr(cut).strip_edges()
	if rest:
		out.append(rest)
	return out


func _exit_tree() -> void:
	if _thread.is_started():
		_stop = true
		_wake.post()
		_thread.wait_to_finish()
