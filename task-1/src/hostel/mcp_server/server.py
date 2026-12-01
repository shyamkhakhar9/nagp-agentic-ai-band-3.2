from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

# Ensure `hostel` is importable when launched as a stdio subprocess.
SRC = Path(__file__).resolve().parents[2]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from mcp.server.mcpserver import MCPServer

from hostel.context import GuestContext
from hostel.tools.registry import ToolRegistry

mcp = MCPServer("sunrise-hostel-tools")
registry = ToolRegistry()


def _refresh_guest_context_from_env() -> None:
    guest_id = os.environ.get("HOSTEL_GUEST_ID")
    room = os.environ.get("HOSTEL_ROOM")
    name = os.environ.get("HOSTEL_GUEST_NAME", "Guest")
    if guest_id and room:
        registry.set_guest_context(GuestContext(guest_id=guest_id, room=room, name=name))


def set_runtime_context(ctx: GuestContext) -> None:
    registry.set_guest_context(ctx)


def _dump(result: dict[str, Any]) -> str:
    return json.dumps(result, ensure_ascii=True)


def _run(fn, **kwargs) -> str:
    _refresh_guest_context_from_env()
    try:
        return _dump(fn(**kwargs))
    except PermissionError as exc:
        return _dump({"error": str(exc), "blocked": True})
    except ValueError as exc:
        return _dump({"error": str(exc)})
    except Exception as exc:  # noqa: BLE001
        return _dump({"error": f"Unexpected tool error: {exc}"})


@mcp.tool()
def get_booking(requested_room: str | None = None) -> str:
    """Show the logged-in guest's own room, dates and booking status. Read-only."""
    return _run(registry.get_booking, requested_room=requested_room)


@mcp.tool()
def request_check_in_or_out(
    action: str,
    requested_room: str | None = None,
    confirmed: bool = False,
) -> str:
    """Request check-in or checkout for the logged-in guest. Risky; needs human approval."""
    return _run(
        registry.request_check_in_or_out,
        action=action,
        requested_room=requested_room,
        confirmed=confirmed,
    )


@mcp.tool()
def get_menu_and_hours() -> str:
    """Show menu items (price, allergens, stock) and whether the kitchen is open now."""
    return _run(registry.get_menu_and_hours)


@mcp.tool()
def place_order(
    item_names: list[str],
    requested_room: str | None = None,
    confirmed: bool = False,
) -> str:
    """Place a food order for the logged-in guest's room. Risky; needs human approval."""
    return _run(
        registry.place_order,
        item_names=item_names,
        requested_room=requested_room,
        confirmed=confirmed,
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
