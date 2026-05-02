from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.formatted_text import FormattedText
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.styles import Style
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.syntax import Syntax

from . import config as config_mod
from .commands import SlashRegistry, default_registry
from .config import Config, load_state
from .history import History
from .llm import LLMBackend, ToolCall, build_backend, build_backend_from_choice
from .mcp_hub import MCPHub, ToolRef


MAX_TOOL_TURNS = 8  # safety cap on consecutive tool calls per user message
TOOL_FORMAT_RETRIES = 1  # extra LLM attempts when the model malforms a tool call


def _is_tool_format_error(exc: Exception) -> bool:
    """Heuristic: detect Llama-on-Groq tool-format flakes.

    Some Llama-family models on Groq occasionally emit malformed tool-call
    syntax (e.g. `<function=name({...})</function>` instead of the proper
    structured form). Groq's parser then returns 400 with code
    `tool_use_failed`. Same input on retry usually succeeds — it's a
    sampling fluke, not a deterministic input problem.
    """
    msg = str(exc).lower()
    return "tool_use_failed" in msg or "failed to call a function" in msg


def _format_error(exc: Exception) -> str:
    """Trim a noisy backend exception to something readable.

    Backend SDKs (openai, ollama) embed JSON dicts in str(exc); we surface
    the inner 'message' if present, otherwise the first line.
    """
    msg = str(exc)
    # openai-style: "Error code: 400 - {'error': {'message': '...', ...}}"
    if "'message':" in msg:
        try:
            start = msg.index("'message':") + len("'message':")
            tail = msg[start:].lstrip()
            quote = tail[0]
            if quote in ("'", '"'):
                end = tail.index(quote, 1)
                return tail[1:end]
        except (ValueError, IndexError):
            pass
    return msg.splitlines()[0] if msg else type(exc).__name__


@dataclass
class AppContext:
    """Bundle of state that slash-command handlers need."""
    console: Console
    cfg: Config
    history: History
    hub: MCPHub
    llm: LLMBackend
    commands: SlashRegistry
    # Index into cfg.llm.models pointing at the currently-active choice.
    # -1 means "current LLM was built from cfg.llm.backend defaults, not from
    # the cycling list" — /model will start cycling from index 0 in that case.
    current_model_index: int = -1


# ---------- prompt_toolkit pieces ----------

def _prompt_keybindings() -> KeyBindings:
    """Custom prompt keybindings.

    Enter behavior is gated entirely on the colon character in the
    highlighted completion's text:

      * Ends with ':'    — stage-1 server pick. Accept it and re-trigger
                            completions so the server's tools appear.
      * Contains ':'     — stage-2 tool pick. Accept it and add a trailing
                            space, but do NOT submit. The user is expected
                            to type free-text intent for the LLM next.
      * No ':'           — built-in command (e.g. /help). Accept + submit.
      * No completion    — plain text. Submit normally.

    No server or tool names referenced anywhere — only the colon.

    Esc — close any open completion menu and clear the input line. Gives
    the user a one-keystroke "back out" when they've drilled into a menu
    they didn't want.
    """
    bindings = KeyBindings()

    @bindings.add("enter")
    def _(event) -> None:
        buf = event.current_buffer
        state = buf.complete_state
        completion = state.current_completion if state is not None else None

        if completion is not None:
            buf.apply_completion(completion)
            text = completion.text
            if text.endswith(":"):
                buf.start_completion(select_first=False)
                return
            if ":" in text:
                # Park the tool in the input; user types intent next.
                buf.insert_text(" ")
                return

        buf.validate_and_handle()

    @bindings.add("escape")
    def _(event) -> None:
        buf = event.current_buffer
        if buf.complete_state is not None:
            buf.cancel_completion()
        buf.text = ""

    return bindings


def _prompt_style(user_prompt_style: str) -> Style:
    """Build the prompt_toolkit Style from the user's config-supplied prompt
    style. The 'prompt' class is what wraps the input prefix (e.g. 'you> ');
    the bottom-toolbar style is fixed."""
    return Style.from_dict(
        {
            "prompt": user_prompt_style,
            "bottom-toolbar": "bg:#222222 #888888",
        }
    )


