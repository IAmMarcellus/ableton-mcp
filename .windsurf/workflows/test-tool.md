---
description: Test and fix a MCP tool
---

1. Find the MCP tool that the user provides. If one isn't given, tell the user you need one and stop. If you can't find the tool, tell the user you can't find it, and stop.
2. Use the tools description (the text on the line underneath the tool's `def toolName():`), its name, and your own knowledge of the project to determine what the tool should do and how you expect it to interact with Ableton.
3. Use your connection to the MCP server to run the MCP tool.
4. If there are any error fix them and once you've fixed all the errors, stop and tell me so I can restart the server, then return to step 3. If there aren't any errors, continue to step 5.
5. Use the tool's response and the other `get_` tools to get Ableton's state and understand what the tool did and and how it interacted with Ableton. Compare the result to the expected result you created on step 2 to make sure that the tool is functioning correctly. If the tool isn't functioning correctly, fix the tool so that it functions correctly, and then go back to step 3 to start testing the changes. If the tool is functioning correctly, you're done.