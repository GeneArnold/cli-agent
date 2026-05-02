from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


_ENV_VAR_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _expand_env(value: Any) -> Any:
    """Substitute ${VAR_NAME} references in any string value with the
    corresponding environment variable. Walks lists and dicts recursively
    so it covers `command`, every entry in `args`, and every value in `env`.

    If a referenced variable is unset, the literal `${VAR_NAME}` is left in
    place — the spawned MCP server will see it and fail with a clear error
    rather than silently misbehaving with an empty value.

    Generic — no awareness of any specific server, tool, or variable name.
    """
    if isinstance(value, str):
        return _ENV_VAR_PATTERN.sub(
            lambda m: os.environ.get(m.group(1), m.group(0)), value
        )
    if isinstance(value, list):
        return [_expand_env(v) for v in value]
    if isinstance(value, dict):
        return {k: _expand_env(v) for k, v in value.items()}
    return value


DEFAULT_CONFIG_PATH = Path("~/.config/cli-agent/config.json").expanduser()
DEFAULT_HISTORY_PATH = Path("~/.config/cli-agent/history.md").expanduser()
DEFAULT_STATE_PATH = Path("~/.config/cli-agent/state.json").expanduser()
DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful conversational assistant with access to MCP tools. "
    "Each tool's description explains what it does — read them and decide accordingly. "
    "Call a tool when its purpose matches the user's actual need: e.g. when the user "
    "asks about their own stored data (memories, files, projects), when they need "
    "current/real-time information that requires a web lookup, or to perform a specific "
    "action a tool exists for. For general knowledge, math, definitions, casual "
    "conversation, or anything you already know with confidence, answer directly "
    "without calling a tool. When in doubt, answer from your own knowledge first; the "
    "user can ask explicitly if they want a tool used. Be concise."
)


@dataclass
class OllamaConfig:
    host: str = "http://localhost:11434"
    model: str = "qwen2.5:7b"


@dataclass
class GroqConfig:
    api_key_env: str = "GROQ_API_KEY"
    model: str = "llama-3.3-70b-versatile"
    base_url: str = "https://api.groq.com/openai/v1"


@dataclass
class AnthropicConfig:
    api_key_env: str = "ANTHROPIC_API_KEY"
    model: str = "claude-opus-4-7"
    max_tokens: int = 8000


@dataclass
class OpenAIConfig:
    api_key_env: str = "OPENAI_API_KEY"
    model: str = "gpt-4o"
    base_url: str = "https://api.openai.com/v1"


@dataclass
class ModelChoice:
    """One entry in the cycling list used by /model.

    `name` is what the user types/sees; `backend` selects which adapter
    (ollama / groq / anthropic) constructs the LLM; `model` is the model
    identifier passed to that backend.
    """
    name: str
    backend: str
    model: str


@dataclass
class LLMConfig:
    backend: str = "ollama"  # "ollama" | "groq" | "anthropic" | "openai"
    ollama: OllamaConfig = field(default_factory=OllamaConfig)
    groq: GroqConfig = field(default_factory=GroqConfig)
    anthropic: AnthropicConfig = field(default_factory=AnthropicConfig)
    openai: OpenAIConfig = field(default_factory=OpenAIConfig)
    # Optional cycling list — populated from config["llm"]["models"].
    # /model with no args advances through this list. Empty list = /model is a no-op.
    models: list[ModelChoice] = field(default_factory=list)


@dataclass
class HistoryConfig:
    file: Path = DEFAULT_HISTORY_PATH
    max_messages: int = 5


@dataclass
class MCPServerConfig:
    command: str
    args: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)


@dataclass
class Config:
    llm: LLMConfig = field(default_factory=LLMConfig)
    mcp_servers: dict[str, MCPServerConfig] = field(default_factory=dict)
    history: HistoryConfig = field(default_factory=HistoryConfig)
    system_prompt: str = DEFAULT_SYSTEM_PROMPT
    prompt: str = "you> "       # the input prompt rendered before each turn
    prompt_style: str = "bold ansigreen"  # any prompt_toolkit-compatible style
    source: Path | None = None  # path the config was loaded from, or None for defaults


def load(path: Path | None = None) -> Config:
    """Load config from JSON. Falls back to built-in defaults if file is missing."""
    path = path or DEFAULT_CONFIG_PATH
    if not path.exists():
        return Config(source=None)

    raw: dict[str, Any] = json.loads(path.read_text())

    llm_raw = raw.get("llm", {})
    models_raw = llm_raw.get("models", [])
    models = [
        ModelChoice(name=m["name"], backend=m["backend"], model=m["model"])
        for m in models_raw
    ]
    llm = LLMConfig(
        backend=llm_raw.get("backend", "ollama"),
        ollama=OllamaConfig(**llm_raw.get("ollama", {})),
        groq=GroqConfig(**llm_raw.get("groq", {})),
        anthropic=AnthropicConfig(**llm_raw.get("anthropic", {})),
        openai=OpenAIConfig(**llm_raw.get("openai", {})),
        models=models,
    )

    servers = {
        name: MCPServerConfig(
            command=_expand_env(spec["command"]),
            args=_expand_env(spec.get("args", [])),
            env=_expand_env(spec.get("env", {})),
        )
        for name, spec in raw.get("mcpServers", {}).items()
    }

    history_raw = raw.get("history", {})
    history = HistoryConfig(
        file=Path(history_raw.get("file", DEFAULT_HISTORY_PATH)).expanduser(),
        max_messages=history_raw.get("max_messages", 5),
    )

    prompt_raw = raw.get("prompt", {})
    if isinstance(prompt_raw, str):
        prompt_text, prompt_style = prompt_raw, "bold ansigreen"
    else:
        prompt_text = prompt_raw.get("text", "you> ")
        prompt_style = prompt_raw.get("style", "bold ansigreen")

    return Config(
        llm=llm,
        mcp_servers=servers,
        history=history,
        system_prompt=raw.get("system_prompt", DEFAULT_SYSTEM_PROMPT),
        prompt=prompt_text,
        prompt_style=prompt_style,
        source=path,
    )


def resolve_groq_key(cfg: GroqConfig) -> str | None:
    return os.environ.get(cfg.api_key_env)


# ---------- session-persistent state ----------
#
# Lightweight file separate from `config.json` — config.json is user-edited,
# state.json is harness-managed. Keeping them apart prevents `/model` switches
# from rewriting the user's hand-edited config.

@dataclass
class State:
    """Runtime state that should survive across cli-agent launches.

    Currently just `last_model` (the name field of the last ModelChoice
    selected via /model). Add new fields here as more state is needed.
    """
    last_model: str | None = None


def load_state(path: Path | None = None) -> State:
    path = path or DEFAULT_STATE_PATH
    if not path.exists():
        return State()
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        return State()
    if not isinstance(data, dict):
        return State()
    return State(last_model=data.get("last_model"))


def save_state(state: State, path: Path | None = None) -> None:
    path = path or DEFAULT_STATE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"last_model": state.last_model}, indent=2) + "\n")
