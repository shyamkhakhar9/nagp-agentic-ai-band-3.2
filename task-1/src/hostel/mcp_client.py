from __future__ import annotations

import json
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import Tool

from hostel.context import GuestContext

SERVER_PATH = Path(__file__).resolve().parent / "mcp_server" / "server.py"
SRC_PATH = Path(__file__).resolve().parents[1]


class McpToolClient:
    """MCP client that loads tools from the Sunrise Hostel MCP server."""

    def __init__(self, session: ClientSession, allowlist: frozenset[str]) -> None:
        self.session = session
        self.allowlist = allowlist
        self._tools: list[Tool] = []

    async def refresh_tools(self) -> list[Tool]:
        result = await self.session.list_tools()
        # Code-level allow-list: specialist may only see its own tools.
        self._tools = [t for t in result.tools if t.name in self.allowlist]
        return self._tools

    @property
    def tools(self) -> list[Tool]:
        return self._tools

    def openai_tools(self) -> list[dict[str, Any]]:
        payloads: list[dict[str, Any]] = []
        for tool in self._tools:
            # mcp 2.x uses input_schema; older clients used inputSchema.
            schema = getattr(tool, "input_schema", None) or getattr(
                tool, "inputSchema", None
            ) or {"type": "object", "properties": {}}
            payloads.append(
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description or tool.name,
                        "parameters": schema,
                    },
                }
            )
        return payloads

    def assert_allowed(self, tool_name: str) -> None:
        if tool_name not in self.allowlist:
            raise PermissionError(
                f"Tool '{tool_name}' is not on this specialist's allow-list "
                f"{sorted(self.allowlist)}."
            )

    async def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> Any:
        self.assert_allowed(name)
        result = await self.session.call_tool(name, arguments or {})
        texts = []
        for block in result.content:
            text = getattr(block, "text", None)
            if text is not None:
                texts.append(text)
        raw = "\n".join(texts) if texts else ""
        try:
            return json.loads(raw) if raw else {"raw": raw}
        except json.JSONDecodeError:
            return {"raw": raw}


@asynccontextmanager
async def open_mcp_client(
    allowlist: frozenset[str],
    guest: GuestContext,
) -> AsyncIterator[McpToolClient]:
    """Spawn the MCP server over stdio and connect as a client."""
    env = os.environ.copy()
    env["HOSTEL_GUEST_ID"] = guest.guest_id
    env["HOSTEL_ROOM"] = guest.room
    env["HOSTEL_GUEST_NAME"] = guest.name
    # Keep PYTHONPATH so the subprocess can import `hostel`.
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{SRC_PATH}{os.pathsep}{existing}" if existing else str(SRC_PATH)
    )

    params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_PATH)],
        env=env,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            client = McpToolClient(session, allowlist=allowlist)
            await client.refresh_tools()
            yield client
