# Change recipes

Choose the smallest path that owns the behavior. Paths below the server package are relative to `src/ableton_mcp/`.

## Fix an existing action

1. Locate its spec in `contracts/catalog.py` and its operation through `tools/bindings.py`.
2. Add a failing case to `tests/contracts/test_operations.py` or a focused test for that operation. Call the registered adapter with a fake connection. Assert the public result, exact wire arguments and command order.
3. Fix orchestration in `operations/` or pure calculations in `domain/`. Verify the fake reply matches the actual Remote Script handler. Use an in-memory integration test if the correction spans runtimes.
4. Run `make test-contracts` and `make verify`. A behavioral fix normally leaves the v1 snapshots unchanged.

## Review an approved public contract change

- Update the catalog metadata, including required alternatives, aliases and enums. Check the adapter signature in `tools/` and the `ACTIONS` map in `operations/`. For a new tool, also check the binding table and registration order.
- Compare discovery output and generated FastMCP input schemas against `tests/fixtures/`. Review every change with affected clients. Keep compatibility imports intact. Change the catalog schema version only for a coordinated change to the catalog shape.
- Avoid refreshing snapshots merely to make a failing test pass. Include a concrete example covering each affected selector.

## Change a Remote Script handler

1. Inspect the wire call and the matching `Command` in `AbletonMCP_Remote_Script/dispatch.py`. Keep every host read and mutation on the main thread and bound the operation within Live. Update the policy category in `safety.py` and the server dependencies in `tools/requirements.py`. A new host read must be listed explicitly.
2. Check `scheduling.py`, the client timeout and the separate settle policy in `transport/connection.py`. A main-thread operation does not automatically require a delay.
3. Exercise both the success and error envelopes. Test with a fake host, including refusal, timeout and a late callback when the scheduling policy changes. Check that `runtime_info` agrees with host policy for both direct and compound actions.
4. Tell the user which copy to update. The installed Remote Script requires a user-run reinstall and Live restart. Server-only edits require a client restart.
