@tool
extends EditorPlugin
## BENCH_FORCE_SLEEP_USEC=500 simulates burst mode for a server that lacks it.
## Benchmark only. Appends "<unix time> <focused> <sleep usec>" to res://.focus on each change.
var prev := ""
func _process(_d: float) -> void:
	var force := int(OS.get_environment("BENCH_FORCE_SLEEP_USEC"))
	if force > 0:
		OS.low_processor_usage_mode_sleep_usec = force
	var s := "%s %d" % [DisplayServer.window_is_focused(), OS.low_processor_usage_mode_sleep_usec]
	if s == prev: return
	prev = s
	var f := FileAccess.open("res://.focus", FileAccess.READ_WRITE if FileAccess.file_exists("res://.focus") else FileAccess.WRITE)
	f.seek_end()
	f.store_line("%.3f %s" % [Time.get_unix_time_from_system(), s])
