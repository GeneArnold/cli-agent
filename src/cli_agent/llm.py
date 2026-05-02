from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

from .config import (
    AnthropicConfig,
    LLMConfig,
    ModelChoice,
    OpenAIConfig,
    resolve_groq_key,
)
from .mcp_hub import ToolRef


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    """Either text (final reply) or tool_calls (model wants to invoke tools).

    Both can be present; in practice models emit one or the other.
    """
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


class LLMBackend(Protocol):
    name: str
    model: str

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[ToolRef],
    ) -> LLMResponse: ...


def _simplify_schema(schema: Any) -> Any:
    """Flatten patterns that strict model templates (like gpt-oss) refuse to render.

    Specifically: Pydantic's Optional[X] emits `anyOf: [{type: X}, {type: null}]`,
    which many model templates assume to be a flat `type` string. Collapse those.
    """
    if isinstance(schema, dict):
        # Optional[X] pattern → drop the null branch.
        if "anyOf" in schema and isinstance(schema["anyOf"], list):
            non_null = [s for s in schema["anyOf"] if not (isinstance(s, dict) and s.get("type") == "null")]
            if len(non_null) == 1 and isinstance(non_null[0], dict):
                merged = {k: v for k, v in schema.items() if k != "anyOf"}
                merged.update(_simplify_schema(non_null[0]))
                return merged
            if len(non_null) >= 1:
                return _simplify_schema(non_null[0])
        return {k: _simplify_schema(v) for k, v in schema.items()}
    if isinstance(schema, list):
        return [_simplify_schema(item) for item in schema]
    return schema


def tools_to_openai_schema(
    tools: list[ToolRef],
    *,
    simplify: bool = False,
) -> list[dict[str, Any]]:
    """Convert MCP tools into OpenAI's tool-schema shape.

    `simplify=True` flattens Optional[X] (`anyOf: [{type: X}, {type: null}]`) to
    `type: X`. Useful for fragile model templates (Ollama gpt-oss, some Llama
    chat templates), but harmful for strict validators like Groq's, which then
    reject the null values the model emits. Default is off.
    """
    transform = _simplify_schema if simplify else (lambda s: s)
    return [
        {
            "type": "function",
            "function": {
                "name": t.namespaced_name,
                "description": t.description,
                "parameters": transform(t.input_schema),
            },
        }
        for t in tools
    ]


def _to_ollama_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ollama's pydantic Message expects tool_calls.function.arguments as a dict."""
    out: list[dict[str, Any]] = []
    for m in messages:
        if m.get("role") == "assistant" and m.get("tool_calls"):
            out.append(
                {
                    "role": "assistant",
                    "content": m.get("content") or "",
                    "tool_calls": [
                        {
                            "function": {
                                "name": tc["name"],
                                "arguments": tc["arguments"] if isinstance(tc["arguments"], dict) else json.loads(tc["arguments"] or "{}"),
                            }
                        }
                        for tc in m["tool_calls"]
                    ],
                }
            )
        elif m.get("role") == "tool":
            out.append({"role": "tool", "content": m.get("content", "")})
        else:
            out.append({k: v for k, v in m.items() if v is not None})
    return out


def _to_openai_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """OpenAI/Groq spec requires tool_calls.function.arguments as a JSON string."""
    out: list[dict[str, Any]] = []
    for m in messages:
        if m.get("role") == "assistant" and m.get("tool_calls"):
            out.append(
                {
                    "role": "assistant",
                    "content": m.get("content"),
                    "tool_calls": [
                        {
                            "id": tc["id"],
                            "type": "function",
                            "function": {
                                "name": tc["name"],
                                "arguments": tc["arguments"] if isinstance(tc["arguments"], str) else json.dumps(tc["arguments"]),
                            },
                        }
                        for tc in m["tool_calls"]
                    ],
                }
            )
        else:
            out.append(m)
    return out


