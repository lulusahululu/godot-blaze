# Benchmark results

## Godot Blaze (2026-12-30)

Godot Blaze is zeegzoog v0.21.0 plus burst mode and a smaller default tool list. Same machine and method as phase 0 below; Godot reported the expected focus for every timed block. Medians in milliseconds, 95th percentile in brackets.

| | Original | Ours |
|---|---|---|
| Unfocused: read node | 100.0 (100.4) | **0.42 (1.33)** |
| Unfocused: set node | 100.0 (101.0) | **0.30 (1.28)** |
| Unfocused: scene tree, 102 nodes | 100.1 (100.8) | **0.64 (0.72)** |
| Unfocused: scene tree, 10,002 nodes | 99.9 (102.8) | **27.3 (35.3)** |
| Unfocused: read after a 0.3 to 0.45 s pause | 68.0 (101.3) | **7.0 (10.2)** |
| Unfocused: 100 edits sent together, median of 5 | 199.7 | **13.4** |
| Focused: read / set node | 6.9 / 7.9 | **0.38 / 0.28** |
| Focused: read after a pause | 2.5 (8.0) | 4.4 (8.6) |
| Tool list at session start | 78 tools, 96 KB | **22 tools, 23 KB** |
| Start until ready | 5 ms | 4 ms |
| Server memory (small project) | 10 MB | 9 MB |
| Correctness checks | 5 of 5 | 5 of 5 |

### Against the targets

| Target | Result |
|---|---|
| Start under 30 ms | met, 4 ms |
| Editor call, focused, 95th pct under 10 ms | met, except the full 10,002-node tree (33 ms) |
| Editor call, unfocused, 95th pct under 15 ms | met for calls in a row (1.3 ms) and after a short pause (10.2 ms); **not** for the first call after 30 s of quiet or the full 10,002-node tree |
| 100 edits under 50 ms | met, 31 ms at worst |
| Tool list under 25 KB | met, 23 KB |
| Memory under 40 MB | met, 23 MB at most |
| No false successes | met on the 5 checks |
| Search and indexing | not measured |

### CPU cost, editor unfocused (percent of one core)

