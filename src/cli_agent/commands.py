"""Slash command registry. Add new commands by appending to BUILTINS or
calling SlashRegistry.register() at app startup."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Awaitable, Callable, TYPE_CHECKING

if TYPE_CHECKING:
    from .app import AppContext


CommandHandler = Callable[[str, "AppContext"], Awaitable[bool]]
"""Returns False to stop the REPL, True to continue."""

SubCompletionsFn = Callable[["AppContext"], list[tuple[str, str]]]
"""Optional drill-in provider for a built-in command. Returns
(option_name, option_description) tuples. The completer surfaces these
when the user types `/<cmd>:`, mirroring the `/<server>:<tool>` flow for
MCP tools. The dispatcher routes `/<cmd>:<option_name>` to the same
handler with `<option_name>` as the arg."""


@dataclass(frozen=True)
class SlashCommand:
    name: str                           # without leading slash
    description: str                    # one-line, shown in completer
    handler: CommandHandler
    usage: str = ""                     # optional "/name <args>" hint
    # When set, this command appears in the slash menu as both /<cmd>
    # (direct invocation) and /<cmd>: (drill-in). Generic — the harness
    # has no awareness of which command is providing the options.
    subcompletions: SubCompletionsFn | None = None


class SlashRegistry:
    def __init__(self) -> None:
        self._commands: dict[str, SlashCommand] = {}

    def register(self, cmd: SlashCommand) -> None:
        self._commands[cmd.name] = cmd

    def get(self, name: str) -> SlashCommand | None:
        return self._commands.get(name)

    def all(self) -> list[SlashCommand]:
        return sorted(self._commands.values(), key=lambda c: c.name)

    def matches(self, prefix: str) -> list[SlashCommand]:
        """Return commands whose name starts with prefix (case-insensitive)."""
        prefix = prefix.lower()
        return [c for c in self.all() if c.name.lower().startswith(prefix)]


# ---------- built-in handlers ----------

async def _help(_arg: str, ctx: "AppContext") -> bool:
    from rich.table import Table
    table = Table(show_header=True, header_style="bold cyan", border_style="dim")
    table.add_column("Command", style="cyan", no_wrap=True)
    table.add_column("Description")
    for c in ctx.commands.all():
        label = c.usage or f"/{c.name}"
        table.add_row(label, c.description)
    ctx.console.print(table)
    return True


async def _exit(_arg: str, _ctx: "AppContext") -> bool:
    return False


async def _reset(_arg: str, ctx: "AppContext") -> bool:
    ctx.history.clear()
    ctx.console.print("[dim]history cleared[/dim]")
    return True


async def _clear(_arg: str, ctx: "AppContext") -> bool:
    ctx.console.clear()
    return True


async def _tools(_arg: str, ctx: "AppContext") -> bool:
    from rich.tree import Tree
    if not ctx.hub.tools:
        ctx.console.print("[dim]no tools loaded[/dim]")
        return True
    tree = Tree("[bold]MCP tools[/bold]")
    by_server: dict[str, list] = {}
    for t in ctx.hub.tools:
        by_server.setdefault(t.server, []).append(t)
    for server, items in by_server.items():
        branch = tree.add(f"[bold magenta]{server}[/bold magenta]  [dim]({len(items)} tools)[/dim]")
        for t in items:
            desc = (t.description or "").splitlines()[0][:80] if t.description else ""
            branch.add(f"[cyan]{t.tool_name}[/cyan]  [dim]{desc}[/dim]")
    ctx.console.print(tree)
    return True


async def _about(_arg: str, ctx: "AppContext") -> bool:
    """Render a styled about box: title banner + genie art + project info.

    Pulls live data from ctx (backend, model, server count, tool count,
    config path) so the box reflects the current session, not stale text.
    """
    from pyfiglet import figlet_format
    from rich.align import Align
    from rich.panel import Panel
    from rich.table import Table

    from . import __version__

    # Different pyfiglet font than the launch banner so /about feels distinct.
    title = figlet_format("cli-agent", font="small").rstrip()

    genie = (
        "       ✦ . ⋆ . ✦       \n"
        "      ⋆         ⋆      \n"
        "     ⋆    🧞    ⋆     \n"
        "      ⋆         ⋆      \n"
        "       ✦ . ⋆ . ✦       "
    )

    about_text = (
        "[italic]A terminal chat harness for any MCP server.[/italic]\n"
        "[dim]The harness is dumb on purpose — the LLM is the brain.[/dim]"
    )

    status = Table.grid(padding=(0, 2))
    status.add_column(style="dim", justify="right")
    status.add_column()
    status.add_row("version", f"[bold]{__version__}[/bold]")
    status.add_row(
        "backend",
        f"[cyan]{ctx.llm.name}[/cyan] / [cyan]{ctx.llm.model}[/cyan]",
    )
    n_servers = len(ctx.hub.server_names)
    n_tools = len(ctx.hub.tools)
    status.add_row(
        "servers",
        f"[bold]{n_servers}[/bold] connected · [bold]{n_tools}[/bold] tools",
    )
    status.add_row("history", f"{ctx.cfg.history.max_messages} turns rolling")
    config_path = str(ctx.cfg.source) if ctx.cfg.source else "[dim](built-in defaults)[/dim]"
    status.add_row("config", config_path)

    stack = Table.grid(padding=(0, 2))
    stack.add_column(style="cyan", no_wrap=True)
    stack.add_column(style="dim")
    for name, role in [
        ("prompt_toolkit", "interactive REPL + slash autocomplete"),
        ("rich",           "terminal output rendering"),
        ("pyfiglet",       "ASCII banners"),
        ("mcp",            "Model Context Protocol client"),
        ("anthropic",      "Claude API backend"),
        ("openai",         "GPT + Groq-compatible backend"),
        ("ollama",         "local-model backend"),
        ("python-dotenv",  ".env auto-load on startup"),
    ]:
        stack.add_row(name, role)

    flow = Table.grid(padding=(0, 2))
    flow.add_column(style="magenta", no_wrap=True)
    flow.add_column(style="dim")
    for syntax, desc in [
        ("free chat",       "ask anything; LLM picks tools across all servers"),
        ("/<server>:<tool>","pin a single tool for the next turn"),
        ("/help · /tools",  "discover commands and connected tools"),
        ("/model:",          "switch backends mid-session"),
    ]:
        flow.add_row(syntax, desc)

    ctx.console.print()
    ctx.console.print(title, style="bold cyan", highlight=False)
    ctx.console.print(Align.center(genie), highlight=False)
    ctx.console.print()
    ctx.console.print(
        Panel(
            about_text,
            title="[bold]🧞 cli-agent[/bold]",
            title_align="left",
            border_style="cyan",
            padding=(1, 2),
        )
    )
    ctx.console.print(
        Panel(
            status,
            title="[bold]⚡ status[/bold]",
            title_align="left",
            border_style="dim",
            padding=(1, 2),
        )
    )
    ctx.console.print(
        Panel(
            stack,
            title="[bold]🔧 stack[/bold]",
            title_align="left",
            border_style="dim",
            padding=(1, 2),
        )
    )
    ctx.console.print(
        Panel(
            flow,
            title="[bold]✨ how to use[/bold]",
            title_align="left",
            border_style="dim",
            padding=(1, 2),
        )
    )
    ctx.console.print()
    return True


async def _list_history(_arg: str, ctx: "AppContext") -> bool:
    """Display the rolling conversation history (the same content the LLM
    sees on every turn). Source of truth: ctx.history.messages() — the
    on-disk history.md is just where it's persisted."""
    from rich.panel import Panel
    from rich.text import Text

    msgs = ctx.history.messages()
    if not msgs:
        ctx.console.print("[dim]history is empty[/dim]")
        return True

    path = ctx.history.path
    cap = ctx.history.max_messages
    ctx.console.print(
        f"[dim]rolling history — last {len(msgs)}/{cap} turns · "
        f"persisted at [cyan]{path}[/cyan][/dim]"
    )

    for i, m in enumerate(msgs, 1):
        role = m["role"]
        content = m["content"]
        # Trim very long entries — full content is in the file if needed.
        if len(content) > 600:
            content = content[:600] + "\n…"
        if role == "user":
            title = f"[bold magenta]{i}. user[/bold magenta]"
            border = "magenta"
        else:
            title = f"[bold green]{i}. assistant[/bold green]"
            border = "green"
        ctx.console.print(
            Panel(
                Text(content, no_wrap=False),
                title=title,
                title_align="left",
                border_style=border,
                padding=(0, 1),
            )
        )
    return True