class OllamaBackend:
    name = "ollama"

    def __init__(self, host: str, model: str):
        from ollama import AsyncClient

        self.model = model
        self._client = AsyncClient(host=host)

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[ToolRef],
    ) -> LLMResponse:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": _to_ollama_messages(messages),
        }
        if tools:
            kwargs["tools"] = tools_to_openai_schema(tools, simplify=True)

        resp = await self._client.chat(**kwargs)
        msg = resp["message"] if isinstance(resp, dict) else resp.message

        text = (msg.get("content") if isinstance(msg, dict) else msg.content) or ""
        raw_calls = (
            msg.get("tool_calls") if isinstance(msg, dict) else getattr(msg, "tool_calls", None)
        ) or []

        calls: list[ToolCall] = []
        for tc in raw_calls:
            fn = tc["function"] if isinstance(tc, dict) else tc.function
            name = fn["name"] if isinstance(fn, dict) else fn.name
            args = fn["arguments"] if isinstance(fn, dict) else fn.arguments
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            calls.append(ToolCall(id=str(uuid.uuid4()), name=name, arguments=args or {}))

        return LLMResponse(text=text, tool_calls=calls)


class _OpenAICompatibleBackend:
    """Shared implementation for any OpenAI-compatible chat-completions API.

    GroqBackend and OpenAIBackend are thin shells over this — the wire format
    is identical, only `base_url`, the default model, and the displayed
    `name` differ. Anything that wants OpenAI's spec (tool_calls with JSON
    string args, message structure, etc.) goes here.
    """

    name = "openai-compatible"  # overridden in subclasses

    def __init__(self, api_key: str, model: str, base_url: str):
        from openai import AsyncOpenAI

        self.model = model
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url)

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[ToolRef],
    ) -> LLMResponse:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": _to_openai_messages(messages),
        }
        if tools:
            kwargs["tools"] = tools_to_openai_schema(tools)

        resp = await self._client.chat.completions.create(**kwargs)
        msg = resp.choices[0].message

        calls: list[ToolCall] = []
        for tc in msg.tool_calls or []:
            try:
                args = json.loads(tc.function.arguments) if tc.function.arguments else {}
            except json.JSONDecodeError:
                args = {}
            calls.append(ToolCall(id=tc.id, name=tc.function.name, arguments=args))

        return LLMResponse(text=msg.content or "", tool_calls=calls)


class GroqBackend(_OpenAICompatibleBackend):
    name = "groq"


class OpenAIBackend(_OpenAICompatibleBackend):
    name = "openai"


def _to_anthropic_messages(
    messages: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], str | None]:
    """Convert canonical messages to Anthropic's wire format.

    Anthropic differs from OpenAI in three structural ways:
      * `system` is a top-level kwarg, not a message role.
      * Tool calls are `tool_use` content blocks inside an assistant turn.
      * Tool results are `tool_result` content blocks inside a USER turn.

    Consecutive `tool` messages from the canonical stream get merged into a
    single user message with multiple `tool_result` blocks.
    """
    system_text: str | None = None
    out: list[dict[str, Any]] = []
    pending_tool_results: list[dict[str, Any]] = []

    def _flush_tool_results() -> None:
        nonlocal pending_tool_results
        if pending_tool_results:
            out.append({"role": "user", "content": pending_tool_results})
            pending_tool_results = []

    for m in messages:
        role = m.get("role")
        content = m.get("content")

        if role == "system":
            if isinstance(content, str):
                system_text = content
            continue

        if role == "tool":
            pending_tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": m.get("tool_call_id", ""),
                    "content": content if isinstance(content, str) else "",
                }
            )
            continue

        _flush_tool_results()

        if role == "user":
            out.append({"role": "user", "content": content if content is not None else ""})
        elif role == "assistant":
            blocks: list[dict[str, Any]] = []
            if isinstance(content, str) and content:
                blocks.append({"type": "text", "text": content})
            for tc in m.get("tool_calls", []) or []:
                args = tc["arguments"]
                if isinstance(args, str):
                    try:
                        args = json.loads(args or "{}")
                    except json.JSONDecodeError:
                        args = {}
                blocks.append(
                    {
                        "type": "tool_use",
                        "id": tc["id"],
                        "name": tc["name"],
                        "input": args or {},
                    }
                )
            if blocks:
                out.append({"role": "assistant", "content": blocks})
            elif isinstance(content, str):
                out.append({"role": "assistant", "content": content})

    _flush_tool_results()
    return out, system_text


def _tools_to_anthropic_schema(tools: list[ToolRef]) -> list[dict[str, Any]]:
    """Anthropic accepts standard JSON Schema in `input_schema` — no wrapper
    around the schema like OpenAI's `function: {name, description, parameters}`."""
    return [
        {
            "name": t.namespaced_name,
            "description": t.description or "",
            "input_schema": t.input_schema or {"type": "object", "properties": {}},
        }
        for t in tools
    ]


