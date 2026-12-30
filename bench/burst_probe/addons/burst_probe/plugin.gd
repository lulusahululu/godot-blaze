@tool
extends EditorPlugin
## Benchmark only. Line protocol on 127.0.0.1:19750.
##   MODE <idle_usec> <burst_usec>   0 = leave Godot's own value alone
##   anything else                   echoed with focus state, sleep value and frame number
const QUIET_MS := 250
var srv := TCPServer.new()
var peer: StreamPeerTCP
var buf := ""
var idle := 0
var burst := 0
var last := 0
var hot := false
var resets := 0

func _enter_tree() -> void:
	srv.listen(19750, "127.0.0.1")
	set_process(true)

func _exit_tree() -> void:
	srv.stop()
	_restore()

func _restore() -> void:
	var focused := DisplayServer.window_is_focused()
	var key := "low_processor_mode_sleep_usec" if focused else "unfocused_low_processor_mode_sleep_usec"
	OS.low_processor_usage_mode_sleep_usec = int(EditorInterface.get_editor_settings().get_setting("interface/editor/timers/" + key))

func _want() -> int:
	return burst if hot and burst > 0 else idle

func _process(_d: float) -> void:
	if peer == null or peer.get_status() != StreamPeerTCP.STATUS_CONNECTED:
		if srv.is_connection_available():
			peer = srv.take_connection()
			peer.set_no_delay(true)
			buf = ""
		else:
			return
	peer.poll()
	var n := peer.get_available_bytes()
	if n > 0:
		buf += peer.get_utf8_string(n)
		last = Time.get_ticks_msec()
		hot = true
		while true:
			var i := buf.find("\n")
			if i < 0: break
			var line := buf.substr(0, i)
			buf = buf.substr(i + 1)
			if line.begins_with("MODE "):
				var p := line.split(" ")
				idle = int(p[1]); burst = int(p[2]); resets = 0
				_restore()
			peer.put_data(("%s|%s|%d|%d|%d\n" % [line, DisplayServer.window_is_focused(), OS.low_processor_usage_mode_sleep_usec, Engine.get_process_frames(), resets]).to_utf8_buffer())
	elif hot and Time.get_ticks_msec() - last > QUIET_MS:
		hot = false
		if idle == 0 and burst > 0: _restore()
	var w := _want()
	# EditorNode rewrites this value on every focus change, so reapply each frame.
	if w > 0 and OS.low_processor_usage_mode_sleep_usec != w:
		OS.low_processor_usage_mode_sleep_usec = w
		resets += 1
