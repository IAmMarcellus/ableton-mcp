# AbletonMCP

AbletonMCP connects an MCP client to Ableton Live. The client starts a Python process over stdio. That process sends commands to a separate Remote Script running inside Live.

Use it to inspect a set, work with tracks and routing, edit Session and Arrangement clips, load devices, adjust parameters and control playback. You can also preview MIDI changes and analyze audio files locally. Changes can affect the open set. Start with a disposable copy.

**Track, scene and clip deletion is blocked by default**, including Arrangement clips. Creating or copying a clip into an occupied Arrangement range is always refused. Choose an empty range or explicitly delete the conflicting clips first. Both placements require an updated Remote Script. See [production tools and permissions](docs/production-tools.md) for how to check the connected script, address objects safely and enable optional features.

## Set up a local checkout

These deployment steps are for the person operating Live. Use Python 3.10 or later and [uv](https://docs.astral.sh/uv/). From the project root, sync the runtime environment and check the local catalog.

```sh
uv sync --locked
uv run --locked ableton-mcp version
uv run --locked ableton-mcp info
```

Save your work and close Live. Use `uv run --locked ableton-mcp install --list-targets` to compare installed versions and `install --dry-run` to preview the destination. Run `uv run --locked ableton-mcp install` to copy the Remote Script. To update an existing installation, add `--force`. Select a specific existing library with `--user-library` or a script directory with `--ableton-path`.

This checkout installs into a folder named `AbletonMCP`. Replacement overwrites that folder. Restarting Live is a separate step. The optional `--restart` flag requests a normal quit and relaunch. Earlier installers can terminate Live without saving.

Open Live, select **AbletonMCP** under **Settings → Link, Tempo & MIDI → Control Surface**, and leave Input and Output set to **None**.

### Max for Live helpers

Audio capture and MIDI program changes use Max for Live devices. The installer checks Live's library preferences and platform defaults and copies each device and its JavaScript companion into the selected library. For a manual installation, copy the matching `.amxd` and `.js` files from `AbletonMCP_Remote_Script/MaxForLive/` into these folders under your library.

| File stem | Destination |
| --- | --- |
| `AbletonMCP_AudioCapture` | `Presets/Audio Effects/Max Audio Effect/AbletonMCP/` |
| `AbletonMCP_ProgramChange` | `Presets/MIDI Effects/Max MIDI Effect/AbletonMCP/` |

### Connect a client

Give your MCP client the absolute path to the executable and the `server` argument. For clients with a JSON configuration, use the following structure.

```json
{
  "mcpServers": {
    "AbletonMCP": {
      "command": "/absolute/path/to/ableton-mcp/.venv/bin/ableton-mcp",
      "args": ["server"]
    }
  }
}
```

On Windows the executable is `.venv\Scripts\ableton-mcp.exe`. Escape backslashes in JSON. Restart your client after updating server code. The client owns the stdio process. There is no HTTP endpoint to open.

Try asking the client to list the current tracks and tempo. If it cannot reach Live, check the control surface selection and [connection troubleshooting](docs/development/debugging.md).

## Compatibility and limitations

- The v1 catalog now covers 28 tools and 170 named actions, plus the `tool_contracts` discovery endpoint. [Core contracts](src/ableton_mcp/contracts/catalog.py) and [production contracts](src/ableton_mcp/contracts/production.py) list the parameters. Use `runtime_info` with action `status` to check availability.
- `recording_control` retains its legacy behavior. Start can prepare playback and stop acknowledges the request. Neither confirms a change to Live's recording state. The two recording queries are unsupported.
- Remote Script 2.0 advertises a 16 MiB request limit. Legacy connections retain the 4096-byte limit. Replacing notes still involves separate clear and add operations, so save your set first.
- The Live socket defaults to loopback on TCP port 9877. Keep it local. See [debugging](docs/development/debugging.md) for WSL.

## Development

Run `make setup` and `make verify` from a POSIX shell. The developer environment is separate from the runtime environment. The verification suite works without Live, Max or a running server.

Start with [AGENTS.md](AGENTS.md) for the code map, style rules, tests and change recipes.

## License

All rights reserved. See [LICENSE](LICENSE) for the terms. This third-party integration is unaffiliated with Ableton.
