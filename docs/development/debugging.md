# Debugging

## Work offline first

- **Missing tool or schema mismatch** — use `.venv-dev/bin/ableton-mcp info` for the local catalog and `make test-contracts` to compare registration and input schemas. Check the selected interpreter and the installed wheel before editing the catalog.
- **Unknown command** — check `runtime_info` with action `status` for the connected script version and available actions. Compare the operation's wire name to `AbletonMCP_Remote_Script/dispatch.py`. The user's installed copy may predate the checkout.
- **Unexpected result** — inspect both the public text and structured status. Inspect fake responses against the real handler. A valid transport reply can still describe an unsuccessful action.
- **Stale pool** — a reloaded script can leave sockets writable after the peer closes. Inspect the idle readability check in `transport/pool.py`. A private loopback TCP pair reproduces this more reliably than a Unix socket pair.
- **Timeout** — a queued callback can be cancelled before it starts. Already-running work can finish after the caller gives up. Retry transport delivery only when zero bytes were sent. A lost acknowledgement cannot prove that an edit failed.
- **Slow browser** — preserve the URI root ordering and search budget in `browser.py`. For `load_browser_item`, the URI traversal gets 15 seconds, the main-thread callback gets 30 seconds and the client waits up to 60 seconds. Max helper searches have a separate 7-second budget. Distinguish exhausted searches from missing items.

## Checks for the person operating Live

Check the selected control surface, the client executable path and whether the installed Remote Script is current. Only the user should deploy changes. Save the set first. Spell flags in full. `--force` replaces the installed copy. `--restart` separately requests a graceful restart after installation. Without that flag the user restarts Live manually. If a Max helper cannot be found, check both companion files in the [User Library](../../README.md#max-for-live-helpers).

For an installation audit, the person operating Live can use `install --list-targets` to compare the packaged version with each installed copy, or `install --dry-run` to inspect the selected target and helper paths. Neither option writes files or restarts Live. Discovery reads Live’s `Library.cfg`, then checks platform defaults. Existing copies take priority, and multiple copies require an explicit selection. `--user-library` points to the existing library containing `Remote Scripts` and `Presets`. `--ableton-path` chooses an existing script directory separately.

A replacement keeps the old script and helper files under `AbletonMCP-backup-*` beside the script directory. After copying, the installer compares file contents against the package, including the helper pairs when the library exists. A failed verification triggers restoration. With `--restart`, an application-specific destination selects its own Live installation. For a User Library, the installer looks separately for one Live application in the standard macOS, Windows or WSL locations. If none or several are found, save your work and restart the intended application manually.

The socket uses localhost on port 9877 by default. Set `ABLETON_MCP_HOST` and `ABLETON_MCP_PORT` in both processes to use a different loopback IPv4 address or port (1–65535). For WSL setups requiring a separate interface, set `ABLETON_MCP_WSL_HOST` to the Windows host's private WSL IPv4 address in both the Live and client environments. Only use a trusted, isolated interface. This command socket has no authentication. Invalid, wildcard and public addresses fall back to localhost. Never expose the port to a public network.

Share only sanitized error messages, versions and the smallest reproducible case. Keep set names, arguments, recordings, paths, logs and credentials local.

## Local safety policy

The Remote Script reads `~/.config/ableton-mcp/safety.json` by default. An explicit `ABLETON_MCP_SAFETY_CONFIG` in Live’s environment selects another file. The file accepts up to 64 KiB of UTF-8 JSON. To inspect a set without permitting edits, use the following policy.

```json
{"read_only": true}
```

- Without a file at the default location, structural deletions of tracks, scenes and clips are disabled, including Arrangement clip deletion. Existing note edits, including clear and replace, remain enabled. A missing explicit file or malformed policy blocks all writes and permits diagnostic reads.
- `allow` and `saved_set_allow` map category names to JSON booleans. The categories are `playback`, `mixing`, `routing`, `structure`, `editing`, `delete` and `undo`. Set `allow.delete` to true to permit deletion in an unsaved set. Saved sets and sets whose save state is unknown also require `saved_set_allow.delete`. Commands under `edit_structure` still require structural editing permission.
- `allow_commands`, when present, limits access to listed wire command names. `deny_commands` lists exclusions. A deny or category restriction takes priority. The `get_script_info` diagnostic stays available. No MCP tool edits these rules.
- Program changes also check the permissions for each operation they need. Clip and native sends require playback and editing. Creating a missing clip or appending a scene also requires structure access. The Max bridge requires structure access and checks device loading permission before loading or reloading. Saved-set limits apply throughout.
- Check `runtime_info.status` for `policy_valid`, `permissions`, `available_actions` and `blocked_actions`. An older script without a handshake cannot enforce these policies. Install the updated copy before relying on them.
