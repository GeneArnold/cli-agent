# cli-agent — Deferred UX tweaks

Small things that came up during development but don't block anything. Roughly ordered by perceived nuisance level. Each item should be approachable in 15-30 minutes.

---

## 1. `/model` cycles by accident

**Issue:** Typing `/model` and hitting Enter cycles to the next configured model. If you type `/model` thinking you'll see options first, you've already changed your active LLM. The current behavior is: bare `/model` = cycle.

**Why it's there:** Original request was for a quick "rotate through" gesture for live demos. Easy to demonstrate model differences mid-session without typing names.

**Options to consider:**
- Make `/model` (no args) print the current selection + a hint to use `/model:` for the picker. Cycle becomes `/model next` or `/model cycle`.
- Or keep cycle behavior but add a confirmation prompt when called with no args.
- Or accept the design — once users learn the menu shows `/model:`, they naturally drill in instead of typing bare `/model`.

**Affected files:** `src/cli_agent/commands.py` (the `_model` handler — change empty-arg branch).

---

## 2. `/model list` is awkward to type via the menu

**Issue:** When you accept `/model` from the slash menu, the completer also offers `/model:` (the drill-in) — and depending on what's highlighted, you can end up with `/model:` in the input. To run `/model list` you have to backspace the colon, then add ` list`. Doesn't flow.

**Why it happens:** Both `/model` and `/model:` are valid completions in stage 1. Tab/Enter accept whichever is highlighted, and the colon variant tends to win (it's longer and has more "weight").

**Options to consider:**
- Promote `list` to its own slash entry (`/models` or `/model_list`) so users don't have to compose it manually.
- Or treat `/model list` as a sub-completion: `/model:list` becomes a special meta-option in the drill-in menu alongside the model names. Reuses existing routing.
- Or just document the friction — `/model list` is still typeable, it's just clunky from the menu.

**Affected files:** `src/cli_agent/commands.py` (`_model_subcompletions` — could add a synthetic `list` entry).

---

## 3. Hint when user types `/<servername>` without colon

**Issue:** Typing `/claude-recall` (no colon, no command match) returns `unknown: /claude-recall. try /help`. The harness knows it matches a registered MCP server name — could suggest `did you mean /claude-recall:?` instead.

**Where it would go:** `_handle_slash` in `app.py`, just before the final "unknown" fallthrough. Check if `name` matches a server name and emit a "did you mean" line. Same logic could cover the built-in case (typing `/mode` → "did you mean /model?").

---

## 4. `reserve_space_for_menu=16` always reserves screen real estate

**Issue:** prompt_toolkit reserves 16 lines below the prompt for the completion menu **whether or not a menu is open**. The prompt always sits ~16 lines from the bottom of the terminal, even during plain typing.

**Tradeoff:** Larger reservation = more menu items visible at once when one is open (good for `/atlan:` with 30 tools). Smaller = more usable screen during normal typing.

**Options to consider:**
- Make this configurable from `config.json` (e.g., `prompt.menu_height`).
- Or detect terminal height and scale (e.g., `min(16, lines // 4)`).
- Or accept the design — terminals are tall enough that 16 reserved lines isn't a real loss.

**Affected files:** `src/cli_agent/app.py` (PromptSession kwargs).

---

## 5. Adaptive thinking on Anthropic backend

**Issue:** The Anthropic SDK skill recommends adaptive thinking by default for any non-trivial task. Currently `AnthropicBackend` doesn't enable it — explicit `thinking={"type": "adaptive"}` was skipped because preserving thinking blocks across multi-tool-call rounds within a single user turn requires holding the raw response content (which the canonical message format strips).

**Why it matters:** With adaptive thinking off, complex multi-step tool sequences may underperform what Opus 4.7 can actually deliver. Especially relevant for the Atlan-style "discover then narrow" workflows.

**To address:** Either (a) preserve raw response content per turn within `_run_agent_turn` for the Anthropic backend specifically, or (b) accept the limitation and document. Adding `thinking.display: "summarized"` could let us show thinking text in dim gray, which would be visually nice for demos but adds rendering complexity.

**Affected files:** `src/cli_agent/llm.py` (`AnthropicBackend.chat`), possibly `src/cli_agent/app.py` (turn loop).

---

## 6. Prompt caching is auto-cache only

**Issue:** Every Anthropic request includes `cache_control={"type":"ephemeral"}` at the top level (auto-caches the last cacheable block). Could squeeze more by placing breakpoints manually on system + tools separately.

**Why deferred:** Auto-cache is the cheap path and works for the common case. Fine-grained breakpoints help when you want to invalidate one without the other (e.g., system prompt changes but tool list stays stable). Not a real problem yet.

---

## 7. No automated tests

**Issue:** Verification has been by hand throughout. No `tests/` directory, no CI.

**To address:** Start with smoke tests that don't require live network — `_to_anthropic_messages` round-trips, schema simplifier behavior, slash-completer outputs against stub registries/hubs. Network-dependent tests (actual MCP connection, actual LLM calls) gated behind a flag.

---

## 8. `/about` — make it actually impressive

**Issue:** The current `/about` is a static Rich-paneled summary with the 🧞 emoji surrounded by sparkle dots. It's correct but bland — it looks like every other Rich-based CLI tool's about box. The genie theme deserves better.

**What "grand" might look like:**
- A real ASCII genie illustration (not a 5x5 sparkle frame around an emoji). Either handcrafted line-art or a pre-rendered image-to-ASCII conversion of a Disney-style lamp/genie via [ASCII Magic](#animation-libraries--not-yet-integrated). See `LIBRARIES.md` for converter options.
- An animated reveal — TerminalTextEffects' `decrypt` or `pour` effect on the title. Once-only animation gated by a flag in `state.json` so repeat invocations stay fast.
- Wisp/smoke animation rising from the lamp before the genie appears. Possible with TTE custom motion paths but requires real authoring.
- Color gradient on the banner via Rich-Pyfiglet — purple → cyan → teal sweep, evoking the smoke/magic aesthetic.

**Why deferred:** doing this *well* is a meaningful afternoon, not a 15-minute polish. Doing it badly produces ASCII spaghetti that's worse than the current restrained version. Wait until you have time and a clear visual direction.

**Affected files:** `src/cli_agent/commands.py` (`_about`), possibly `pyproject.toml` (add `terminaltexteffects` and/or `ascii-magic`).

---

## 9. Notes during build I haven't actioned

- Bottom toolbar showed `groq` on first launch even though `last_model` was already set (maybe — happened once, may have been pre-persistence). Worth re-verifying.
- The Esc keybinding has a ~100ms delay before firing because Esc is the prefix for meta-key sequences in prompt_toolkit. Documented as a caveat; nothing to fix on our side.
- `LICENSE` file doesn't exist. Add one if this ever ships beyond personal use.