def _model_subcompletions(ctx: "AppContext") -> list[tuple[str, str]]:
    """Drill-in options for `/model:`. One entry per registered ModelChoice."""
    return [(m.name, f"{m.backend} / {m.model}") for m in ctx.cfg.llm.models]


async def _model(arg: str, ctx: "AppContext") -> bool:
    """Cycle through, list, or pick from the configured models.

    /model            — advance to the next model in cfg.llm.models
    /model list       — show the registered list with current marker
    /model <name>     — switch to the entry whose name matches
    /model <index>    — switch to the entry at 1-based position

    The list comes from config — the harness has no built-in awareness of
    which models or backends exist, only the entries the user registered.
    """
    from rich.table import Table

    from .config import State, save_state
    from .llm import build_backend_from_choice

    models = ctx.cfg.llm.models
    if not models:
        ctx.console.print(
            "[yellow]no models registered. add an 'llm.models' list to your config "
            "(each entry: name + backend + model).[/yellow]"
        )
        return True

    arg = arg.strip()

    if arg == "list":
        table = Table(show_header=True, header_style="bold cyan", border_style="dim")
        table.add_column(" ", width=2)
        table.add_column("#", justify="right")
        table.add_column("Name", style="magenta", no_wrap=True)
        table.add_column("Backend")
        table.add_column("Model", style="cyan")
        for i, m in enumerate(models):
            marker = "→" if i == ctx.current_model_index else " "
            table.add_row(marker, str(i + 1), m.name, m.backend, m.model)
        ctx.console.print(table)
        return True

    target_idx: int | None = None
    if arg:
        if arg.isdigit():
            n = int(arg)
            if 1 <= n <= len(models):
                target_idx = n - 1
        else:
            for i, m in enumerate(models):
                if m.name == arg:
                    target_idx = i
                    break
        if target_idx is None:
            ctx.console.print(
                f"[red]no model '{arg}' in config.[/red] try [cyan]/model list[/cyan]"
            )
            return True
    else:
        # Bare /model — cycle to next.
        target_idx = (ctx.current_model_index + 1) % len(models)

    choice = models[target_idx]
    try:
        new_llm = build_backend_from_choice(ctx.cfg.llm, choice)
    except Exception as e:
        ctx.console.print(f"[red]cannot switch to {choice.name}:[/red] {e}")
        return True

    old_label = f"{ctx.llm.name}/{ctx.llm.model}"
    ctx.llm = new_llm
    ctx.current_model_index = target_idx
    # Persist the choice so the next launch reopens on the same model.
    try:
        save_state(State(last_model=choice.name))
    except OSError as e:
        ctx.console.print(f"[dim yellow](could not persist model choice: {e})[/dim yellow]")
    ctx.console.print(
        f"[dim]→[/dim] [dim]{old_label}[/dim] → "
        f"[bold green]{new_llm.name}/{new_llm.model}[/bold green]  "
        f"[dim]({choice.name})[/dim]"
    )
    return True