class AnthropicBackend:
    name = "anthropic"

    def __init__(self, api_key: str, model: str, max_tokens: int = 8000):
        from anthropic import AsyncAnthropic

        self.model = model
        self.max_tokens = max_tokens
        self._client = AsyncAnthropic(api_key=api_key)

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[ToolRef],
    ) -> LLMResponse:
        ant_messages, system_text = _to_anthropic_messages(messages)

        kwargs: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": ant_messages,
            # Auto-cache the largest stable prefix (system or tools). No-op
            # below the model's minimum cacheable size, otherwise saves on
            # repeated turns within 5 minutes.
            "cache_control": {"type": "ephemeral"},
        }
        if system_text:
            kwargs["system"] = system_text
        if tools:
            kwargs["tools"] = _tools_to_anthropic_schema(tools)

        resp = await self._client.messages.create(**kwargs)

        text_parts: list[str] = []
        calls: list[ToolCall] = []
        for block in resp.content:
            btype = getattr(block, "type", None)
            if btype == "text":
                text_parts.append(getattr(block, "text", "") or "")
            elif btype == "tool_use":
                calls.append(
                    ToolCall(
                        id=getattr(block, "id", str(uuid.uuid4())),
                        name=getattr(block, "name", ""),
                        arguments=getattr(block, "input", None) or {},
                    )
                )
            # `thinking` and other block types are intentionally ignored;
            # the harness doesn't surface them.

        return LLMResponse(text="\n".join(text_parts).strip(), tool_calls=calls)


def build_backend(cfg: LLMConfig, override: str | None = None) -> LLMBackend:
    backend = override or cfg.backend
    if backend == "ollama":
        return OllamaBackend(host=cfg.ollama.host, model=cfg.ollama.model)
    if backend == "groq":
        api_key = resolve_groq_key(cfg.groq)
        if not api_key:
            raise RuntimeError(
                f"Groq backend selected but ${cfg.groq.api_key_env} is not set."
            )
        return GroqBackend(api_key=api_key, model=cfg.groq.model, base_url=cfg.groq.base_url)
    if backend == "anthropic":
        api_key = os.environ.get(cfg.anthropic.api_key_env)
        if not api_key:
            raise RuntimeError(
                f"Anthropic backend selected but ${cfg.anthropic.api_key_env} is not set."
            )
        return AnthropicBackend(
            api_key=api_key, model=cfg.anthropic.model, max_tokens=cfg.anthropic.max_tokens
        )
    if backend == "openai":
        api_key = os.environ.get(cfg.openai.api_key_env)
        if not api_key:
            raise RuntimeError(
                f"OpenAI backend selected but ${cfg.openai.api_key_env} is not set."
            )
        return OpenAIBackend(
            api_key=api_key, model=cfg.openai.model, base_url=cfg.openai.base_url
        )
    raise ValueError(f"Unknown LLM backend: {backend!r}")


def build_backend_from_choice(cfg: LLMConfig, choice: ModelChoice) -> LLMBackend:
    """Build a backend for a specific (backend, model) pair from a ModelChoice.

    Used by /model to switch between configured options at runtime. Mirrors
    the dispatch in build_backend() but takes the model from the choice
    rather than from the per-backend config defaults.
    """
    if choice.backend == "ollama":
        return OllamaBackend(host=cfg.ollama.host, model=choice.model)
    if choice.backend == "groq":
        api_key = resolve_groq_key(cfg.groq)
        if not api_key:
            raise RuntimeError(f"${cfg.groq.api_key_env} is not set")
        return GroqBackend(
            api_key=api_key, model=choice.model, base_url=cfg.groq.base_url
        )
    if choice.backend == "anthropic":
        api_key = os.environ.get(cfg.anthropic.api_key_env)
        if not api_key:
            raise RuntimeError(f"${cfg.anthropic.api_key_env} is not set")
        return AnthropicBackend(
            api_key=api_key, model=choice.model, max_tokens=cfg.anthropic.max_tokens
        )
    if choice.backend == "openai":
        api_key = os.environ.get(cfg.openai.api_key_env)
        if not api_key:
            raise RuntimeError(f"${cfg.openai.api_key_env} is not set")
        return OpenAIBackend(
            api_key=api_key, model=choice.model, base_url=cfg.openai.base_url
        )
    raise ValueError(f"Unknown backend: {choice.backend!r}")