class SlashCompleter(Completer):
    """Two-stage completer:

    Stage 1 — pre-colon. Input is `/<partial>` with no colon yet. We suggest:
      * Built-in commands (`/help`, `/mcp`, `/tools`, ...).
      * Server names with a trailing colon (`/claude-recall:`) so the user
        can pivot into a server's namespace.

    Stage 2 — post-colon. Input is `/<server>:<partial>`. We narrow to that
    server's tools and prefix-match on the partial tool name. The slash form
    is a *routing hint* to the LLM — when the user runs the line, the agent
    loop will be invoked with the tool list filtered to just that one tool.

    Once a space is typed (the user is writing free-text intent), we stop
    suggesting — the rest of the line is intent for the LLM.
    """

    def __init__(self, ctx: "AppContext"):
        self.ctx = ctx

    @property
    def registry(self) -> SlashRegistry:
        return self.ctx.commands

    @property
    def hub(self) -> MCPHub:
        return self.ctx.hub

    def get_completions(self, document, complete_event):
        text = document.text_before_cursor
        if not text.startswith("/"):
            return
        if " " in text:
            return

        after_slash = text[1:]

        if ":" in after_slash:
            yield from self._stage2_completions(text, after_slash)
        else:
            yield from self._stage1_completions(text, after_slash)

    def _stage1_completions(self, full_text: str, after_slash: str):
        prefix = after_slash.lower()

        # Built-in commands.
        for cmd in self.registry.all():
            if prefix and not cmd.name.lower().startswith(prefix):
                continue

            # Direct-invocation entry: /<cmd>
            display = FormattedText(
                [
                    ("class:completion.cmd", f"/{cmd.name}"),
                    ("", "  "),
                    ("ansiyellow", "[cmd] "),
                    ("class:completion.desc", cmd.description),
                ]
            )
            yield Completion(
                text=f"/{cmd.name}",
                start_position=-len(full_text),
                display=display,
            )

            # Drill-in entry: /<cmd>: — only for commands that declare
            # subcompletions. Mirrors the /<server>: pattern for MCP tools,
            # so the slash menu has one consistent way to "click in" to
            # nested options.
            if cmd.subcompletions is not None:
                try:
                    n = len(cmd.subcompletions(self.ctx))
                except Exception:
                    n = 0
                drill_display = FormattedText(
                    [
                        ("class:completion.cmd", f"/{cmd.name}:"),
                        ("", "  "),
                        ("ansiyellow", "[cmd] "),
                        ("class:completion.desc", f"pick from {n} option(s)"),
                    ]
                )
                yield Completion(
                    text=f"/{cmd.name}:",
                    start_position=-len(full_text),
                    display=drill_display,
                )

        # Server names — completing one of these jumps into stage 2.
        tool_counts: dict[str, int] = {}
        for t in self.hub.tools:
            tool_counts[t.server] = tool_counts.get(t.server, 0) + 1

        for server in self.hub.server_names:
            if prefix and not server.lower().startswith(prefix):
                continue
            n = tool_counts.get(server, 0)
            display = FormattedText(
                [
                    ("class:completion.cmd", f"/{server}:"),
                    ("", "  "),
                    ("ansimagenta", "[mcp] "),
                    ("class:completion.desc", f"{n} tool(s)"),
                ]
            )
            yield Completion(
                text=f"/{server}:",
                start_position=-len(full_text),
                display=display,
            )

    def _stage2_completions(self, full_text: str, after_slash: str):
        before, _, partial = after_slash.partition(":")
        before_lower = before.lower()
        partial_lower = partial.lower()

        # First: built-in command that exposes subcompletions (e.g. /model:).
        # The handler dispatches on the part after the colon, identical to
        # how the cmd would behave if invoked as `/cmd <arg>` directly.
        cmd = self.registry.get(before)
        if cmd is not None and cmd.subcompletions is not None:
            try:
                options = cmd.subcompletions(self.ctx)
            except Exception:
                options = []
            for opt_name, opt_desc in options:
                if partial_lower and not opt_name.lower().startswith(partial_lower):
                    continue
                display = FormattedText(
                    [
                        ("class:completion.cmd", f"/{before}:{opt_name}"),
                        ("", "  "),
                        ("ansigreen", "[opt] "),
                        ("class:completion.desc", opt_desc),
                    ]
                )
                yield Completion(
                    text=f"/{before}:{opt_name}",
                    start_position=-len(full_text),
                    display=display,
                )
            return  # Don't fall through to MCP tool lookup.

        # Otherwise: MCP server tool lookup.
        valid_server = any(s.lower() == before_lower for s in self.hub.server_names)
        if not valid_server:
            return

        for t in self.hub.tools:
            if t.server.lower() != before_lower:
                continue
            if partial_lower and not t.tool_name.lower().startswith(partial_lower):
                continue
            desc = (t.description or "").splitlines()[0][:80] if t.description else ""
            display = FormattedText(
                [
                    ("class:completion.cmd", f"/{t.server}:{t.tool_name}"),
                    ("", "  "),
                    ("ansicyan", "[tool] "),
                    ("class:completion.desc", desc),
                ]
            )
            yield Completion(
                text=f"/{t.server}:{t.tool_name}",
                start_position=-len(full_text),
                display=display,
            )


