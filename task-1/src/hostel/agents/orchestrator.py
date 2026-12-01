from __future__ import annotations

import json
from typing import Any, Awaitable, Callable

from openai import OpenAI

from hostel.agents.base import SpecialistAgent
from hostel.agents.booking import BOOKING_SYSTEM_PROMPT
from hostel.agents.kitchen import KITCHEN_SYSTEM_PROMPT
from hostel.approval import ApprovalGate, ApprovalRequest
from hostel.config import (
    BOOKING_TOOLS,
    KITCHEN_TOOLS,
    OPENAI_API_KEY,
    OPENAI_MODEL,
)
from hostel.context import GuestContext
from hostel.limits import LimitExceeded, RequestLimits
from hostel.mcp_client import open_mcp_client

ApproveCallback = Callable[[ApprovalRequest], Awaitable[bool]]

ORCHESTRATOR_SYSTEM_PROMPT = """
You are the Sunrise Hostel concierge orchestrator.
You are the only agent that talks to the guest and keeps conversation history.

You have NO booking or kitchen business tools. You must delegate using:
- booking_specialist
- kitchen_specialist

Rules:
- For ANY booking or kitchen question, you MUST call the matching specialist tool(s).
  Do not answer booking/kitchen facts from memory or from the guest context alone.
- Write each delegated request as a complete instruction. Specialists do not see the chat.
- Delegate to one specialist, or both when a request spans booking and kitchen, then combine answers.
- Ask a clarifying question when the request is unclear or missing a required detail
  (for example what food to order, or whether they mean check-in vs checkout).
- Politely decline unrelated requests (weather, news, etc.) without calling specialists.
- When a specialist reports blocked=true or a PermissionError-style block, tell the guest
  clearly that access to another room was denied.
- Never claim an action happened unless a specialist result confirms it.
- Relay rejections plainly.
- Guest identity is already known to the app; do not ask for guest id or room number.
""".strip()


class Orchestrator:
    """Guest-facing agent that delegates to Booking and Kitchen specialists as tools."""

    def __init__(
        self,
        guest: GuestContext,
        ask_approval: ApproveCallback,
        client: OpenAI | None = None,
        model: str | None = None,
    ) -> None:
        self.guest = guest
        self.ask_approval = ask_approval
        self.client = client or OpenAI(api_key=OPENAI_API_KEY)
        self.model = model or OPENAI_MODEL
        self.history: list[dict[str, Any]] = [
            {"role": "system", "content": ORCHESTRATOR_SYSTEM_PROMPT},
            {
                "role": "system",
                "content": (
                    "Logged-in guest context (authoritative): "
                    + json.dumps(guest.to_dict())
                ),
            },
        ]

    def _specialist_tools_schema(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": "booking_specialist",
                    "description": (
                        "Delegate a complete booking instruction to the Booking specialist. "
                        "Use for room/dates/status and check-in/checkout."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "instruction": {
                                "type": "string",
                                "description": "Self-contained instruction for the Booking specialist.",
                            }
                        },
                        "required": ["instruction"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "kitchen_specialist",
                    "description": (
                        "Delegate a complete kitchen instruction to the Kitchen specialist. "
                        "Use for menu, stock, hours, and food orders."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "instruction": {
                                "type": "string",
                                "description": "Self-contained instruction for the Kitchen specialist.",
                            }
                        },
                        "required": ["instruction"],
                    },
                },
            },
        ]

    async def handle(self, user_message: str) -> str:
        self.history.append({"role": "user", "content": user_message})
        limits = RequestLimits()
        approval_gate = ApprovalGate()

        async with open_mcp_client(BOOKING_TOOLS, self.guest) as booking_mcp, open_mcp_client(
            KITCHEN_TOOLS, self.guest
        ) as kitchen_mcp:
            booking = SpecialistAgent(
                name="booking_specialist",
                system_prompt=BOOKING_SYSTEM_PROMPT,
                mcp=booking_mcp,
                guest=self.guest,
                limits=limits,
                approval_gate=approval_gate,
                ask_approval=self.ask_approval,
                client=self.client,
                model=self.model,
            )
            kitchen = SpecialistAgent(
                name="kitchen_specialist",
                system_prompt=KITCHEN_SYSTEM_PROMPT,
                mcp=kitchen_mcp,
                guest=self.guest,
                limits=limits,
                approval_gate=approval_gate,
                ask_approval=self.ask_approval,
                client=self.client,
                model=self.model,
            )

            while True:
                try:
                    limits.record_model_call("orchestrator")
                except LimitExceeded as exc:
                    text = str(exc)
                    self.history.append({"role": "assistant", "content": text})
                    return text

                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=self.history,
                    tools=self._specialist_tools_schema(),
                    tool_choice="auto",
                )
                choice = response.choices[0].message
                tool_calls = choice.tool_calls or []

                if not tool_calls:
                    text = (choice.content or "").strip() or "I am not sure how to help with that."
                    self.history.append({"role": "assistant", "content": text})
                    return text

                self.history.append(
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
                    instruction = str(args.get("instruction") or "").strip()

                    try:
                        limits.record_tool_call(name)
                        if name == "booking_specialist":
                            # Delegation happens here: orchestrator calls Booking as a tool.
                            result = await booking.run(instruction)
                        elif name == "kitchen_specialist":
                            # Delegation happens here: orchestrator calls Kitchen as a tool.
                            result = await kitchen.run(instruction)
                        else:
                            result = f"Unknown specialist tool: {name}"
                    except LimitExceeded as exc:
                        result = str(exc)
                    except Exception as exc:  # noqa: BLE001
                        result = f"Specialist error: {exc}"

                    self.history.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": result,
                        }
                    )
