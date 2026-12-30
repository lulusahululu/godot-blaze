# Installation

The short version, with Claude Code, is in the [README](../README.md#install). This page has the other clients and the steps by hand.

## Get the server

**With Rust** (1.89 or newer):

```bash
cargo install --locked --git https://github.com/lulusahululu/godot-blaze
```

**From a clone**, to change the code:

```bash
git clone https://github.com/lulusahululu/godot-blaze.git
```

```bash
cargo install --locked --path godot-blaze
```

**Without Rust:** when the [releases page](https://github.com/lulusahululu/godot-blaze/releases) has a release, download the archive for your system and extract it to a permanent folder.

| Platform | File |
| --- | --- |
| Windows x86_64 | `godot-blaze-x86_64-pc-windows-msvc.zip` |
| Linux x86_64 | `godot-blaze-x86_64-unknown-linux-gnu.tar.gz` |
| macOS Apple Silicon | `godot-blaze-aarch64-apple-darwin.tar.gz` |
| macOS Intel | `godot-blaze-x86_64-apple-darwin.tar.gz` |

## Other clients

Point `command` at the program (`which godot-blaze`, or `where godot-blaze` on Windows, prints its path) and `GODOT_PATH` at your Godot:

```json
{
  "mcpServers": {
    "godot": {
      "command": "/path/to/godot-blaze",
      "args": [],
      "env": {
        "GODOT_PATH": "/path/to/Godot_v4.x-stable"
      }
    }
  }
}
```

| Client | Config location |
| --- | --- |
| Claude Code | `.mcp.json` in the project root, or `claude mcp add godot -e GODOT_PATH=/path/to/godot -- /path/to/godot-blaze` |
| Claude Desktop | `claude_desktop_config.json` |
| Cursor | `.cursor/mcp.json` |
| VS Code | `.vscode/mcp.json` (uses a top-level `servers` key instead of `mcpServers`) |
| Antigravity / others | the client's MCP settings file |

On Windows, escape backslashes in JSON: `"C:\\Program Files\\godot-blaze\\godot-blaze.exe"`.

Both paths are machine-specific. Don't commit a `.mcp.json` with real paths: commit a `.mcp.json.example` with placeholders, add `.mcp.json` to `.gitignore`, and let each developer copy it locally.

## Add the addon

The addon is built into the server. Ask your assistant to call `godot_update_addon`: it copies the addon to `addons/godot_mcp` and enables it in `project.godot`.

By hand: copy `addons/godot_mcp` from this repository into your project's `addons/` folder, open the project, and enable **Godot Blaze** in **Project → Project Settings → Plugins**.

- The addon refuses to start in Godot older than 4.5 and warns in the Output panel in one newer than 4.8.
- It listens on a port worked out from the project's path, and a server started in the project's folder works out the same one, so several projects can be open at once. See [Bridge port](configuration.md#bridge-port).
- It leaves itself out of exported games while the plugin is enabled. If you export with it disabled, add `addons/godot_mcp/*` to the export preset's exclude filter.
