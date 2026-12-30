# Architecture

Two Python runtimes share a JSON protocol. The client launches the installed server over stdio. Live loads a copy of `AbletonMCP_Remote_Script/` under the package name `AbletonMCP`. Either side can be updated independently, so keep the wire format compatible with installed copies.

## Trace a request

1. `cli/app.py` selects the command. Only `server` enters `server/app.py:main`. The server factory assembles FastMCP tools in `server/registration.py`. Shutdown closes the connection pool.
2. `contracts/catalog.py` combines the original v1 tools with the production actions. The separate `tool_contracts` discovery endpoint reports their schemas without requiring Live. `tools/bindings.py` joins each declared selector to an operation. Duplicate declarations and mismatched bindings fail on import. `track_creation` selects by `track_type`. Other tools select by `action`.
3. Adapters in `tools/` expose typed Python signatures to FastMCP. `tools/dispatch.py` validates selectors and indices, invokes the operation and formats failures. Offline actions need no connection. Host operations share one connection lease across their whole sequence, including capability checks.
4. `operations/` coordinates requests through `CommandClient`. `domain/` owns calculations and validation. `transport/` handles serialization, connections and timeouts.
5. In Live, `control_surface.py` owns lifecycle and client threads. `transport.py` reads one request at a time. `dispatch.COMMANDS` maps each type to its handler, thread policy and timeout. `scheduling.py` queues host work for the main thread. All Live object access, including reads, runs there.

For example, follow `track_management.set_pan` from `tools/track.py` through `operations/tracks.py` to `set_track_pan` in the Remote Script registry. `tests/integration/test_track_dispatch.py` exercises the same path with in-memory Live objects.

## Boundaries

Run `make architecture` to enforce dependency direction. CLI, server, adapters, operations and foundations are ordered layers. Contracts and operations remain independent, as do domain and transport. Keep all implementations out of the legacy `MCP_Server` package.

The Remote Script uses standard-library and host modules at runtime. Keep package imports relative so the installed directory can be renamed. Model host interfaces in `typings/live_host.pyi` and `typings/_Framework/`. Keep the stubs outside the installed script. `tests/unit/test_runtime_boundaries.py` checks runtime imports. The server and Remote Script never import one another. Tests may import both to check compatibility.

## Capabilities and safety

`runtime_info.status` reads the active script’s version, instance ID, request limit and effective wire permissions. The server intersects that report with selector dependencies and installed offline modules. Consumers can honor `blocked_actions` when filtering older selectors and use `available_actions` as positive evidence for newer features. Check the command permissions again at dispatch. Discovery is advisory and the set can change.

The Remote Script reads [local policy](debugging.md#local-safety-policy) for each command, including direct socket calls. The main thread verifies saved-set restrictions and target identities before edits. Supported guarded setters preflight all fields, group their writes into a Live undo step when available, and check values after a display tick. They attempt rollback on failure. A lost acknowledgement or incomplete rollback requires a fresh read.

The control surface accepts up to 64 pending tasks. Each display tick advances up to eight tasks. Deferred reads rotate through the queue. A deferred mutation keeps exclusive access until verification or cleanup finishes. Shutdown cancels pending tasks and closes client sockets without joining client threads on the Live thread.
