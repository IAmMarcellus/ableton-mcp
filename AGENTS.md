# Working on AbletonMCP

Start with [README.md](README.md) for setup and [architecture](docs/development/architecture.md) for the call path. Check `git status --short` first. Keep unrelated user changes intact.

## Protect the open set

- Never run bare `pytest`. Use the Make targets below or name individual offline test files.
- Never run the installer, `dev_sync.sh`, or anything under `scripts/live/`. Those are manual operations for the person controlling Live. Older installs can kill Live without saving.
- Never start the MCP server. The client owns stdio. Do not contact a live set for routine verification.
- Keep save hooks free of deployment actions. Keep credentials, captures, session content, client prompts, local paths and tool logs out of the repository.
- Ask before changing a public MCP contract, adding a production dependency, changing release or build configuration, or broadly altering generated audio.

## Work offline

Run `make setup` once and after changes to the lockfile. It uses `.venv-dev`. Leave the client's `.venv` alone.

| Task | Command |
| --- | --- |
| Run one test file | `.venv-dev/bin/python -m pytest -q tests/unit/test_transport.py` |
| Run a suite | `make test-unit`, `make test-contracts` or `make test-integration` |
| Sort imports and format | `make format` |
| Check without editing | `make format-check lint typecheck architecture` |
| Verify before handoff | `make verify` |

## Find the owner

| Concern | Start here |
| --- | --- |
| Public names, actions, descriptions, argument metadata | `src/ableton_mcp/contracts/catalog.py` |
| Python signatures and dispatch | `src/ableton_mcp/tools/` |
| Behavior and command sequences | `src/ableton_mcp/operations/` |
| Musical time, notes, indices and device conversions | `src/ableton_mcp/domain/` |
| JSON, timeouts, pooling and retries | `src/ableton_mcp/transport/` |
| Registration, lifecycle and CLI | `src/ableton_mcp/server/` and `src/ableton_mcp/cli/` |
| Live commands and main-thread policy | `AbletonMCP_Remote_Script/dispatch.py` and `commands/` |
| Old imports | `MCP_Server/` re-exports only |

## Review a change

1. Reproduce the problem in a named offline test. Read the [change recipes](docs/development/change-recipes.md) and [domain invariants](docs/development/domain-invariants.md) for the affected path.
2. Follow the [coding standards](docs/development/coding-standards.md). Preserve accepted aliases, input schemas, result shapes and the order of observable commands. Review any intentional difference.
3. Run the narrow test, then `make verify`. Check `git diff --check` and inspect the diff. See [testing](docs/development/testing.md) and [debugging](docs/development/debugging.md).
4. Report changes, checks and unverified host behavior separately. Explain whether the user needs a client restart or a Remote Script reinstall and Live restart.

Use `feat/…` or `fix/…` branches and lowercase imperative commit subjects. Keep generated packages, environments and caches out of commits. Publishing requires explicit authorization.