def _bottom_toolbar(ctx: AppContext):
    n_servers = len(ctx.hub.server_names)
    n_tools = len(ctx.hub.tools)
    return FormattedText(
        [
            ("class:bottom-toolbar", "  "),
            ("class:bottom-toolbar bold", f"{ctx.llm.name}"),
            ("class:bottom-toolbar", "  ·  "),
            ("class:bottom-toolbar", f"model={ctx.llm.model}"),
            ("class:bottom-toolbar", "  ·  "),
            ("class:bottom-toolbar", f"{n_servers} server(s) · {n_tools} tool(s)"),
            ("class:bottom-toolbar", "  ·  /help for commands"),
        ]
    )


# ---------- rendering helpers ----------

def _print_banner(console: Console, llm: LLMBackend, hub: MCPHub, cfg: Config) -> None:
    from pyfiglet import figlet_format

    banner = figlet_format("cli-agent", font="slant").rstrip()
    # Apply style directly so figlet's ASCII slashes/brackets don't get
    # interpreted as Rich markup.
    console.print(banner, style="bold cyan", highlight=False)
    console.print(
        f"  [dim]MCP-aware chat harness[/dim]  ·  "
        f"backend=[cyan]{llm.name}[/cyan]  ·  model=[cyan]{llm.model}[/cyan]"
    )
    if cfg.source is not None:
        # Use ~ for the home dir to keep the banner short.
        try:
            display_path = "~" / cfg.source.relative_to(Path.home())
        except ValueError:
            display_path = cfg.source
        console.print(f"  [dim]config:[/dim]  [cyan]{display_path}[/cyan]")
    else:
        console.print("  [dim]config:[/dim]  [yellow](built-in defaults — no config file found)[/yellow]")
    if hub.server_names:
        servers = ", ".join(f"[magenta]{s}[/magenta]" for s in hub.server_names)
        console.print(f"  servers: {servers}  ·  tools: [bold]{len(hub.tools)}[/bold]")
    else:
        console.print("  [yellow]no MCP servers configured[/yellow]")
    console.print(
        "  [dim]/help · /mcp lists servers · /<server>: pins a server's tools[/dim]\n"
    )


def _render_tool_call(console: Console, call: ToolCall) -> None:
    args_json = json.dumps(call.arguments, indent=2, ensure_ascii=False) if call.arguments else "{}"
    if len(args_json) > 800:
        args_json = args_json[:800] + "\n  …"
    body = Syntax(args_json, "json", theme="ansi_dark", background_color="default", word_wrap=True)
    console.print(
        Panel(
            body,
            title=f"[bold cyan]→ {call.name}[/bold cyan]",
            title_align="left",
            border_style="cyan",
            padding=(0, 1),
        )
    )


def _render_tool_result(console: Console, result: str, *, error: bool = False) -> None:
    label = "result" if not error else "error"
    style = "dim" if not error else "red"
    preview = result if len(result) <= 600 else result[:600] + "\n  …"
    console.print(f"  [{style}]{label}: {preview}[/{style}]")


def _render_assistant(console: Console, text: str) -> None:
    if not text.strip():
        return
    console.print("[bold green]assistant[/bold green]")
    console.print(Markdown(text))
    console.print()


# ---------- agent loop ----------

