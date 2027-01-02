class_name CardLost
extends Logger
## When Windows resets the graphics card, every call to it fails from then on: the engine wrote errors for seven minutes and the game
## stood still (2.1.2027). It cannot be brought back from here, so the game says what has happened and ends at once.
##
## The engine tells it only in its errors. The thread that gets the first one is held here, so that no further ones come; another
## thread shows the message, which must not print anything (the log is locked meanwhile).

## Direct3D: device removed, hung, reset, driver's own error; Vulkan: device lost.
const SIGNS: PackedStringArray = ["0x887a0005", "0x887a0006", "0x887a0007", "0x887a0020", "VK_ERROR_DEVICE_LOST"]
const TEXT := "La scheda grafica si è fermata e Windows l'ha riavviata, quindi il gioco deve chiudersi.\n\nPuoi riaprirlo subito. Se succede ancora, abbassa la qualità grafica nel menu e mandami il registro del gioco (%s)."
const NOTE := "user://card_lost.txt"      # the log itself may miss the last lines

static var one: CardLost
var _lost := false
var _hold := Mutex.new()
## Tests put something else here.
var end := func(why: String) -> void: _end(why)


static func watch() -> void:
	if one == null:
		one = CardLost.new()
		OS.add_logger(one)


func _log_error(_function: String, _file: String, _line: int, code: String, rationale: String, _editor: bool, _type: int, _traces: Array[ScriptBacktrace]) -> void:
	if not is_it(code + " " + rationale):
		return
	_hold.lock()
	var first := not _lost
	_lost = true
	_hold.unlock()
	if first:
		end.call(rationale if rationale else code)


static func is_it(text: String) -> bool:
	var t := text.to_lower()
	for s in SIGNS:
		if s.to_lower() in t:
			return true
	return false


static func _end(why: String) -> void:
	var f := FileAccess.open(NOTE, FileAccess.WRITE)
	if f:
		f.store_string("%s\n%s\n%s\n" % [Time.get_datetime_string_from_system(), why, BlackBox.last])
		f.close()
	# a thread of its own: this one may be the one that Windows wants for the window
	var t := Thread.new()
	t.start(func() -> void:
		OS.alert(TEXT % ProjectSettings.globalize_path("user://logs"), "Ticino Drive")
		OS.kill(OS.get_process_id()))
	while true:
		OS.delay_msec(100)
