# Debugging

## Work offline first

- **Missing tool or schema mismatch** — use `.venv-dev/bin/ableton-mcp info` for the local catalog and `make test-contracts` to compare registration and input schemas. Check the selected interpreter and the installed wheel before editing the catalog.
- **Unknown command** — compare the operation's wire name to `AbletonMCP_Remote_Script/dispatch.py`. The user's installed copy may predate the checkout.
- **Unexpected result** — inspect both the public text and structured status. Inspect fake responses against the real handler. A valid transport reply can still describe an unsuccessful action.
- **Stale pool** — a reloaded script can leave sockets writable after the peer closes. Inspect the idle readability check in `transport/pool.py`. A private loopback TCP pair reproduces this more reliably than a Unix socket pair.
- **Timeout** — a queued callback can be cancelled before it starts. Already-running work can finish after the caller gives up. Retry transport delivery only when zero bytes were sent. A lost acknowledgement cannot prove that an edit failed.
- **Slow browser** — preserve the URI root ordering and search budget in `browser.py`. For `load_browser_item`, the URI traversal gets 15 seconds, the main-thread callback gets 30 seconds and the client waits up to 60 seconds. Max helper searches have a separate 7-second budget. Distinguish exhausted searches from missing items.

## Checks for the person operating Live

Check the selected control surface, the client executable path and whether the installed Remote Script is current. Only the user should deploy changes. Save the set first. Spell flags in full. `--force` replaces the installed copy. `--restart` separately requests a graceful restart after installation. Without that flag the user restarts Live manually. If a Max helper cannot be found, check both companion files in the [User Library](../../README.md#max-for-live-helpers).

The socket uses localhost on port 9877 by default. For WSL setups requiring a separate interface, set `ABLETON_MCP_WSL_HOST` to the Windows host's private WSL IPv4 address in both the Live and client environments. Only use a trusted, isolated interface. This command socket has no authentication. Invalid, wildcard and public addresses fall back to localhost. Never expose the port to a public network.

Share only sanitized error messages, versions and the smallest reproducible case. Keep set names, arguments, recordings, paths, logs and credentials local.
