@tool
extends RefCounted
## Keeps the editor quick to answer while an MCP client is working, and quiet otherwise.
##
## The bridge answers once per editor frame, and an unfocused editor sleeps 100 ms between frames
## (interface/editor/timers/unfocused_low_processor_mode_sleep_usec). That sleep, not the work,
## is what a call then waits for. After a command the sleep is shortened: to BURST_USEC while
## commands keep coming, then to WARM_USEC for a while, so that the first call after a pause is
## quick as well. After that the editor has its own value back.
##
## The editor writes its value again whenever its window gains or loses focus. A value this class
## did not write is therefore the editor's, and becomes the one to give back.

const BURST_USEC: int = 500
const BURST_MSEC: int = 250
const WARM_USEC: int = 10000
const DEFAULT_WARM_SECONDS: float = 30.0

var enabled: bool = true
var warm_msec: int = int(DEFAULT_WARM_SECONDS * 1000.0)
## Read and write the sleep; tests replace them.
var read_sleep: Callable = func() -> int: return OS.low_processor_usage_mode_sleep_usec
var write_sleep: Callable = func(usec: int) -> void: OS.low_processor_usage_mode_sleep_usec = usec

var _last_command_msec: int = -1
## The value this class wrote and has not given back; -1 for none.
var _written: int = -1
## The editor's own value, valid while _written is not -1.
var _editor_value: int = 0

## Reads the project settings godot_mcp/fast_responses and godot_mcp/warm_seconds.
func read_configuration() -> void:
    enabled = bool(ProjectSettings.get_setting("godot_mcp/fast_responses", true))
    var seconds: Variant = ProjectSettings.get_setting("godot_mcp/warm_seconds", DEFAULT_WARM_SECONDS)
    if seconds is int or seconds is float:
        warm_msec = int(clampf(float(seconds), 0.0, 3600.0) * 1000.0)

## An authenticated command arrived.
func note_command(now_msec: int) -> void:
    _last_command_msec = now_msec
    update(now_msec)

## Called every frame, and after each command.
func update(now_msec: int) -> void:
    var wanted: int = _wanted(now_msec)
    if wanted < 0:
        release()
        return
    var current: int = read_sleep.call()
    if _written < 0 or current != _written:
        _editor_value = current
    # Never slower than the editor itself: a focused one sleeps less than WARM_USEC.
    var target: int = mini(wanted, _editor_value)
    if current != target:
        write_sleep.call(target)
    _written = target

## Gives the editor its own value back, unless the editor has written one since.
func release() -> void:
    if _written >= 0 and int(read_sleep.call()) == _written:
        write_sleep.call(_editor_value)
    _written = -1

## The longest sleep that suits the time since the last command; -1 to leave it to the editor.
func _wanted(now_msec: int) -> int:
    if not enabled or _last_command_msec < 0:
        return -1
    var quiet: int = now_msec - _last_command_msec
    if quiet <= BURST_MSEC:
        return BURST_USEC
    if quiet <= warm_msec:
        return WARM_USEC
    return -1
