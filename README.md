# cli-agent

A terminal chatbot that connects to any number of MCP servers. The chatbot is the harness — it talks to an LLM and gives that LLM access to whatever MCP tools you've registered. Ask "how tall is the Empire State Building?" and you get an answer. Ask "search my memories for X" with claude-recall connected and the LLM picks the right tool, calls it, and summarizes the result. Runs against Groq (default — free tier, no model download) or Ollama (local/offline).

[claude-recall](https://github.com/GeneArnold/claude-recall) is used throughout this README as the concrete example, but the harness has no special knowledge of it. Any MCP server — `filesystem`, `git`, `time`, `everything`, your own — drops in the same way.

## Three layers

```
chat layer    ──  type freely; LLM decides if/which tool to call across all servers
                  > how tall is the empire state building?
                  > search my memories for todo projects

route layer   ──  /<server>:<tool> [intent]  — pin one tool, LLM fills args from your text
                  > /claude-recall:search_memories find my todo projects

harness layer ──  /help · /mcp · /tools · /reset · /clear · /exit
```

The route layer is a routing hint, not a CLI to the tool. You're telling the LLM "use this specific tool for this turn" — it still parses your intent into arguments. This matters at scale: with 20 connected servers, asking the LLM to scan every tool every turn is slow and noisy. Pinning collapses the search space to one tool.

## Features

- Two-stage slash autocomplete — type `/` for commands + servers; type `/<server>:` to pivot into that server's tools
- `/mcp` lists configured servers + tool counts
- Bottom toolbar always shows backend, model, and connected-server count
- Tool calls rendered in panels with syntax-highlighted JSON args
- Assistant replies rendered as Markdown (tables, code, lists look right)
- Rolling history (last 5 turns) so follow-ups have context
- Pluggable LLM backend (Ollama / Groq / extend)
- Multi-server support with `<server>__<tool>` namespacing internally — no tool-name collisions ever

## Install

```bash
cd ~/WorkSpace/cli-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

### Launch from anywhere as `cli-agent`

The `pip install -e .` step creates a `cli-agent` executable inside `.venv/bin/`. That binary already has an absolute-path shebang to the venv's Python, so it works without sourcing the venv — you just need it on your `$PATH`. Symlink it into a directory that's already on your path:

```bash
ln -sf "$PWD/.venv/bin/cli-agent" ~/.local/bin/cli-agent
```

After that, `cli-agent` runs from any directory. No `cd`, no `source`. If `~/.local/bin` isn't on your `$PATH`, point the symlink at `/opt/homebrew/bin` (Apple Silicon) or `/usr/local/bin` (Intel) instead — both are typically writable and in `$PATH`.

## Configure

```bash
mkdir -p ~/.config/cli-agent
cp config.example.json ~/.config/cli-agent/config.json
$EDITOR ~/.config/cli-agent/config.json
```

The `mcpServers` block uses the same shape as Claude Desktop's config — paste an existing entry directly. The default config wires up claude-recall and points the LLM at Groq.

### Adding more MCP servers

Add as many entries as you want under `mcpServers`. They'll all start up in parallel, and their tools are surfaced to the model with `<server>__<tool>` namespacing internally, so two servers exposing a similarly-named tool will never collide. The default config wires up `claude-recall` (local memory) and `tavily-mcp` (web search):

```jsonc
"mcpServers": {
  "memory": {
    "command": "/Users/you/.pyenv/versions/3.11.10/bin/python3",
    "args": ["-m", "claude_recall"],
    "env": {"PYTHONPATH": "/Users/you/WorkSpace/memory/memory-mcp"}
  },
  "tavily": {
    "command": "npx",
    "args": ["-y", "tavily-mcp@latest"],
    "env": {}
  }
}
```

The slash form is whatever you name the key. `memory` → `/memory:<tool>`, `tavily` → `/tavily:<tool>`. Rename the key to anything; the slash form follows.

#### Environment variables

Some MCP servers need API keys. Tavily reads `TAVILY_API_KEY`; if you add an OpenAI-backed server it'll need `OPENAI_API_KEY`; etc. Drop those into `.env` at the project root alongside `GROQ_API_KEY`:

```bash
GROQ_API_KEY=gsk_...
TAVILY_API_KEY=tvly-...
```

`.env` is gitignored and auto-loaded on startup. The chatbot passes the parent process's environment to each spawned MCP server, so any var in `.env` reaches the server that needs it. You don't have to also list it inside the server's `env: {}` block (that block is for server-specific overrides only).

#### Environment variables inside `args`

Some MCP servers want their secrets passed as command-line arguments rather than env vars (notably `mcp-remote`, which threads a Bearer token through `--header`). Drop a `${VAR_NAME}` placeholder anywhere in `command`, `args`, or `env` and it'll be substituted from the environment at startup. Example:

```jsonc
"atlan": {
  "command": "npx",
  "args": [
    "mcp-remote",
    "https://databricks.atlan.com/mcp/api-key",
    "--header",
    "Authorization: ${ATLAN_DATABRICKS_TOKEN}"
  ],
  "env": {}
}
```

Then put `ATLAN_DATABRICKS_TOKEN=...` in `.env`. The placeholder is expanded at config-load time, so the running server sees the real value but your config file stays free of secrets. If a referenced variable is unset, the literal `${VAR_NAME}` is left in place — the server will fail loudly on startup rather than silently mis-authenticating.

Run `/mcp` and `/tools` once the chat starts to see what's loaded.

### Personalize the prompt

The input prompt (`you> ` by default) is configurable. Add a `prompt` block to your config:

```json
"prompt": {
  "text": "genie 🧞 > ",
  "style": "bold ansicyan"
}
```

`text` accepts any string — names, emoji, decorative characters, anything. `style` accepts any prompt_toolkit color spec, e.g. `bold ansigreen`, `bold ansicyan`, `bold #ff7700`, `italic ansiyellow`.

### Backends

cli-agent supports four LLM backends. Pick the one whose `api_key_env` matches a key you've put in `.env`:

| Backend     | When to use it                                                  | Key env var          |
|-------------|-----------------------------------------------------------------|----------------------|
| `groq`      | Free tier, fast, decent tool-calling on `llama-3.3-70b`         | `GROQ_API_KEY`       |
| `anthropic` | Best tool-calling quality (Claude Opus 4.7 / Sonnet 4.6 / Haiku 4.5) | `ANTHROPIC_API_KEY`  |
| `openai`    | GPT-4o / GPT-5 — strong tool-calling, paid                      | `OPENAI_API_KEY`     |
| `ollama`    | Fully local, offline, privacy-sensitive workloads               | (none — local server)|

You can register multiple under `llm.models` in your config and cycle through them at runtime with `/model`. Example:

```jsonc
"models": [
  {"name": "groq-llama",    "backend": "groq",      "model": "llama-3.3-70b-versatile"},
  {"name": "claude-opus",   "backend": "anthropic", "model": "claude-opus-4-7"},
  {"name": "openai-gpt-4o", "backend": "openai",    "model": "gpt-4o"}
]
```

This is the demo path: same prompt, switch backends mid-session, watch tool-calling quality differ. `/model` (no args) advances to the next entry; `/model list` shows the table; `/model claude-opus` jumps to that specific entry.

### Groq (recommended starter)

Free tier, fast, reliable tool calling. Get a key at [console.groq.com](https://console.groq.com/), then put it in a `.env` at the project root:

```bash
echo 'GROQ_API_KEY=gsk_...' > .env
```

`.env` is gitignored and auto-loaded on startup — no `export` needed each session. Make sure `"backend": "groq"` is set in `config.json`.

### Ollama (local/offline)

Set `"backend": "ollama"` in `config.json` (or pass `--backend ollama` once). Then:

```bash
ollama pull qwen2.5:7b
ollama serve  # if not already running
```

## Run

```bash
cli-agent
```

Or without installing:

```bash
PYTHONPATH=src python3 -m cli_agent
```

## Slash menu

Type `/` and the menu opens with descriptions. Filtering happens as you type. Tab cycles, Enter selects.

### Harness commands

| Command          | Effect                                                |
|------------------|-------------------------------------------------------|
| `/help`          | Show this table inside the chat                       |
| `/mcp`           | List connected MCP servers + tool counts              |
| `/model`         | Cycle to the next configured LLM model                |
| `/model list`    | Show all registered models with the current marker    |
| `/model <name>`  | Switch to a specific model by name (or 1-based index) |
| `/tools`         | List MCP tools grouped by server                      |
| `/list_history`  | Show rolling conversation history                     |
| `/reset`         | Clear rolling conversation history                    |
| `/clear`         | Clear the screen (keeps history)                      |
| `/exit`          | Quit                                                  |

To add more, append to `BUILTINS` in `src/cli_agent/commands.py` — each command is a `SlashCommand(name, description, handler)`. The completer picks them up automatically.

### Server-scoped routing — `/<server>:<tool>`

The server name comes from your config's `mcpServers` keys. Rename the key, the slash form follows.

```
/claude-recall:search_memories find my todo projects
└────────────┘ └─────────────┘ └──────────────────┘
   server         tool                intent
```

How the autocomplete flows:

```
/                       →  built-in commands + servers (with trailing colon)
/cl                     →  /clear  /claude-recall:
/claude-recall:         →  search_memories, memory_stats, save_memory, ...
/claude-recall:sea      →  /claude-recall:search_memories
```

When you submit, the agent loop runs with the LLM constrained to that single tool. The LLM parses your intent, fills the arguments, dispatches the call, and summarizes the result. If you don't include intent text, the LLM uses recent conversation history to figure out what you meant.

## How it works

This section is the part most worth understanding if you're trying to reason about why the chatbot does what it does. There are three different "memories" in play and they don't see each other.

### Three layers of state

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  1. Terminal screen                                                          │
│     What you're looking at: tool-call panels, summaries, banners.            │
│     Visual only. Not state. Scrolls off, gone.                               │
├─────────────────────────────────────────────────────────────────────────────┤
│  2. Rolling history file  (~/.config/cli-agent/history.md)                   │
│     The last 5 user/assistant turns, persisted as markdown.                  │
│     This is what survives between turns and prompts.                         │
│     Tool calls + tool results are deliberately NOT in here.                  │
├─────────────────────────────────────────────────────────────────────────────┤
│  3. MCP server's own datastore  (e.g. ~/.claude-recall/memories.db)          │
│     The actual data — every memory record, every project, every byte.       │
│     The chatbot never holds it. It queries on demand.                        │
└─────────────────────────────────────────────────────────────────────────────┘
```

Mental model: **the chatbot is a thin pipe**. It reads a few KB of recent conversation, hands it to the LLM along with a tool catalog, and lets the LLM decide whether to fetch more data from an MCP server. Nothing is cached client-side. Nothing accumulates. The MCP server is always the source of truth.

### Anatomy of one turn

Every user message — typed plain or as a slash command — runs through this loop:

```
you type something
        │
        ▼
┌───────────────────────────────────────────────────────┐
│ build message list:                                    │
│   system prompt                                        │
│   + previous N user/assistant turns from history       │
│   + your new input                                     │
└───────────────────────────────────────────────────────┘
        │
        ▼
LLM ←─ messages + available tools (full list, OR pinned to one if /server:tool)
        │
        ▼
   tool_calls?  ─── yes ──▶  dispatch to MCP server  ──▶  result feeds back  ──┐
        │ no                                                                    │
        │                                                                       │
        ▼                                                                       │
   final text                                          ◀──────────────────────┘
        │
        ▼
┌───────────────────────────────────────────────────────┐
│ render to screen                                       │
│ append (your-input, final-text) to history            │
│ tool calls + tool results are NOT persisted           │
└───────────────────────────────────────────────────────┘
```

### Concrete walkthrough — `/memory:project_dashboard`

Let's trace exactly what happens for one slash command.

**Step 1 — you type:**
```
you> /memory:project_dashboard
```

**Step 2 — slash dispatch:**
- `_handle_slash` parses: `server=memory`, `tool=project_dashboard`, `intent=""` (empty)
- `_run_pinned_turn` synthesizes a directive since intent is empty:
  > *"Use the project_dashboard tool now. Use the conversation context to fill in any required arguments."*

**Step 3 — agent loop (with tool list pinned to just `project_dashboard`):**
```
LLM input  ──▶  system + last-5-history + synthesized directive
LLM output ──▶  tool_call: project_dashboard({})
hub.call   ──▶  MCP server returns ~30 KB of project records
LLM input  ──▶  ...messages... + tool result
LLM output ──▶  prose summary listing project names with one-liners
```

**Step 4 — render + persist:**
- The summary prints to your screen.
- History gets two new entries — and *only* these two:

```markdown
# user
/memory:project_dashboard
---
# assistant
You have 33 projects... Active: cli-agent, claude-recall, todo... Stale: ...
```

What's pointedly missing from history:
- ❌ The synthesized "Use the project_dashboard tool now..." directive
- ❌ The tool call (`project_dashboard({})`)
- ❌ The 30 KB tool result (every project's full content payload)

That's a deliberate design choice: tool noise doesn't roll forward. Otherwise the buffer fills up with multi-KB JSON dumps in two turns and the LLM's context starts to thrash.

### Now you ask a follow-up

```
you> what is this todo about?
```

This is plain chat, no slash. Falls into `_run_agent_turn` with the **full tool list** (no pinning carries over from the previous turn).

The LLM sees:

```
system    ──▶  "...ONLY call a tool when the user is clearly asking about
                their own data..."
user      ──▶  "/memory:project_dashboard"            (from history)
assistant ──▶  "You have 33 projects... Todo... ..."  (from history)
user      ──▶  "what is this todo about?"             (new)
+ tools   ──▶  all 10 claude-recall tools
```

How the LLM reasons:
1. *"this todo"* refers to something — context tells me it's a project from the previous summary.
2. The summary mentions "Todo" but doesn't have details.
3. Tool call is appropriate — the user is asking about their own project data.
4. Pick a tool. Reasonable choices: `search_memories({"query":"Todo"})`, `get_memory({"memory_name":"project_registration_todo"})`, or `list_memories({"project":"/.../todo"})`.

It picks one, fires it, summarizes the result. You get an answer.

### The catches

There are two real limits worth knowing.

**1. The summary is lossy.** The original tool call returned full project payloads with paths, tags, full notes. The LLM compressed them into prose. So if you ask:

```
you> what was the path of the Iceberg project?
```

…and the path wasn't in the previous summary, the LLM will most likely **call a tool again** to fetch it. That's correct — the data wasn't lost, it just wasn't carried in the summary. Slight latency cost, no functional cost.

**2. The buffer is 5 messages.** Configurable via `history.max_messages` in the config. Older turns fall off. If you ran `/memory:project_dashboard`, then chatted for four more turns about something else, then asked *"what was that todo about?"* — the original summary may have aged out. The LLM will still try (likely fall back to `search_memories({"query":"todo"})`), it just won't have the prior summary as a hint.

If you need a long context window for an investigation, do it in one connected sequence rather than spreading across many sessions.

### Steering: when to pin

You have three modes:

| Mode | Syntax | What happens |
|------|--------|--------------|
| Free chat | `find my todo projects` | LLM has all tools, picks one. Fastest typing, model-dependent quality. |
| Pinned tool | `/memory:search_memories find my todo projects` | LLM has *only* `search_memories`. Faster + smaller prompt + deterministic tool choice. |
| Pinned, no intent | `/memory:project_dashboard` | LLM is told to fire that tool now using conversation context for args. |

Use pinning when:
- You know exactly which tool you want (don't make the model guess).
- You have many MCP servers connected and want to keep the prompt small.
- You're debugging and want to bypass tool-selection variability.

Use free chat when:
- You want the LLM to figure it out from intent.
- You're not sure which tool fits.
- You're mixing tool questions with general questions in one conversation.

### What actually goes over the wire

For one general-knowledge question (`how tall is the empire state building`), the LLM call looks like:

- **Prompt size:** ~system prompt + 0–10 history lines + your question + 10 tool schemas = a few KB.
- **Tool call?** No, model answers from training data.
- **MCP traffic:** zero.
- **Persistence:** your question and the answer go into history.

For one MCP-routed question (`/memory:search_memories find my todo projects`):

- **Prompt size:** ~system + 0–10 history lines + intent + **1 tool schema** = much smaller.
- **Tool call?** Yes — `search_memories({"query":"todo projects"})`.
- **MCP traffic:** one stdio request to claude-recall, one response.
- **Persistence:** the slash form goes in as the user line, the LLM's summary goes in as the assistant line. Tool I/O does not.

History is a rolling buffer of the last N user/assistant messages persisted as markdown at `~/.config/cli-agent/history.md`. Tool calls and tool results are not persisted — only the user-facing turns. Use `/reset` to clear it without restarting.

---

## How the LLM and tools actually talk

> **Read this if** you want to understand exactly what the LLM sees, what cli-agent does for it, and where each decision is made. This is the deepest dive in the doc — written so each subsection can be lifted into a slide.

### One-line thesis

**cli-agent is a postman, not a brain.** It does not invoke MCP tools directly. It does not reason about your prompt. It builds a payload, hands it to the LLM, and dispatches whatever tool calls the LLM emits. Slash commands, autocomplete, pinning — every UI affordance — is *prompt-shaping*, not *function-calling*.

If you remember nothing else: **the LLM is the brain. The chatbot is the body.**

### How the LLM learns about your tools

Tools are not built into the LLM. They are not part of its training. They are attached fresh on every turn, from your config:

```
config.json
  └─ mcpServers
        │
        ▼  (one stdio subprocess per entry, on cli-agent startup)
        │
   each MCP server returns its catalog over the MCP protocol:
       - tool name
       - tool description
       - JSON schema for arguments
        │
        ▼
   cli-agent stores them as ToolRef objects, namespaced
   internally as <server>__<tool> to prevent collisions
        │
        ▼  (every chat turn)
        │
   schemas are forwarded VERBATIM to the LLM via the
   `tools=` parameter of the chat completion call
```

Three consequences worth internalizing:

- **The LLM has zero prior knowledge of your specific tools.** It learns them anew, every single turn, from the schemas the chatbot includes in the request.
- **The chatbot has zero understanding of what any tool does.** Same dispatch path runs for `search_memories`, `tavily_search`, `search_assets_tool`, and any future MCP tool we haven't seen. It treats them as opaque names with opaque schemas.
- **Tool descriptions are load-bearing.** The LLM picks tools by reading the description text written by the MCP server author. A vague description = bad picks.

### What gets sent to the LLM, exactly

For one user turn, here's the literal payload shape over the wire to the LLM API.

#### Case A — free chat (no slash)

You type:
```
search my memories for todo projects
```

The chatbot builds and sends:
```python
messages = [
    {"role": "system",    "content": "<your system prompt>"},
    # rolling history (last 5 user/assistant turns, if any)
    {"role": "user",      "content": "search my memories for todo projects"},
]
tools = [<all N tool schemas across all connected servers>]
```

The LLM has the full menu. It scans every tool's description, decides which is relevant (or that none is), and emits a `tool_call` (or just final text).

#### Case B — slash-pinned

You type:
```
/atlan:search_assets_tool looking for accounts from databricks
```

The chatbot's slash dispatcher does the following, **before any LLM call**:

1. Splits on the first space:
   - `name = "atlan:search_assets_tool"`
   - `intent = "looking for accounts from databricks"`
2. Splits the name on `:`:
   - `server = "atlan"`
   - `tool = "search_assets_tool"`
3. Resolves a `ToolRef` from the hub for this `server`/`tool` pair.
4. Calls `_run_pinned_turn(intent, tool, ctx)`.

`_run_pinned_turn` builds and sends:
```python
messages = [
    {"role": "system",    "content": "<your system prompt>"},
    # rolling history (last 5 user/assistant turns)
    {"role": "user",      "content": "looking for accounts from databricks"},
    # ↑ JUST the intent. The "/atlan:search_assets_tool" prefix never
    #   reaches the LLM — it's a parsing convention for the local
    #   dispatcher, not part of the prompt.
]
tools = [<single schema: search_assets_tool>]
```

Two effects only — both purely shape changes to the request payload:
- **`user.content`** = your intent text. Slash prefix is parsed off and discarded.
- **`tools`** = filtered to one entry. The LLM cannot pick anything else this turn.

The LLM still has to decide whether to call the (single available) tool, and with what args. Pinning runs nothing. It only narrows the menu.

### The agent loop within a single turn

Once the payload is built, the chatbot loops with the LLM until either the LLM produces a final text answer or a safety cap (`MAX_TOOL_TURNS = 8`) is reached.

```
   send (messages, tools) to LLM
            │
            ▼
   LLM responds:
   ┌─────────┴────────────┐
   │                      │
   ▼                      ▼
   final text        tool_calls
 (loop ends)               │
                           ▼
            cli-agent dispatches each call to
            the namespaced server's stdio session
                           │
                           ▼
             receive a JSON content blob back
                           │
                           ▼
             append to messages:
                - assistant turn carrying tool_calls
                - tool turn carrying result content
                           │
                           ▼
                      loop back ↑
```

Persisted to your `history.md` once the loop ends:
- Your raw input (with the slash prefix kept, so future turns recognize what you asked).
- The final assistant text.

NOT persisted:
- The synthesized intent text (when you used a slash).
- Any `tool_call` objects.
- Any tool results.

This is why a follow-up like *"why didn't you find this earlier?"* cannot truthfully introspect on the prior search's failures — the tool-call JSON and the tool results were never stored. The LLM only sees the prior summary, not the four malformed attempts that produced it.

### Worked example: why the Atlan account search failed

This is the most useful concrete case for understanding the loop. You ran:

```
/atlan:search_assets_tool looking for an asset about accounts that comes from the databricks connector
```

What the LLM literally received:

```python
messages = [
    {"role": "system",  "content": "<system prompt>"},
    # ...rolling history...
    {"role": "user",    "content": "looking for an asset about accounts that comes from the databricks connector"},
]
tools = [search_assets_tool_schema]   # pinned to one
```

The LLM made four attempts in the loop, all returning empty:

| # | Args the LLM emitted | Outcome |
|---|----------------------|---------|
| 1 | `{ "connectorName": "databricks", ... }` | Schema rejected `connectorName` (not a valid arg name) |
| 2 | `{ "connection_qualified_name": "default/databricks/123", ... }` | Empty result — `123` was a hallucination |
| 3 | repeat of #1 | Same rejection |
| 4 | repeat of #2 | Same empty result |

After four strikes, the LLM gave up and replied: *"no asset about accounts from the Databricks connector was found."*

But the asset existed. Its real qualified name was `default/databricks/1774299282/...`. That `1774299282` is the actual connection's identifier — the LLM had no way to invent it without first calling `resolve_metadata_tool` or doing a fuzzy lookup via `semantic_search_tool`. **Pinning had locked the LLM into one tool**, so it couldn't chain to a discovery tool first. It guessed instead.

Two distinct things went wrong:

1. **You pinned the BACKUP tool.** `search_assets_tool`'s own description says: *"BACKUP search tool — only use when the primary search tools..."* The PREFERRED tool is `semantic_search_tool`. The pin forced the worse-suited tool. The LLM had no choice.
2. **The LLM hallucinated the connection identifier.** Without access to a discovery tool (because of the pin), it had to make up plausible-looking values. They didn't match reality.

What would have worked:

- **No slash:** `looking for an asset about accounts from databricks` — the LLM has all 30 atlan tools, reads `semantic_search_tool`'s description ("PREFERRED... use this FIRST..."), picks it, fuzzy-matches "accounts" against the catalog, finds the real qualified name in the result.
- **Pin the right tool:** `/atlan:semantic_search_tool looking for accounts from databricks` — same outcome, just deterministic about tool selection.
- **Multi-step:** ask first to discover real connections (`/atlan:resolve_metadata_tool list databricks connections`), then search by the real ID. Slower but fully controlled.

### The three-way decision: free chat, soft hint, hard pin

There's a useful middle ground between "no slash, all 45 tools open" and "hard pin, exactly one tool." You can scope the LLM's effective menu by mentioning the server in **natural language** without using the slash at all.

| Approach | Syntax | Tool pool the LLM sees | LLM agency | Recovery from a bad first pick |
|---|---|---|---|---|
| **Free chat** | `find me X` | All N tools | Full freedom | Yes — can pick from anywhere |
| **Soft hint** | `using <server>, find me X` | All N tools (LLM self-scopes from your wording) | Constrained by user wording | Yes — can chain within scoped server |
| **Hard pin** | `/<server>:<tool> X` | 1 tool only | None | None — locked in |

How the soft-hint mechanism actually works: the LLM reads your user message ("using claude-recall, ...") and the tool catalog (all 45 schemas). Tool names are namespaced as `<server>__<tool>`, so 10 of the 45 names start with `claude-recall__`. The LLM matches your wording to those prefixes and effectively narrows itself to that subset. Then it picks within those 10 based on each tool's description matching your intent.

**This is purely a property of how the LLM reads its inputs — it's not enforced by code.** The chatbot doesn't filter the tool list when you write "using claude-recall." It just sends all 45 schemas + your full text. The LLM does the scoping itself, by reading.

The same trick works with semantic descriptors instead of explicit server names — the LLM is matching against tool *descriptions* and *names*, both of which are full of relevant words:

| What you write | What the LLM does |
|---|---|
| `using claude-recall, get details on X` | Scopes to claude-recall — explicit server name match |
| `from my memories, look up X` | Same — "memories" matches the tool descriptions for that server |
| `search the web for X` | Scopes to tavily — "web" + "search" match its tool descriptions |
| `find me an asset about X` | Scopes to atlan — "asset" appears in atlan tool descriptions |
| `look up the memory named X` | claude-recall:get_memory specifically — "memory" + "named" maps to its description |

So you don't have to memorize server names. You can describe your intent by what you're looking for; the LLM reads the tool descriptions and matches.

**Practical guidance:**

- Default to **soft hint** for daily work. Cheap, flexible, and the LLM can chain within the scoped server (e.g. `search_memories` → `get_memory` if needed).
- Use **hard pin** when you want determinism, when you're debugging tool selection, or when you've confirmed exactly which tool fits.
- Use **free chat** for genuine discovery questions where you don't know which area applies, or for plain conversation that doesn't need tools at all.

**Pinning narrows the LLM's options. It does not improve quality.** If you pin a tool that doesn't fit, the LLM is stuck.

### Where tool descriptions come from — and why they matter

The LLM's tool selection is only as good as the descriptions it reads. Here's the chain:

```
MCP server author writes the tool description and arg schema
         │
         ▼
The MCP server exposes them via the protocol
         │
         ▼  (cli-agent calls list_tools() at startup)
         │
The chatbot stores them as ToolRef objects, namespaced
         │
         ▼  (every chat turn, verbatim)
         │
The LLM receives them in the `tools=` parameter of the
chat completion call, and reads them to pick + fill args
```

**Every word the LLM uses to decide originates from the MCP server**, not from cli-agent. The chatbot has no opinion on what any tool does. It just forwards.

Concrete examples of how description quality affects behavior:

**Good — Atlan's `semantic_search_tool`:**
> *"PREFERRED search tool — use this FIRST for any discovery or lookup query. Handles..."*

That `PREFERRED` and `use this FIRST` is an explicit instruction to the LLM. Without that text, the LLM might pick `search_assets_tool` or another sibling. With it, the LLM consistently picks the right one without you having to pin.

**Less good — Atlan's `search_assets_tool`:**
> *"BACKUP search tool — only use when the primary search tools..."*

Note that the *author solved the disambiguation* by labeling the relationship between the two tools in plain English. The LLM reads both descriptions and picks accordingly. This is excellent prompt engineering at the MCP-server side.

**Argument schemas matter too.** Each parameter can include its own `description` field. A tool whose `query` parameter says *"natural language search query, e.g. 'tables in finance'"* is much easier for the LLM to fill correctly than one that just says `query: string`.

### What you can and cannot influence

| Type of MCP server | What you control |
|---|---|
| **Servers you wrote** (e.g. claude-recall) | Everything — names, descriptions, arg schemas, parameter docs. Iterate on these to make the LLM's life easier. |
| **Third-party servers** (e.g. tavily, atlan) | Nothing about the descriptions themselves. Your only lever is your own prompts — soft hints to nudge selection, pinning to force it. |

**For your own servers, treat tool descriptions as prompt engineering surfaces.** A few minutes of clarity in the description saves the LLM from repeated wrong picks across many user turns. The PREFERRED/BACKUP labeling Atlan uses is a great pattern to copy.

**For third-party servers**, accept the descriptions you get and compensate with soft hints when the LLM picks wrong. If a server's descriptions are systematically bad, that's a signal to either work around it (hint heavily) or look for a better-quality server.

### Slide-friendly summary

For extracting into bullets:

- The LLM doesn't know about your tools until cli-agent attaches them per turn.
- Slash commands change the prompt shape — the user message text and the tool list. Nothing else.
- The slash NEVER calls a tool directly. The LLM emits tool calls; cli-agent dispatches them.
- **Three ways to scope the LLM's tool menu:** free chat (all open), soft hint via natural language (LLM self-scopes), hard pin via slash (one tool only).
- Soft hints (`"using <server>, ..."` or descriptive verbs) are usually the best of both worlds: scope without lock-in, allows chaining.
- Pinning is determinism, not quality. Wrong pin = stuck LLM.
- Tool descriptions come from the MCP server, not from cli-agent. Description quality directly drives LLM tool-selection quality.
- For your own MCP servers, iterating on tool descriptions is high-leverage prompt engineering.
- For third-party MCP servers, you can't change descriptions — compensate with prompt hints.
- Tool calls and results don't persist to history — only your input and the final assistant text.

---

## Multi-backend support and the `/model` command

> **Read this if** you want the cleanest demonstration of the "harness is dumb, LLM is the brain" thesis. Same prompts. Same MCP tools. Same code path. Different LLMs. Dramatically different results.

### Why this exists

While testing the chatbot against claude-recall, the same simple question — *"what does Gene like to eat?"* — repeatedly fumbled on Llama-on-Groq while working cleanly on bigger models. That gap is where the architectural punchline lands: cli-agent's job is plumbing, and plumbing can't fix model-quality issues. To prove it, the chatbot grew support for four backends and a `/model` command that swaps between them mid-session.

### Available backends

| Backend     | When to use it                                                          | Key env var          |
|-------------|-------------------------------------------------------------------------|----------------------|
| `groq`      | Free tier, fast, decent tool-calling on `llama-3.3-70b`                 | `GROQ_API_KEY`       |
| `anthropic` | Best tool-calling quality (Claude Opus 4.7 / Sonnet 4.6 / Haiku 4.5)    | `ANTHROPIC_API_KEY`  |
| `openai`    | GPT-4o / GPT-5 — strong tool-calling, paid                              | `OPENAI_API_KEY`     |
| `ollama`    | Fully local, offline, privacy-sensitive workloads                       | (none — local server)|

Each backend lives in `src/cli_agent/llm.py` as a class with a `chat(messages, tools)` method. The agent loop in `app.py` doesn't know or care which one is active — it calls `chat()`, gets back a unified `LLMResponse(text, tool_calls)`, and dispatches.

Internally, GroqBackend and OpenAIBackend share an `_OpenAICompatibleBackend` base (both use the OpenAI Python SDK with different `base_url`s); AnthropicBackend is a separate implementation because the wire format differs (system as a kwarg, `tool_use` content blocks, JSON Schema directly under `input_schema`). The harness sees neither distinction.

### Registering a model cycle list

Add an `llm.models` block to your config — each entry is a (name, backend, model) triple. The `name` is what you'll see in `/model list` and what you'll type to switch:

```jsonc
"llm": {
  "backend": "groq",                   // initial backend at first-ever launch
  "groq":      { ... },
  "anthropic": { "api_key_env": "ANTHROPIC_API_KEY", "model": "claude-opus-4-7" },
  "openai":    { "api_key_env": "OPENAI_API_KEY",    "model": "gpt-4o" },
  "models": [
    {"name": "groq-llama",    "backend": "groq",      "model": "llama-3.3-70b-versatile"},
    {"name": "claude-haiku",  "backend": "anthropic", "model": "claude-haiku-4-5"},
    {"name": "claude-sonnet", "backend": "anthropic", "model": "claude-sonnet-4-6"},
    {"name": "claude-opus",   "backend": "anthropic", "model": "claude-opus-4-7"},
    {"name": "openai-gpt-4o", "backend": "openai",    "model": "gpt-4o"},
    {"name": "qwen-local",    "backend": "ollama",    "model": "qwen2.5:7b"}
  ]
}
```

The list can mix backends freely — adding a new entry doesn't require code changes, just config.

### How `/model` behaves

`/model` shows up two ways in the slash menu — same pattern as MCP servers (`/server` direct vs `/server:` drill-in):

| Form                   | Effect                                                                  |
|------------------------|-------------------------------------------------------------------------|
| `/model`               | Cycle to the next entry (wraps at the end)                              |
| `/model list`          | Render the table with `→` next to the active row                        |
| `/model <name>`        | Switch to the entry whose `name` matches                                |
| `/model <n>`           | Switch by 1-based index                                                 |
| `/model:`              | **Drill in** — menu of every registered model, pick one to switch       |
| `/model:<name>`        | Direct switch by name (same as `/model <name>`, slash-syntax)           |

The drill-in is the discoverable path: type `/m`, you see both `/model` and `/model:` in the menu. Hit Enter on `/model:` and the next-stage menu opens with each registered model as its own row. Pick one, hit Enter, switched.

Switches are immediate — the bottom toolbar updates to show the new backend/model, and the next message uses the new LLM. Conversation history, MCP servers, and tool list all carry across the swap unchanged.

The drill-in mechanism is generic, not `/model`-specific. Any built-in command can declare a `subcompletions` provider in `commands.py` and immediately get the same UI: a `/<cmd>:` entry in the main menu, a sub-menu of options when selected, and dispatch routing of `/<cmd>:<option>` to the same handler. No special-casing in the completer or dispatcher.

### Selection persists across sessions

When you `/model` to pick a model, the choice is written to `~/.config/cli-agent/state.json`:

```json
{
  "last_model": "claude-opus"
}
```

On the next launch, cli-agent reads that file and reopens on the same model. Resolution precedence:

1. **`--backend` CLI flag** — if you pass `cli-agent --backend ollama`, that wins for this session and doesn't overwrite the persisted choice.
2. **`state.json` `last_model`** — if it matches a registered `models` entry, use it.
3. **`cfg.llm.backend` default** — if neither of the above applies (or `last_model` no longer exists in config), fall back to the config's `backend` field.

`state.json` is harness-managed — never edit it by hand. Delete the file if you want to reset to the config default.

### Case study: "what does Gene like to eat?"

This is the most pedagogically clean failure I caught while building, and a great slide.

A simple memory exists in claude-recall: a single record named `gene_likes_pizza` with the content `"Gene likes pizza."` Asking the chatbot to retrieve it should require nothing fancy — fuzzy-match the user's intent against the memory, return the answer.

**On Groq's `llama-3.3-70b-versatile`:**

```
genie 🧞 > what does Gene like to eat?
  → claude-recall__get_memory({"memory_name": "Gene likes to eat"})
  result: {"status":"not_found"}
assistant
Gene's food preferences are not stored in the memory.
```

Three things went wrong, all on the model side:

1. **Wrong tool picked.** The model chose `get_memory` (exact-match by ID or name) over `search_memories` (fuzzy search). For an open-ended question, fuzzy is the right tool.
2. **Hallucinated argument.** The actual memory name is `gene_likes_pizza`. The model invented `"Gene likes to eat"` as the name and got `not_found`.
3. **Gave up at first failure.** A smarter model would have seen `not_found`, realized "exact-match failed, try fuzzy," and called `search_memories`. Llama didn't make that connection.

A follow-up turn (`"using claude-recall, what memories do you have on Gene?"`) didn't even get a tool call out — Llama emitted malformed tool-call syntax (`<function=name(args)</function>` instead of the structured form Groq's parser expects), the retry layer caught one flake but the second attempt failed identically, and we surfaced an error.

**Same prompt on Anthropic's `claude-opus-4-7`:**

```
genie 🧞 > what does Gene like to eat?
  → claude-recall__search_memories({"query": "Gene food preferences likes to eat"})
  result: {"status":"ok", "count":10, "memories":[{"name":"gene_likes_pizza", ...}]}
assistant
Gene likes **pizza**. 🍕
```

One tool call. Right tool. Clean argument. Right answer.

**Same prompt on OpenAI's `gpt-4o`:**

```
genie 🧞 > using claude-recall, what food does Gene like?
  → claude-recall__search_memories({"query": "food Gene likes"})
assistant
Gene likes pizza.
```

Same shape. Different SDK. Same result.

**The architectural takeaway:** every line of cli-agent's code was identical across the three runs above. The MCP server (`claude-recall`) was identical. The tool list it returned was identical. The user's prompt was identical. The only thing that changed was which class implemented `chat()` — and that's enough to flip the experience from "tool flakes and gives up" to "answer in a single round-trip."

Pinning, hinting, and clever prompt engineering can compensate for a weaker LLM up to a point. Past that point the only real fix is a smarter model. cli-agent makes that swap a one-keystroke operation:

```
genie 🧞 > /model           # cycle to the next configured model
genie 🧞 > /model list      # see all registered options
genie 🧞 > /model claude-opus  # jump directly
```

### Demo path for a presentation

If you're showing this live, the cleanest sequence:

1. **Start on `groq-llama`** (or whatever the cheapest configured option is).
2. Ask: *"what does Gene like to eat?"* — model fumbles or flakes.
3. Run `/model claude-opus`.
4. Ask the same question again — clean answer in one round-trip.
5. Run `/model openai-gpt-4o`.
6. Ask once more — same clean answer.

The architecture under the hood is unchanged across all three steps. Only the LLM changes. That's the slide.

---

## Backend journey — what we tried and what stuck

The original goal was a fully local chatbot using Ollama with a small model. We ended up defaulting to Groq. Here's why.

### Attempt 1: `llama3.2:3b` on Ollama

**What we tried:** smallest tool-capable model already on the machine, just to verify the agent loop end-to-end.

**Result:** the loop worked — model picked tools, errors flowed back, recovery happened. But the model was sloppy with arguments. When asked "how many memories do I have?" it correctly chose `memory_stats` but then passed `{"limit": null, "project": null, "memory_type": null}` even though `memory_stats` takes no arguments. claude-recall returned a Pydantic validation error, the model recovered gracefully, but it shouldn't have failed in the first place. 3B-class models are flaky at argument shapes.

**Verdict:** functional, not reliable enough.

### Attempt 2: `gpt-oss:20b` on Ollama

**What we tried:** the most capable tool-tuned model already on the machine.

**Result:** Ollama returned an HTTP 500 with a chat-template error: `template: :108:130: executing "" at <index $prop.Type 0>: error calling index: reflect: slice index out of range`. The model's template can't render JSON Schema's `anyOf` pattern, which Pydantic emits for `Optional[X]` fields (`anyOf: [{type: X}, {type: null}]`). claude-recall has several optional params (`memory_type`, `project`), so every tool definition tripped this.

**What we changed:** wrote a schema simplifier in `llm.py` that flattens `anyOf: [{type: X}, {type: null}]` → `type: X` before sending to Ollama.

**Real blocker:** `gpt-oss:20b` is ~14 GB resident, ~12 GB VRAM. The machine couldn't comfortably run it alongside everything else. Even if the template issue were fixed, this model is too heavy for daily use.

**Verdict:** abandoned — wrong size class for this machine.

### Attempt 3: `qwen2.5:7b` on Ollama

**What we tried:** the originally specced model, ~5 GB. Pulled fresh.

**Result:** clean across the board. Three test turns:
- "What is 2+2?" → answered directly without spurious tool calls
- "How many memories do I have?" → called `memory_stats({})` with correct empty args, formatted result
- "Search for claude-recall" → called `search_memories({"query": "claude-recall", "limit": 10})` correctly, summarized

No flakes, no template errors, sensible argument handling.

**Verdict:** works well. Recommended for offline/local use.

### Attempt 4: Groq `llama-3.3-70b-versatile` (now the default)

**What we tried:** Groq's free tier with a 70B model — much bigger than anything that fits locally on this machine.

**First result:** two of three turns succeeded; the third failed with `tool call validation failed: parameters for tool memory__search_memories did not match schema: errors: '/project': expected string, but got null`. The schema simplifier built for Ollama (Attempt 2) was actively *breaking* Groq: by collapsing `Optional[str]` to plain `string`, we'd told Groq nulls weren't allowed — but the model was still emitting nulls for unset optional params.

**What we changed:** made the schema simplifier opt-in per backend. Ollama still gets simplified schemas (its templates need them); Groq gets the raw `anyOf` schemas straight from MCP, which is standard JSON Schema and validates correctly.

**Final result:** all three turns pass. Faster than local inference, no RAM pressure, more reliable tool selection.

**Verdict:** default. Groq's free tier is generous enough for personal use, the model is dramatically smarter at tool calling than anything ~7B, and there's no machine load.

### When to use which

- **Groq** — daily driver. Best tool calling, no local resource cost. Requires network + free-tier API key.
- **Ollama + `qwen2.5:7b`** — offline use, privacy-sensitive prompts, or to avoid sending memory contents to a third party. Reliable for simple queries; complex multi-step tool sequences may flake.
- **Ollama + bigger models** — only if your machine has the headroom. Watch for chat-template incompatibilities with non-trivial JSON schemas.

---

## Bugs found during the build

Cataloging these because they'll bite anyone building a similar tool.

### 1. Wrong Python interpreter spawning the MCP server

The first connection attempt failed with `ModuleNotFoundError: No module named 'fastmcp'`. The MCP server was being spawned with `python3` (resolved to the venv's interpreter), but `fastmcp` was only installed in `~/.pyenv/versions/3.11.10/`. **Fix:** point `command` at the absolute pyenv path in `config.json`. Same trick Claude Desktop uses for the same reason — GUI/spawned processes don't get pyenv shim resolution.

### 2. Tool-call argument format mismatch

Ollama's Pydantic `Message` model wants `tool_calls[*].function.arguments` as a **dict**. OpenAI/Groq spec wants it as a **JSON string**. Sending the wrong shape gets you a validation error at the first follow-up turn after a tool call. **Fix:** introduced a canonical internal message format with dict args, and each backend converts to its own wire format at send time (`_to_ollama_messages` / `_to_openai_messages` in `llm.py`).

### 3. Strict Ollama templates choke on `anyOf`

Pydantic emits `Optional[X]` as `anyOf: [{type: X}, {type: null}]`. Several Ollama model templates (`gpt-oss`, some Llama variants) assume each property has a flat `type` string and crash with reflect/index errors at chat-template render time. **Fix:** `_simplify_schema` collapses Optional types — applied only on the Ollama path.

### 4. The same simplifier breaks Groq

Once the schema is flattened to `type: string`, Groq's strict tool-call validator rejects nulls — but the model still emits them for unset optional params. **Fix:** schema simplification is opt-in via `simplify=True`; only Ollama passes it.

### 5. fastmcp banner spam in the terminal

claude-recall (via fastmcp) prints a startup banner to stderr. With stdio-transport MCP servers, that stderr passes through to the client terminal. **Fix:** redirect the spawned server's stderr to `/dev/null` via `stdio_client(params, errlog=...)`. Comment in `mcp_hub.py` notes how to remove it for debugging.

### 6. Loose `.txt` key in the project

A first iteration kept the Groq key in `GROQ-KEY.txt`. **Fix:** moved to `.env` (already gitignored), added `python-dotenv` auto-loading on startup, deleted the `.txt`. Original key worth rotating since it sat in plaintext.
