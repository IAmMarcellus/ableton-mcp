# Coding standards

The executable rules live in [pyproject.toml](../../pyproject.toml), the [Remote Script Pyrefly settings](../../AbletonMCP_Remote_Script/pyrefly.toml) and [.editorconfig](../../.editorconfig).

## Python

- Use four spaces, double quotes, LF endings, a final newline and a 100-column formatting target. Ruff sorts imports and formats code. Run `make format` and review the diff.
- Target Python 3.10 in the server. Use absolute imports. The installed Remote Script uses relative imports and conservative syntax for Live's embedded Python.
- Use snake_case for functions and modules, PascalCase for classes and UPPER_CASE for constants. Include units in names such as `start_bars`, `duration_beats` and `timeout_seconds`.
- Give each module one responsibility. Keep adapters thin. Extract a named helper when a function mixes parsing, I/O and calculation. Ruff limits McCabe complexity to 10.
- Type inputs and returns. Use protocols for injected clients, typed dictionaries for public shapes and small immutable values for validated data. Narrow external JSON and dynamic Live objects at the boundary.
- Run strict Pyrefly on both runtimes with `make typecheck`. Fix the type or narrow it. Explain the specific external constraint beside any targeted suppression.

## Failures and side effects

Use specific exceptions internally. Convert errors to the existing public result format at the adapter boundary. Keep stdout exclusively for stdio protocol traffic during a server session. Do not log entire requests, responses or captures.

Keep a connection checked out for the entire operation. Validate destructive inputs before editing, bound waits with monotonic deadlines, and release resources on failures. Preserve uncertainty after a lost reply. Add tests for failure paths as well as successful calls.
