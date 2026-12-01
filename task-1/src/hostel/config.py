from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
load_dotenv(ROOT / ".env")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

def get_simulated_now() -> str | None:
    """Optional pinned clock for kitchen-open checks (SIMULATED_NOW=2026-12-01T13:00:00)."""
    return os.getenv("SIMULATED_NOW") or None

# Default logged-in guest for the CLI / reference prompts (room 305).
DEFAULT_GUEST_ID = "G001"
DEFAULT_ROOM = "305"

# Tools that must pause for human approval (enforced in code, not only prompt).
APPROVAL_REQUIRED_TOOLS: frozenset[str] = frozenset(
    {
        "request_check_in_or_out",
        "place_order",
    }
)

BOOKING_TOOLS: frozenset[str] = frozenset(
    {
        "get_booking",
        "request_check_in_or_out",
    }
)

KITCHEN_TOOLS: frozenset[str] = frozenset(
    {
        "get_menu_and_hours",
        "place_order",
    }
)

# Per-request limits: model calls are capped per agent; tool calls capped per tool name
# (including specialist tools like booking_specialist / kitchen_specialist).
MAX_MODEL_CALLS_PER_AGENT = 8
MAX_TOOL_CALLS_PER_REQUEST = 6