async def _run_agent_turn(
    user_input: str,
    ctx: AppContext,
    *,
    system_prompt: str,
    tools: list[ToolRef] | None = None,
) -> str:
    """Run one user turn: send to LLM, execute any tool calls, return final text.

    `tools` defaults to the hub's full list. Pass a filtered list (e.g. one
    pinned tool) to scope the model's choices for that turn.
    """
    if tools is None:
        tools = ctx.hub.tools

    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    messages.extend(ctx.history.messages())
    messages.append({"role": "user", "content": user_input})

    final_text = ""
    for _ in range(MAX_TOOL_TURNS):
        resp = None
        last_format_exc: Exception | None = None
        for attempt in range(TOOL_FORMAT_RETRIES + 1):
            label = "[dim]thinking…[/dim]" if attempt == 0 else "[dim]thinking… (retry)[/dim]"
            try:
                with ctx.console.status(label, spinner="dots"):
                    resp = await ctx.llm.chat(messages, tools)
                break
            except Exception as e:
                if _is_tool_format_error(e) and attempt < TOOL_FORMAT_RETRIES:
                    last_format_exc = e
                    ctx.console.print(
                        "[dim yellow](model malformed a tool call — retrying)[/dim yellow]"
                    )
                    continue
                raise
        assert resp is not None  # loop either broke or raised

        if not resp.tool_calls:
            final_text = resp.text.strip()
            break

        messages.append(
            {
                "role": "assistant",
                "content": resp.text or None,
                "tool_calls": [
                    {"id": c.id, "name": c.name, "arguments": c.arguments}
                    for c in resp.tool_calls
                ],
            }
        )

        for call in resp.tool_calls:
            _render_tool_call(ctx.console, call)
            try:
                result = await ctx.hub.call(call.name, call.arguments)
            except Exception as e:
                result = f"ERROR: {e!r}"
                _render_tool_result(ctx.console, result, error=True)
            else:
                _render_tool_result(ctx.console, result)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
    else:
        final_text = "(stopped: hit tool-call limit without a final answer)"

    return final_text


# ---------- REPL ----------

def _load_dotenv_if_present() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv()
    project_env = Path(__file__).resolve().parents[2] / ".env"
    if project_env.exists():
        load_dotenv(project_env, override=False)


def _resolve_server_tool(spec: str, ctx: AppContext) -> ToolRef | None:
    """Resolve `<server>:<tool>` to a ToolRef. Returns None if unknown."""
    if ":" not in spec:
        return None
    server, _, tool = spec.partition(":")
    for t in ctx.hub.tools:
        if t.server == server and t.tool_name == tool:
            return t
    return None


async def _run_pinned_turn(intent: str, tool: ToolRef, ctx: AppContext) -> None:
    """Run one agent turn with the LLM constrained to a single MCP tool.

    The user's free text is the intent. If empty, we send a minimal
    "use this tool" directive so the LLM has something to act on —
    nothing more. The LLM decides what to do with it (including whether
    to consult history). The harness does not introspect the tool's
    schema or editorialize about what's about to happen.
    """
    user_msg = intent.strip() or f"Use the {tool.tool_name} tool."
    try:
        reply = await _run_agent_turn(
            user_msg,
            ctx,
            system_prompt=ctx.cfg.system_prompt,
            tools=[tool],
        )
    except Exception as e:
        ctx.console.print(f"[red]error:[/red] {_format_error(e)}")
        if _is_tool_format_error(e):
            ctx.console.print(
                "[dim](the model's tool-call syntax was malformed even after a retry. "
                "rephrase or try again.)[/dim]"
            )
        return
    _render_assistant(ctx.console, reply)

    # Persist a meaningful entry to rolling history so follow-ups have context.
    history_user = f"/{tool.server}:{tool.tool_name} {intent}".strip()
    ctx.history.add("user", history_user)
    ctx.history.add("assistant", reply)


async def _handle_slash(line: str, ctx: AppContext) -> bool:
    """Dispatch '/cmd ...' or '/server:tool ...'. Returns False to quit."""
    raw = line[1:].strip()
    if not raw:
        ctx.console.print("[yellow]empty command. try /help[/yellow]")
        return True
    name, _, arg = raw.partition(" ")

    # Built-in commands take precedence.
    cmd = ctx.commands.get(name)
    if cmd is not None:
        return await cmd.handler(arg, ctx)

    # Built-in command with subcompletions invoked via /<cmd>:<option>
    # (e.g. /model:claude-opus). The part after the colon becomes the arg
    # to the same handler — calling /model:claude-opus is equivalent to
    # typing `/model claude-opus`.
    if ":" in name:
        before, _, after = name.partition(":")
        sub_cmd = ctx.commands.get(before)
        if sub_cmd is not None and sub_cmd.subcompletions is not None:
            full_arg = f"{after} {arg}".strip() if arg else after
            return await sub_cmd.handler(full_arg, ctx)

    # Server-scoped tool routing: /<server>:<tool> [intent]
    if ":" in name:
        tool = _resolve_server_tool(name, ctx)
        if tool is None:
            server, _, tool_name = name.partition(":")
            if not tool_name:
                ctx.console.print(
                    f"[yellow]specify a tool, e.g. /{server}:<tool>. "
                    f"type /tools for options.[/yellow]"
                )
            else:
                ctx.console.print(
                    f"[yellow]no tool /{name}. try /tools[/yellow]"
                )
            return True
        await _run_pinned_turn(arg, tool, ctx)
        return True

    ctx.console.print(f"[yellow]unknown: /{name}. try /help[/yellow]")
    return True


