---
paths:
  - "AbletonMCP_Remote_Script/**"
---

# Live runtime

Follow [AGENTS.md](../../AGENTS.md) and the [Remote Script recipe](../../docs/development/change-recipes.md#change-a-remote-script-handler).
Use relative imports and only the standard library and Live APIs at runtime. Keep thread policy and timeout with the handler in `dispatch.COMMANDS`.

Bound traversals and waits inside Live. The caller cannot interrupt work once it starts. Preserve browser search budgets, cached URI eviction and main-thread scheduling. See [debugging](../../docs/development/debugging.md).

Verify offline with fake objects. Only the user may reinstall the script and restart Live.