| Calls without a pause | The 30 s after the last call | Afterwards |
|---|---|---|
| 37.4% | 13.8% | 2.4% (Godot's own setting is back) |

The first call after that is slow again: it waits for up to one 100 ms frame (80 ms in the one sample taken).

### Tests

- Unit and protocol tests: everything passes except 8 tests of the original project's GitHub bot scripts, which fail the same way on the untouched code.
- End-to-end tests with Godot 4.8: 210 of 211 pass. `click_node_completes_a_click_while_the_tree_is_paused` is flaky: alternating runs passed 1 of 8 on our code and 3 of 8 on the untouched code. It starts a game directly and does not use the editor addon.
- The headless end-to-end tests ran in parallel groups; the project's own instructions run them one by one.

# Phase 0 results

Date: 2026-12-30. Apple M5, macOS 27.3, Godot 4.8 stable, on battery. Raw data: `bench/results/`.

## Decision

**Build on `zeegzoog/godot-mcp` (Rust, MIT) instead of starting from zero.** The measurements showed that it mainly needed burst mode and a few tools:

- It was the lightest and quickest to start, and passed all five correctness checks.
- Its slowness with the editor in the background comes from Godot's sleep, not its design. With the sleep forced to 0.5 ms, unfocused reads fell from 100 ms to **0.5 ms**.
- Its main weakness is a 96 KB tool list, against our 25 KB target.

## Burst mode in the real editor

Godot reported its own focus state for every sample.

| Editor state | Back to back, median | After a pause, median | After a pause, 95th pct | CPU between calls (one core) |
|---|---|---|---|---|
| Focused, default | 6.9 ms | 2.8 ms | 7.1 ms | 17.3% |
| Unfocused, default | **100.0 ms** | 68.3 ms | 97.6 ms | 2.3% |
| Unfocused, burst | **0.5 ms** | 37.5 ms | 80.8 ms | 4.5% |
| Unfocused, burst + 20 ms idle | **0.5 ms** | 9.8 ms | 18.9 ms | 11.6% |
| Unfocused, burst + 10 ms idle | **0.5 ms** | 5.9 ms | 10.2 ms | 16.6% |

- CPU was sampled over 6 s (3 s focused) and includes one short burst, so the burst rows are slightly high. CPU *during* a burst was not measured.
- The Godot source shows the editor rewrites the sleep value on focus changes, so the addon must reapply it.
- **Recommended:** 0.5 ms while calls arrive, 10 ms for about 30 s after the last one, then Godot's default. That exact combination has not been tested.

## The five rivals

Median milliseconds per call. Small project: 102 nodes. Big project: 10,002 nodes.

| | zeegzoog 0.21.0 | satelliteoflove 4.4.0 | sunerpy 0.8.0 | godot-ai 4.6.2 | Coding-Solo 0.1.1 |
|---|---|---|---|---|---|
| Language | Rust | Node | Rust | Python | Node |
| Start to tool list | **5** | 117 | 177 | 408 | 44 |
| Server memory | **7 MB** | 106 MB | 59 MB | 239 MB | 61 MB |
| Tools / list size | 78 / 96 KB | 21 / 73 KB | 133 / 493 KB (full profile) | 47 / 132 KB | 14 / **5 KB** |
| Small, focused: read / set | **6.9** / **8.1** | **6.9** / 8.7 | 14.0 / 40.0 | 27.5 / 27.6 | no editor link |
| Small, unfocused: read / set | 100 / 100 | 100 / 100 | 100 / 100 | 200 / 200 | no editor link |
| Big, focused: read / set | **6.8** / 8.7 | 6.9 / **8.6** | 440 / 895 | 27.3 / 27.6 | – |
| Big, unfocused: read / set | 100 / 100 | 100 / 100 | 557 / 1,003 | 200 / 200 | – |
| Big scene tree, focused | **27** | 33 | 541 | 64 (first 5,000 nodes only) | – |
| Correctness | **5 of 5** | 2 of 5 | **5 of 5** | 4 honest or correct, 1 unsupported | 0 of 4 |

Notes:

- **Coding-Solo** starts Godot for every edit: about 140 ms per added node.
- **sunerpy** limits its request rate. My benchmark hit the limit, waited, and left those attempts out of the timings. It checks the whole scene around each edit, which explains the slow big-project numbers. Its default profile lists 22 tools in 28 KB.
- **godot-ai** needs two editor frames per call, hence 200 ms unfocused. Its server was already running when startup was measured, so a cold start is slower. Two small unfocused runs lost focus and were discarded; the third was verified.

### zeegzoog with the sleep forced to 0.5 ms

| Unfocused, median (95th pct) | Normal | Forced |
|---|---|---|
| Read node, small | 100.0 (101.4) | **0.5 (0.6)** |
| Set node, small | 100.1 (101.5) | **8.3 (11.4)** |
| Scene tree, small | 99.9 (101.6) | **1.0 (1.1)** |
| Read node, big | 100.1 (101.2) | **0.5 (0.8)** |
| Set node, big | 100.0 (100.7) | **8.5 (11.6)** |
| Scene tree, big | 99.7 (100.9) | **27.7 (34.0)** |

The sleep was forced all the time here, which is the best case for burst mode. Setting a node still took about 8 ms, because the editor redraws after a change and the next call waited for that. Our version answers calls that follow at once in the same frame.

## Correctness

Each check makes a change, saves, and reads the scene file. "False" means the server reported success but the file disagreed.

| Check | zeegzoog | sunerpy | godot-ai | satelliteoflove | Coding-Solo |
|---|---|---|---|---|---|
| Set and save a position | correct | correct | correct | correct | **false** (position dropped) |
| Wrong value type | refused | refused | refused | **false, and erased the old value** | **false** |
| Unknown property | refused | refused | refused | **false** | **false** |
| Unknown node | refused | refused | refused | refused | **false** (no node added) |
| Property inside a sub-resource | correct | correct | refused, unsupported | **false** | not tested |

I confirmed the satelliteoflove and Coding-Solo failures by reading the saved files.

## Not tested

- Searching and indexing a real project, batches of 100 edits, and complete AI tasks.
- Files changed on disk while open in the editor.
- Windows and Linux, C#, and running-game tools.
- Whether zeegzoog's maintainer would accept changes, and its code quality in depth.

## Running it again

`bench/bench.py SERVER TEMPLATE WORKDIR OUT.json`, with `--smoke` or `--correct` for the untimed checks. `ours` is this folder's release build, and `bench/warm_check.py` measures the CPU cost. It needs `BENCH_RIVALS`, `BENCH_HOME`, `BENCH_GODOT_AI` and `BENCH_SUNERPY_CONFIG`. `bench/make_projects.py` creates the test projects. Time one server at a time and do not touch the Godot window. The downloaded rivals sit in a temporary folder and will need downloading again later.
