# Offline verification

From the checkout root, run `make setup` to sync the locked dev group into `.venv-dev`. Keep `.venv` available to the client. The Makefile uses POSIX paths.

| Target | What it checks |
| --- | --- |
| `make format-check lint` | Ruff formatting, imports, exceptions, complexity and other selected lint rules |
| `make typecheck` | Strict Pyrefly for the server, compatibility modules and embedded script |
| `make architecture` | Import Linter dependency direction and runtime independence |
| `make test-unit` | Conversions, fake Live objects, scheduling, CLI resources and protocol failures |
| `make test-contracts` | v1 catalog and schemas, selector coverage, wire calls and failure cleanup |
| `make test-integration` | Adapters through fake surfaces, legacy imports and private loopback TCP pairs |
| `make verify` | All of the above without rewriting files |

Run a focused test by name, for example `.venv-dev/bin/python -m pytest -q tests/unit/test_remote_dispatch.py`. Never invoke bare pytest. Test files live only in the three offline directories. `tests/conftest.py` removes the live opt-in during collection and blocks ordinary outbound connections and datagrams. Use `tests/helpers/operations.py` or a fake host. Only the staleness tests require test-owned loopback TCP listeners.

## Reproduce the CI matrix

```sh
UV_PYTHON=3.10 make setup DEV_ENV=.venv-dev310
make verify DEV_ENV=.venv-dev310
UV_PYTHON=3.13 make setup
make verify
```

CI also installs a wheel outside the checkout. This checks package discovery, legacy imports, the CLI entry point, Remote Script commands and all four Max files without invoking Live or starting stdio.

```sh
wheel_dir=$(mktemp -d)
uv build --wheel --out-dir "$wheel_dir"
uv run --no-project --isolated --with "$wheel_dir"/*.whl python -I scripts/check_wheel.py
```

## Manual diagnostics

`scripts/live/` contains opt-in scripts that may alter the open set. Only the user should run them, with a saved disposable set and `ABLETON_MCP_LIVE=1` set for that invocation. Never put this variable in project defaults, CI or an editor hook. `dev_sync.sh` only selects a diagnostic. It performs no installation or restart.
