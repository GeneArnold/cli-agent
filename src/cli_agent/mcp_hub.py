from __future__ import annotations

import os
import subprocess
from contextlib import AsyncExitStack
from dataclasses import dataclass
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .config import MCPServerConfig


NAMESPACE_SEP = "__"


@dataclass
class ToolRef:
    """A tool exposed by an MCP server, identified by a namespaced name."""
    namespaced_name: str   # e.g. "memory__search_memories"
    server: str            # e.g. "memory"
    tool_name: str         # e.g. "search_memories"
    description: str
    input_schema: dict[str, Any]


class MCPHub:
    """Manages connections to one or more MCP servers and aggregates their tools.

    Use as an async context manager:

        async with MCPHub(servers) as hub:
            tools = hub.tools
            result = await hub.call("memory__search_memories", {"query": "..."})
    """

    def __init__(self, servers: dict[str, MCPServerConfig]):
        self._server_configs = servers
        self._sessions: dict[str, ClientSession] = {}
        self._tools: list[ToolRef] = []
        self._stack: AsyncExitStack | None = None

    async def __aenter__(self) -> "MCPHub":
        self._stack = AsyncExitStack()
        await self._stack.__aenter__()
        for name, cfg in self._server_configs.items():
            await self._connect(name, cfg)
        await self._discover_tools()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._stack is not None:
            await self._stack.__aexit__(exc_type, exc, tb)
            self._stack = None

    async def _connect(self, name: str, cfg: MCPServerConfig) -> None:
        # Inherit current env, then layer the server's own env on top.
        # Stdio MCP servers commonly need PATH and HOME from the parent.
        env = {**os.environ, **cfg.env}
        params = StdioServerParameters(command=cfg.command, args=cfg.args, env=env)
        assert self._stack is not None
        # Discard the server's stderr so its startup banner doesn't pollute our terminal.
        # MCP servers don't typically log anything actionable here; protocol output goes
        # over stdout. If you need to debug a failing server, remove the errlog override.
        errlog = self._stack.enter_context(open(os.devnull, "w"))
        read, write = await self._stack.enter_async_context(stdio_client(params, errlog=errlog))
        session = await self._stack.enter_async_context(ClientSession(read, write))
        await session.initialize()
        self._sessions[name] = session

    async def _discover_tools(self) -> None:
        for server_name, session in self._sessions.items():
            result = await session.list_tools()
            for tool in result.tools:
                self._tools.append(
                    ToolRef(
                        namespaced_name=f"{server_name}{NAMESPACE_SEP}{tool.name}",
                        server=server_name,
                        tool_name=tool.name,
                        description=tool.description or "",
                        input_schema=tool.inputSchema or {"type": "object", "properties": {}},
                    )
                )

    @property
    def tools(self) -> list[ToolRef]:
        return self._tools

    @property
    def server_names(self) -> list[str]:
        return list(self._sessions.keys())

    async def call(self, namespaced_name: str, arguments: dict[str, Any]) -> str:
        """Dispatch a tool call to the right server. Returns a flat string."""
        if NAMESPACE_SEP not in namespaced_name:
            raise ValueError(f"Tool name must be namespaced: {namespaced_name!r}")
        server, tool_name = namespaced_name.split(NAMESPACE_SEP, 1)
        session = self._sessions.get(server)
        if session is None:
            raise ValueError(f"Unknown MCP server: {server!r}")

        result = await session.call_tool(tool_name, arguments)

        parts: list[str] = []
        for item in result.content:
            text = getattr(item, "text", None)
            if text is not None:
                parts.append(text)
            else:
                parts.append(str(item))
        return "\n".join(parts) if parts else ""
