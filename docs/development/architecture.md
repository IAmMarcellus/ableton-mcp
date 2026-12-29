# Architecture

Two Python runtimes share a JSON protocol. The client launches the installed server over stdio. Live loads a copy of `AbletonMCP_Remote_Script/` under the package name `AbletonMCP`. Either side can be updated independently, so keep the wire format compatible with installed copies.

## Trace a request

1. `cli/app.py` selects the command. Only `server` enters `server/app.py:main`. The server factory assembles FastMCP tools in `server/registration.py`. Shutdown closes the connection pool.
2. `contracts/catalog.py` describes 20 tools with 108 v1 actions. The separate `tool_contracts` discovery endpoint brings the registered total to 21. `tools/bindings.py` joins each declared selector to an operation. Duplicate declarations and mismatched bindings fail on import. `track_creation` selects by `track_type`. Other tools select by `action`.
3. Adapters in `tools/` expose typed Python signatures to FastMCP. `tools/dispatch.py` validates selectors and indices, borrows one connection, invokes the operation and formats failures.
4. `operations/` coordinates requests through `CommandClient`. `domain/` owns calculations and validation. `transport/` handles serialization, connections and timeouts.
5. In Live, `control_surface.py` owns lifecycle and client threads. `transport.py` reads one request at a time. `dispatch.COMMANDS` maps each type to its handler, thread policy and timeout. `scheduling.py` gates main-thread work.

For example, follow `track_management.set_pan` from `tools/track.py` through `operations/tracks.py` to `set_track_pan` in the Remote Script registry. `tests/integration/test_track_dispatch.py` exercises the same path with in-memory Live objects.

## Boundaries

Run `make architecture` to enforce dependency direction. CLI, server, adapters, operations and foundations are ordered layers. Contracts and operations remain independent, as do domain and transport. Keep all implementations out of the legacy `MCP_Server` package.

The Remote Script uses standard-library and host modules at runtime. Keep package imports relative so the installed directory can be renamed. Model host interfaces in `typings/live_host.pyi` and `typings/_Framework/`. Keep the stubs outside the installed script. `tests/unit/test_runtime_boundaries.py` checks runtime imports. The server and Remote Script never import one another. Tests may import both to check compatibility.
