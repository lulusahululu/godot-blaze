# Godot Blaze

Let Claude and other AI assistants see, edit, run and debug your Godot 4 game. A fast Godot MCP ([Model Context Protocol](https://modelcontextprotocol.io)) server: one Rust program and a small Godot addon. No Node.js or Python.

> Built on [zeegzoog/godot-mcp](https://github.com/zeegzoog/godot-mcp) v0.21.0 (MIT) by Oleg Alexandrov and contributors, who wrote most of the tools. Godot Blaze adds the speed with the editor in the background, a shorter tool list, shorter replies, and clear errors when a game stops at a script error.

## What it can do

| Area | Examples |
| --- | --- |
| Scenes and nodes | Create, open and save scenes; add, move, copy and remove nodes; set properties. Node edits can be undone with `Ctrl+Z` |
| Scripts | Create, read, edit and check GDScript; find definitions and references |
| Run and play | Start the game, press keys and buttons, take screenshots, read the live node tree |
| Debug | Errors with file and line, breakpoints, variables, frame-by-frame stepping |
| Project | Resources, shaders, import settings, input map, project settings, moving files without breaking references |
| Export | Create export presets and export the game |

There are about 80 tools. The assistant sees the 20 everyday ones and two that find and run the rest, which keeps the list at 23 KB. Every tool is described in [docs/tools.md](docs/tools.md).

## How fast it is

Median times per call, on an Apple M5 with Godot 4.8 and the editor **in the background**, which is where it is while you talk to an assistant:

| | Godot Blaze | zeegzoog 0.21.0 | satelliteoflove 4.4.0 | sunerpy 0.8.0 | godot-ai 4.6.2 |
| --- | --- | --- | --- | --- | --- |
| Read a node | **0.42 ms** | 100 ms | 100 ms | 100 ms | 200 ms |
| Change a node | **0.30 ms** | 100 ms | 100 ms | 100 ms | 200 ms |
| Server memory | 9 MB | **7 MB** | 106 MB | 59 MB | 239 MB |

The first call after 30 quiet seconds is slower, up to about 100 ms. The method, the CPU cost and what was not measured are in [BENCHMARK.md](BENCHMARK.md).

## Install

You need:

- **Godot 4.5 or newer**; C# projects are untested
- **Rust 1.89 or newer**, from [rustup.rs](https://rustup.rs)
- An MCP client, such as Claude Code, Claude Desktop, Cursor or VS Code

### 1. Install the server

```bash
cargo install --locked --git https://github.com/lulusahululu/godot-blaze
```

This puts `godot-blaze` in `~/.cargo/bin` (Windows: `%USERPROFILE%\.cargo\bin`). Check it with `godot-blaze --version`.

### 2. Connect it to your assistant

**Claude Code:** run this in your Godot project's folder, with the path of your own Godot program:

```bash
claude mcp add godot -e GODOT_PATH=/Applications/Godot.app/Contents/MacOS/Godot -- godot-blaze
```

| System | Typical `GODOT_PATH` |
| --- | --- |
| macOS | `/Applications/Godot.app/Contents/MacOS/Godot` |
| Windows | `C:\Godot\Godot_v4.8-stable_win64.exe` |
| Linux | `/usr/local/bin/godot` |

**Other clients:** see [docs/installation.md](docs/installation.md#other-clients).

### 3. Add the addon to your project

Start your assistant in the project's folder and ask:

```text
Install the Godot addon in this project with godot_update_addon, then open the editor with godot_launch_editor and call godot_get_project_info.
```

The addon is built into the server, so there is nothing else to download. It goes to `addons/godot_mcp` and is switched on for you. If the editor already has the project open, close it first.

**It works** when the answer names your project. Now try: *"Run my game, take a screenshot and tell me about any errors."*

### Update

Run step 1 again with `--force`, restart your assistant, and ask it to run `godot_update_addon`.

### Remove

```bash
claude mcp remove godot
```

```bash
cargo uninstall godot-blaze
```

Then turn the plugin off in **Project → Project Settings → Plugins** and delete `addons/godot_mcp`.

## If something does not work

| Problem | What to do |
| --- | --- |
| `godot-blaze` is not found | Use its full path, such as `~/.cargo/bin/godot-blaze`, in step 2 |
| The assistant cannot reach the editor | Open the project in Godot, and check that **Godot Blaze** is on in **Project Settings → Plugins**. Start the assistant in the project's folder |
| A tool says the addon is older than the server | Ask the assistant to run `godot_update_addon` with `restart_editor: true` |
| You want every tool listed | Set `GODOT_MCP_TOOLS=full` ([configuration](docs/configuration.md)) |
| The idle editor uses too much CPU for 30 s after a call | Turn off `godot_mcp/fast_responses` in the project settings |

## Safety

The addon listens on your own computer only and asks for a secret token. An assistant can still change and delete project files and run your game, so keep the project in Git. See [docs/security.md](docs/security.md).

## How it works

```text
AI client <-stdio-> godot-blaze <-local WebSocket-> addons/godot_mcp (inside the Godot editor)
                        |
                        +-> the Godot program, when no editor is open
```

## Documentation

[Installation](docs/installation.md) · [Configuration](docs/configuration.md) · [Tools](docs/tools.md) · [Running game](docs/running-game.md) · [Game checks](docs/game-checks.md) · [Security](docs/security.md) · [Changelog](CHANGELOG.md)

## Status

Tested on macOS with Godot 4.8. The original project supports Godot 4.5 to 4.8 on Windows, Linux and macOS; Godot Blaze's changes have not been tested on the others yet.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md), and [SECURITY.md](SECURITY.md) to report a vulnerability. AI agents start with [AGENTS.md](AGENTS.md).

## License

MIT. See [LICENSE](LICENSE). Copyright of the original work: Oleg Alexandrov.
