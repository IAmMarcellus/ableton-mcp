# Coding standards

The executable rules live in [pyproject.toml](../../pyproject.toml), the [Remote Script Pyrefly settings](../../AbletonMCP_Remote_Script/pyrefly.toml) and [.editorconfig](../../.editorconfig).

## Format and structure

Use UTF-8, LF endings, a final newline, four spaces, double quotes and a 100-column formatting target. Run `make format` to sort imports and format code. Review the diff.

| Measure | Target | Review |
| --- | --- | --- |
| Function length | Up to 40 lines | Above 80 lines, check for mixed responsibilities |
| Module length | Up to 400 lines | Above 700 lines, look for separable domains |
| Nesting | Up to three levels | Prefer guard clauses for invalid inputs |
| Positional parameters | Up to three | Make similar-looking values keyword-only |
| McCabe complexity | Hard maximum of 10 | Ruff rejects higher scores |

Use snake_case for functions and modules, PascalCase for classes and UPPER_CASE for constants. Name units explicitly, for example `length_bars`, `length_beats`, `frequency_hz` and `gain_db`. Keep public signatures compatible. Give each module one responsibility and separate calculations from I/O.

## Types and imports

- Run `make typecheck`. Strict Pyrefly targets Python 3.10 for the server and compatibility packages, and 3.11 for Live's embedded interpreter.
- Use absolute imports in the server. The independently installed Remote Script uses relative imports. [Host stubs](../../typings/) are development-only. Keep references to stub-only modules inside `TYPE_CHECKING` blocks.
- Annotate inputs and returns. Use protocols for injected clients, typed dictionaries for public shapes and immutable values for validated data. Narrow dynamic inputs at the decoding or host boundary. Explain any targeted suppression.

## Failures and side effects

Catch specific exceptions. Preserve the original cause with `raise ... from exc` when translating errors. Reserve broad catches for isolation boundaries. Keep stdout exclusively for stdio traffic during a server session. Omit request bodies, replies and captures from logs.

Keep a connection checked out for the whole operation. Validate inputs before editing, use monotonic deadlines and release resources on failure. A lost response leaves the outcome uncertain. Test failure paths as well as successful calls.
