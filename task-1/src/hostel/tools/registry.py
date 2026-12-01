from __future__ import annotations

import json
from typing import Any, Callable

from hostel.context import GuestContext
from hostel.store import DataStore

ToolHandler = Callable[..., dict[str, Any]]


class ToolRegistry:
    """In-process tool handlers. MCP server and allow-list tests share this registry."""

    def __init__(self, store: DataStore | None = None) -> None:
        self.store = store or DataStore()
        self._guest_ctx: GuestContext | None = None

    def set_guest_context(self, ctx: GuestContext) -> None:
        self._guest_ctx = ctx

    def require_ctx(self) -> GuestContext:
        if self._guest_ctx is None:
            raise RuntimeError("Guest context is not set on the tool registry.")
        return self._guest_ctx

    def get_booking(self, requested_room: str | None = None) -> dict[str, Any]:
        """Show the logged-in guest's room, dates, and status. No approval needed."""
        return self.store.get_booking(self.require_ctx(), requested_room)

    def request_check_in_or_out(
        self,
        action: str,
        requested_room: str | None = None,
        confirmed: bool = False,
    ) -> dict[str, Any]:
        """Request check-in or checkout for the logged-in guest. Requires human approval."""
        return self.store.request_check_in_or_out(
            self.require_ctx(),
            action=action,
            requested_room=requested_room,
            confirmed=confirmed,
        )

    def get_menu_and_hours(self) -> dict[str, Any]:
        """Show menu, stock, allergens, and whether the kitchen is open now. No approval needed."""
        return self.store.get_menu_and_hours()

    def place_order(
        self,
        item_names: list[str] | str,
        requested_room: str | None = None,
        confirmed: bool = False,
    ) -> dict[str, Any]:
        """Place a kitchen order for the logged-in guest's room. Requires human approval."""
        if isinstance(item_names, str):
            # Models sometimes pass a single string or JSON list string.
            text = item_names.strip()
            if text.startswith("["):
                item_names = json.loads(text)
            else:
                item_names = [part.strip() for part in text.split(",") if part.strip()]
        return self.store.place_order(
            self.require_ctx(),
            item_names=list(item_names),
            requested_room=requested_room,
            confirmed=confirmed,
        )

    def handlers(self) -> dict[str, ToolHandler]:
        return {
            "get_booking": self.get_booking,
            "request_check_in_or_out": self.request_check_in_or_out,
            "get_menu_and_hours": self.get_menu_and_hours,
            "place_order": self.place_order,
        }
