extends Node
## A lost graphics card ends the game: the errors are known by their text, and the process is gone shortly after the first one.
##   godot --headless --path godot/game res://tests/card_lost_test.tscn [-- --now=1: is lost; has to be ended by the game itself]


func _ready() -> void:
	CardLost.watch()
	if "--now=1" in OS.get_cmdline_user_args():
		push_error("CreateResource failed with error 0x887a0005.")
		print("card_lost_test: FAILED, it goes on")
		get_tree().quit(1)
		return
	var good := CardLost.is_it("Present failed with error 0x887A0005.") and CardLost.is_it("x VK_ERROR_DEVICE_LOST") \
			and not CardLost.is_it("Not enough room in the RESOURCES descriptor heap. 0x8007000e")
	var t := Time.get_ticks_msec()
	var pid := OS.create_process(OS.get_executable_path(), ["--headless", "--path", ProjectSettings.globalize_path("res://"), "res://tests/card_lost_test.tscn", "--", "--now=1"])
	while OS.is_process_running(pid) and Time.get_ticks_msec() - t < 20000:
		await get_tree().create_timer(0.2).timeout
	good = good and not OS.is_process_running(pid) and OS.get_process_exit_code(pid) != 1 and FileAccess.file_exists(CardLost.NOTE)
	print("card_lost_test: ", "all ok, ended after %.1f s" % ((Time.get_ticks_msec() - t) / 1000.0) if good else "FAILED")
	get_tree().quit(0 if good else 1)
