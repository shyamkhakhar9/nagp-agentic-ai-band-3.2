from __future__ import annotations

import json
from typing import Any, Awaitable, Callable

from openai import OpenAI

from hostel.approval import ApprovalGate, ApprovalRequest
from hostel.config import OPENAI_API_KEY, OPENAI_MODEL
from hostel.context import GuestContext
from hostel.limits import LimitExceeded, RequestLimits
from hostel.mcp_client import McpToolClient

ApproveCallback = Callable[[ApprovalRequest], Awaitable[bool]]


class SpecialistAgent:
    """LLM agent that only uses MCP tools on its allow-list, with limits + approval."""

    def __init__(
        self,
        name: str,
        system_prompt: str,
        mcp: McpToolClient,
        guest: GuestContext,
        limits: RequestLimits,
        approval_gate: ApprovalGate,
        ask_approval: ApproveCallback,
        client: OpenAI | None = None,
        model: str | None = None,
    ) -> None:
        self.name = name
        self.system_prompt = system_prompt
        self.mcp = mcp
        self.guest = guest
        self.limits = limits
        self.approval_gate = approval_gate
        self.ask_approval = ask_approval
        self.client = client or OpenAI(api_key=OPENAI_API_KEY)
        self.model = model or OPENAI_MODEL

    async def run(self, instruction: str) -> str:
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": (
                    f"Guest context (authoritative, never invent or override): "
                    f"{json.dumps(self.guest.to_dict())}\n\n"
                    f"Instruction from orchestrator:\n{instruction}"
                ),
            },
        ]
        tools = self.mcp.openai_tools()
        used_a_tool = False

        while True:
            try:
                self.limits.record_model_call(self.name)
            except LimitExceeded as exc:
                return str(exc)

            # Force a first tool call so specialists cannot skip MCP reads.
            # Prefer the read tool when present (booking/kitchen), then auto.
            if tools and not used_a_tool:
                preferred = None
                names = {t["function"]["name"] for t in tools}
                if "get_booking" in names:
                    preferred = "get_booking"
                elif "get_menu_and_hours" in names:
                    preferred = "get_menu_and_hours"
                tool_choice: Any = (
                    {"type": "function", "function": {"name": preferred}}
                    if preferred
                    else "required"
                )
            elif tools:
                tool_choice = "auto"
            else:
                tool_choice = None

            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=tools or None,
                tool_choice=tool_choice,
            )
            choice = response.choices[0].message
            tool_calls = choice.tool_calls or []

            if not tool_calls:
                return (choice.content or "").strip() or (
                    f"{self.name} produced an empty reply."
                )

            used_a_tool = True
            messages.append(
                {
                    "role": "assistant",
                    "content": choice.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments or "{}",
                            },
                        }
                        for tc in tool_calls
                    ],
                }
            )

            for tc in tool_calls:
                name = tc.function.name
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}

                # Never trust model-supplied identity; strip if present.
                args.pop("guest_id", None)
                args.pop("room", None)

                try:
                    self.limits.record_tool_call(name)
                    self.mcp.assert_allowed(name)
                    result = await self._invoke_with_approval(name, args)
                    payload = json.dumps(result, ensure_ascii=True)
                except LimitExceeded as exc:
                    payload = str(exc)
                except Exception as exc:  # noqa: BLE001 - surface tool errors to the model
                    payload = json.dumps({"error": str(exc)}, ensure_ascii=True)

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": payload,
                    }
                )

    async def _invoke_with_approval(self, name: str, args: dict[str, Any]) -> Any:
        if not self.approval_gate.requires_approval(name):
            return await self.mcp.call_tool(name, args)

        # First call without confirmed — get proposal from tool / or force preview.
        preview_args = dict(args)
        preview_args["confirmed"] = False
        preview = await self.mcp.call_tool(name, preview_args)

        if isinstance(preview, dict) and preview.get("needs_approval"):
            proposal = preview.get("proposal") or preview
        else:
            proposal = preview if isinstance(preview, dict) else {"message": str(preview)}

        request = ApprovalRequest(tool_name=name, arguments=args, proposal=proposal)
        approved = await self.ask_approval(request)
        if not approved:
            return {
                "confirmed": False,
                "rejected": True,
                "message": self.approval_gate.reject_message(name),
            }

        self.approval_gate.approve(name, args)
        final_args = dict(args)
        final_args["confirmed"] = True
        return await self.mcp.call_tool(name, final_args)
