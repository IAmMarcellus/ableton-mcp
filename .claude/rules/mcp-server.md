---
paths:
  - "src/ableton_mcp/**/*.py"
  - "MCP_Server/**/*.py"
  - "tests/**/*.py"
---

# Server changes

Follow [AGENTS.md](../../AGENTS.md) and the [change recipes](../../docs/development/change-recipes.md).
Keep public metadata in `contracts/catalog.py` and behavior in `operations/`. Preserve one connection lease per operation. See [domain invariants](../../docs/development/domain-invariants.md) for units, indexing, errors and compatibility aliases.

Use `make test-contracts` and named offline tests. Never launch the server or run live diagnostics.