async def _mcp(_arg: str, ctx: "AppContext") -> bool:
    """List MCP servers connected to this session.

    Server names come from the config's `mcpServers` keys — rename them
    there to whatever you want; this listing follows.
    """
    from rich.table import Table

    if not ctx.hub.server_names:
        ctx.console.print(
            "[dim]no MCP servers connected. add them under 'mcpServers' "
            "in your config and restart.[/dim]"
        )
        return True
    table = Table(
        title="MCP servers",
        show_header=True,
        header_style="bold cyan",
        border_style="dim",
        title_style="bold",
    )
    table.add_column("Name", style="magenta", no_wrap=True)
    table.add_column("Tools", justify="right")
    table.add_column("Address as", style="dim")

    counts: dict[str, int] = {}
    for t in ctx.hub.tools:
        counts[t.server] = counts.get(t.server, 0) + 1

    for name in ctx.hub.server_names:
        n = counts.get(name, 0)
        table.add_row(name, str(n), f"/{name}:<tool>")
    ctx.console.print(table)
    return True


BUILTINS: list[SlashCommand] = [
    SlashCommand("help", "Show available commands", _help),
    SlashCommand("about", "Show project info, status, and stack", _about),
    SlashCommand("mcp", "List connected MCP servers", _mcp),
    SlashCommand(
        "model",
        "Cycle / list / pick configured LLM models",
        _model,
        subcompletions=_model_subcompletions,
    ),
    SlashCommand("tools", "List MCP tools grouped by server", _tools),
    SlashCommand("list_history", "Show the rolling conversation history", _list_history),
    SlashCommand("reset", "Clear conversation history", _reset),
    SlashCommand("clear", "Clear the screen", _clear),
    SlashCommand("exit", "Quit the chat", _exit),
    SlashCommand("quit", "Quit the chat (alias for /exit)", _exit),
]


def default_registry() -> SlashRegistry:
    reg = SlashRegistry()
    for cmd in BUILTINS:
        reg.register(cmd)
    return reg
