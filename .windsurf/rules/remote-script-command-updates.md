---
trigger: glob
globs: **/AbletonMCP_Remote_Script/__init__.py
---

- When adding commands in `_process_command()`, make sure that any commands that modify Live's state are scheduled on the main thread in the `main_thread_task()` function