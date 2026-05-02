# cli-agent — project rules for Claude

This file is for the AI assistant working on this codebase. Read before changing code.

## What this project is

cli-agent is a thin terminal chat harness. It hosts an LLM and connects to one or more MCP servers. The chatbot's job is to be a pipe — it routes user input to an LLM, dispatches tool calls the LLM emits to whichever MCP server owns them, and renders results.

## The cardinal rule: the harness is dumb on purpose

**The chatbot must not have any knowledge of specific MCP tools, servers, or their schemas.** MCP servers are black boxes. Tool selection, argument filling, and reasoning are the LLM's job. The harness does not do any of that.

This means:

### Don't introspect tool schemas to drive UX or behavior

❌ Never inspect `tool.input_schema` to:
- Decide what message to print to the user
- Branch behavior on whether a tool has required fields
- Validate or pre-fill arguments
- Render tool-specific UI

✅ Schemas are forwarded to the LLM verbatim (with the one existing exception of the Optional-flattening simplifier in `llm.py` for fragile Ollama templates). They are never read by the harness for any other purpose.

### Don't hardcode tool names, server names, or argument shapes

❌ Never write code that says "if the tool is named X" or "if the server is claude-recall" or "if the args contain `query`."

✅ Treat every tool the same. The same code path runs for `search_memories`, `tavily_search`, `fs_read_file`, and any future MCP tool we don't know about yet.

### Don't editorialize about what the LLM is about to do

❌ Don't print messages like "the model will infer X from history" or "this tool takes no required args, calling now." The harness can't truthfully predict what the LLM will do — those predictions become wrong as soon as a tool's schema or behavior changes.

✅ Print what *did* happen, after the fact: tool call panel showing the actual call, result, assistant reply. That's grounded in observable events, not assumptions.

### Don't add chatbot-side validation, retry, or fallback logic for tools

❌ Never wrap a specific tool call with bespoke handling, retries keyed on tool name, or tool-specific error recovery.

✅ One generic agent loop. One generic error path. One generic format-flake retry. If a particular tool misbehaves, that's a problem at the MCP server or the LLM, not in cli-agent.

## What the harness *does* legitimately know

These are the only categorical things the harness understands:

- **Servers exist and have names** (the keys in `mcpServers`).
- **Tools exist, belong to servers, and have a name + description + schema** — but the schema is opaque to us, only forwarded to the LLM.
- **Slash commands exist** — these are *harness-level* meta commands (`/help`, `/mcp`, `/tools`, `/list_history`, etc.). They're about cli-agent itself, not about any MCP tool. New built-in commands are fine.
- **The `/server:tool [intent]` form pins** the LLM's tool list to a single tool for that turn. That's a routing hint, not a CLI to the tool. The LLM still does all the parsing and arg-filling.

## Test discipline

When verifying behavior, never use the live config or live history file as the test target. The user's `~/.config/cli-agent/config.json` and `~/.config/cli-agent/history.md` are real state — don't write to them from a verification script. Use a `tempfile`-scoped path or stub the `History` writes.

If you want to verify what an MCP server actually returns, connect to it for real and inspect — don't fabricate stub schemas that "look right." Stub tests can lie convincingly; live tests can't.

## When you're tempted to add a feature

Before writing code that inspects, branches on, or describes the behavior of a specific MCP tool, stop and ask:
1. *Could this work for any future MCP server we haven't seen yet?* If no, don't add it.
2. *Is the LLM the right place for this logic?* Usually yes — let the LLM handle reasoning.
3. *Is this making the harness smarter, or thinner?* Aim for thinner.

If the answer to (1) is no, push the logic into the LLM (via the system prompt, or by giving the LLM clearer tool descriptions) — not into the harness.
