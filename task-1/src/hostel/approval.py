from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from hostel.config import APPROVAL_REQUIRED_TOOLS


@dataclass
class ApprovalRequest:
    tool_name: str
    arguments: dict[str, Any]
    proposal: dict[str, Any]

    @property
    def summary(self) -> str:
        return str(self.proposal.get("message") or self.proposal)


class ApprovalGate:
    """Code-enforced human approval. System prompt alone is not enough."""

    def __init__(self, required_tools: frozenset[str] | None = None) -> None:
        self.required_tools = required_tools or APPROVAL_REQUIRED_TOOLS
        self._approved_keys: set[str] = set()

    def requires_approval(self, tool_name: str) -> bool:
        return tool_name in self.required_tools

    def _key(self, tool_name: str, arguments: dict[str, Any]) -> str:
        # Stable-ish key so a resume can execute the same proposed call once.
        items = tuple(sorted((k, repr(v)) for k, v in arguments.items() if k != "confirmed"))
        return f"{tool_name}:{items}"

    def is_approved(self, tool_name: str, arguments: dict[str, Any]) -> bool:
        return self._key(tool_name, arguments) in self._approved_keys

    def approve(self, tool_name: str, arguments: dict[str, Any]) -> None:
        self._approved_keys.add(self._key(tool_name, arguments))

    def reject_message(self, tool_name: str) -> str:
        return f"Guest rejected the proposed action for tool '{tool_name}'. No change was made."