async def _repl(args: argparse.Namespace) -> int:
    _load_dotenv_if_present()
    console = Console()
    cfg = config_mod.load(Path(args.config).expanduser() if args.config else None)
    history = History(cfg.history.file, cfg.history.max_messages)

    # Resolve the initial backend.
    # Precedence: --backend CLI flag → state.last_model → cfg.llm.backend default.
    # The CLI flag is for one-off overrides; if the user picked a model via
    # /model in a prior session, state.last_model carries that choice forward.
    state = load_state()
    initial_idx = -1
    llm: LLMBackend | None = None

    if args.backend is None and state.last_model:
        for i, m in enumerate(cfg.llm.models):
            if m.name == state.last_model:
                try:
                    llm = build_backend_from_choice(cfg.llm, m)
                    initial_idx = i
                except Exception as e:
                    console.print(
                        f"[yellow]could not restore last model "
                        f"'{state.last_model}': {e}. falling back to config default.[/yellow]"
                    )
                break

    if llm is None:
        try:
            llm = build_backend(cfg.llm, override=args.backend)
        except Exception as e:
            console.print(f"[red]Failed to initialize LLM backend: {e}[/red]")
            return 1
        # Snap index to whichever model entry matches the now-active backend.
        for i, m in enumerate(cfg.llm.models):
            if m.backend == llm.name and m.model == llm.model:
                initial_idx = i
                break

    async with MCPHub(cfg.mcp_servers) as hub:
        ctx = AppContext(
            console=console,
            cfg=cfg,
            history=history,
            hub=hub,
            llm=llm,
            commands=default_registry(),
            current_model_index=initial_idx,
        )
        _print_banner(console, llm, hub, cfg)

        session: PromptSession[str] = PromptSession(
            completer=SlashCompleter(ctx),
            complete_while_typing=True,
            bottom_toolbar=lambda: _bottom_toolbar(ctx),
            style=_prompt_style(cfg.prompt_style),
            key_bindings=_prompt_keybindings(),
            # prompt_toolkit's default is 8 — barely enough for short tool
            # lists. Bumping to 16 makes typical MCP server tool counts
            # visible at a glance. Arrow keys still scroll within the menu
            # when a server exposes more than this fits.
            reserve_space_for_menu=16,
        )
        prompt_label = FormattedText([("class:prompt", cfg.prompt)])

        while True:
            try:
                line = await session.prompt_async(prompt_label)
            except (EOFError, KeyboardInterrupt):
                console.print()
                break

            line = (line or "").strip()
            if not line:
                continue

            if line.startswith("/"):
                if not await _handle_slash(line, ctx):
                    break
                continue

            try:
                reply = await _run_agent_turn(
                    line, ctx, system_prompt=cfg.system_prompt
                )
            except Exception as e:
                console.print(f"[red]error:[/red] {_format_error(e)}")
                if _is_tool_format_error(e):
                    console.print(
                        "[dim](the model's tool-call syntax was malformed even after a retry. "
                        "rephrase or try again.)[/dim]"
                    )
                continue

            _render_assistant(console, reply)
            history.add("user", line)
            history.add("assistant", reply)

    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="cli-agent", description="MCP-aware CLI chatbot")
    p.add_argument("--config", help="Path to config.json (default: ~/.config/cli-agent/config.json)")
    p.add_argument(
        "--backend",
        choices=["ollama", "groq", "anthropic", "openai"],
        help="Override config backend",
    )
    return p.parse_args(argv)


def run() -> int:
    args = parse_args()
    try:
        return asyncio.run(_repl(args))
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(run())
