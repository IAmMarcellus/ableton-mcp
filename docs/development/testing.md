# Offline verification

From the checkout root, run `make setup` to sync the locked dev group into `.venv-dev`. The default interpreter is Python 3.13.5 from `.python-version`. The Makefile uses POSIX paths. A guard rejects any `DEV_ENV` overlapping the client’s `.venv`, including symlink aliases. Use `UV_PYTHON` to override the version for a matrix run.

| Target | What it checks |
| --- | --- |
| `make format-check lint` | Ruff formatting, imports, exceptions, complexity and other selected lint rules |
| `make typecheck` | Strict Pyrefly for the server, compatibility modules and embedded script |
| `make architecture` | Import Linter dependency direction and runtime independence |
| `make test-unit` | Conversions, fake Live objects, scheduling, CLI resources and protocol failures |
| `make test-contracts` | v1 catalog and schemas, selector coverage, wire calls and failure cleanup |
| `make test-integration` | Adapters through fake surfaces, legacy imports and private loopback TCP pairs |
| `make verify` | All of the above without rewriting files |

Run a focused test by name, for example `.venv-dev/bin/python -m pytest -q tests/unit/test_remote_dispatch.py`. Never invoke bare pytest. During collection, `tests/conftest.py` removes the live opt-in and blocks outbound connections and datagrams. The staleness tests use ephemeral, test-owned loopback TCP listeners.

## Pick a fixture

- Use `tests/helpers/live.py` for songs, tracks, clips, devices and immediate scheduling. Simulate a delayed callback separately when testing timeouts.
- Use `FakeClient` in `tests/helpers/operations.py` to check exact command order and connection ownership. `tests/contracts/test_operations.py` invokes the registered adapters for the original selectors and three track types. The production examples and runtime permission cases cover the additions, including capability rejection before the first write. The two unsupported recording queries must fail before checkout.
- `tests/contracts/test_registration.py` compares the registered schemas and their order with `tests/fixtures/schemas_v1.json`. It inspects the factory without running stdio.
- `tests/unit/test_command_queue.py` drives the display queue from the test thread. `tests/unit/test_negotiation.py` checks legacy peers, permission refresh and replacement sockets. Use synthetic safety files for policy tests.
- `tests/unit/test_installer.py` exercises copying in temporary directories with a fake restart callback. Keep real installation and process management out of tests.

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
