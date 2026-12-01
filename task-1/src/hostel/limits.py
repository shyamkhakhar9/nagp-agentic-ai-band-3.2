from __future__ import annotations

from collections import defaultdict

from hostel.config import MAX_MODEL_CALLS_PER_AGENT, MAX_TOOL_CALLS_PER_REQUEST


class LimitExceeded(RuntimeError):
    pass


class RequestLimits:
    """Caps model calls per agent and per-tool calls for one guest request."""

    def __init__(
        self,
        max_model_calls: int = MAX_MODEL_CALLS_PER_AGENT,
        max_tool_calls: int = MAX_TOOL_CALLS_PER_REQUEST,
    ) -> None:
        self.max_model_calls = max_model_calls
        self.max_tool_calls = max_tool_calls
        self.model_calls: dict[str, int] = defaultdict(int)
        self.tool_calls: dict[str, int] = defaultdict(int)

    def record_model_call(self, agent_name: str) -> None:
        self.model_calls[agent_name] += 1
        if self.model_calls[agent_name] > self.max_model_calls:
            raise LimitExceeded(
                f"Model-call limit reached for {agent_name} "
                f"({self.max_model_calls} per request)."
            )

    def record_tool_call(self, tool_name: str) -> None:
        self.tool_calls[tool_name] += 1
        if self.tool_calls[tool_name] > self.max_tool_calls:
            raise LimitExceeded(
                f"Tool-call limit reached for '{tool_name}' "
                f"({self.max_tool_calls} per request)."
            )
