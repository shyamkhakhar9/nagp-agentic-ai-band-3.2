from __future__ import annotations

import json
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

from hostel.config import DATA_DIR, get_simulated_now
from hostel.context import GuestContext, assert_own_room


class DataStore:
    """Load/mutate mock JSON files for guests, menu, and kitchen hours."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or DATA_DIR
        self._guests: list[dict[str, Any]] = self._read("guests.json")
        self._menu: list[dict[str, Any]] = self._read("menu.json")
        self._hours: dict[str, Any] = self._read("kitchen_hours.json")

    def _read(self, name: str) -> Any:
        path = self.data_dir / name
        with path.open(encoding="utf-8") as f:
            return json.load(f)

    def _write_guests(self) -> None:
        path = self.data_dir / "guests.json"
        with path.open("w", encoding="utf-8") as f:
            json.dump(self._guests, f, indent=2)
            f.write("\n")

    def _write_menu(self) -> None:
        path = self.data_dir / "menu.json"
        with path.open("w", encoding="utf-8") as f:
            json.dump(self._menu, f, indent=2)
            f.write("\n")

    def now(self) -> datetime:
        simulated = get_simulated_now()
        if simulated:
            return datetime.fromisoformat(simulated)
        return datetime.now()

    def get_guest_by_id(self, guest_id: str) -> dict[str, Any] | None:
        for guest in self._guests:
            if guest["id"] == guest_id:
                return deepcopy(guest)
        return None

    def get_guest_context(self, guest_id: str) -> GuestContext:
        guest = self.get_guest_by_id(guest_id)
        if not guest:
            raise ValueError(f"Guest {guest_id} not found")
        return GuestContext(
            guest_id=guest["id"],
            room=str(guest["room"]),
            name=guest["name"],
        )

    def get_booking(self, ctx: GuestContext, requested_room: str | None = None) -> dict[str, Any]:
        assert_own_room(ctx, requested_room)
        guest = self.get_guest_by_id(ctx.guest_id)
        if not guest:
            raise ValueError("Booking not found for the logged-in guest.")
        return {
            "guest_id": guest["id"],
            "name": guest["name"],
            "room": guest["room"],
            "check_in": guest["check_in"],
            "check_out": guest["check_out"],
            "status": guest["status"],
        }

    def request_check_in_or_out(
        self,
        ctx: GuestContext,
        action: str,
        requested_room: str | None = None,
        *,
        confirmed: bool = False,
    ) -> dict[str, Any]:
        assert_own_room(ctx, requested_room)
        action = action.strip().lower().replace(" ", "-")
        if action not in {"check-in", "checkout", "check-out"}:
            raise ValueError("Action must be 'check-in' or 'checkout'.")
        if action == "check-out":
            action = "checkout"

        guest = next((g for g in self._guests if g["id"] == ctx.guest_id), None)
        if not guest:
            raise ValueError("Booking not found for the logged-in guest.")

        status = guest["status"]
        if action == "check-in":
            if status == "checked-in":
                raise ValueError("Guest is already checked in.")
            if status == "checked-out":
                raise ValueError("Cannot check in a guest who has already checked out.")
            if status != "booked":
                raise ValueError(f"Check-in is not allowed from status '{status}'.")
            proposed_status = "checked-in"
        else:
            if status == "checked-out":
                raise ValueError("Guest is already checked out.")
            if status == "booked":
                raise ValueError("Cannot check out before check-in.")
            if status != "checked-in":
                raise ValueError(f"Checkout is not allowed from status '{status}'.")
            proposed_status = "checked-out"

        proposal = {
            "tool": "request_check_in_or_out",
            "action": action,
            "guest_id": guest["id"],
            "name": guest["name"],
            "room": guest["room"],
            "current_status": status,
            "proposed_status": proposed_status,
            "message": (
                f"Propose {action} for {guest['name']} in room {guest['room']} "
                f"({status} → {proposed_status})."
            ),
        }
        if not confirmed:
            return {"needs_approval": True, "proposal": proposal}

        guest["status"] = proposed_status
        self._write_guests()
        return {
            "needs_approval": False,
            "confirmed": True,
            "guest_id": guest["id"],
            "room": guest["room"],
            "status": guest["status"],
            "message": f"{action} completed. New status: {guest['status']}.",
        }

    def kitchen_is_open(self, when: datetime | None = None) -> dict[str, Any]:
        when = when or self.now()
        current = when.strftime("%H:%M")
        open_meals = []
        for meal, window in self._hours.items():
            if window["open"] <= current < window["close"]:
                open_meals.append(meal)
        return {
            "now": when.isoformat(timespec="seconds"),
            "is_open": bool(open_meals),
            "open_for": open_meals,
            "hours": deepcopy(self._hours),
        }

    def get_menu_and_hours(self) -> dict[str, Any]:
        status = self.kitchen_is_open()
        return {
            "kitchen": status,
            "menu": deepcopy(self._menu),
        }

    def place_order(
        self,
        ctx: GuestContext,
        item_names: list[str],
        requested_room: str | None = None,
        *,
        confirmed: bool = False,
    ) -> dict[str, Any]:
        assert_own_room(ctx, requested_room)
        if not item_names:
            raise ValueError("Order must include at least one menu item.")

        kitchen = self.kitchen_is_open()
        if not kitchen["is_open"]:
            raise ValueError(
                f"Kitchen is closed right now ({kitchen['now']}). "
                f"Hours: {json.dumps(kitchen['hours'])}."
            )

        resolved: list[dict[str, Any]] = []
        for raw_name in item_names:
            name = raw_name.strip().lower()
            item = next((m for m in self._menu if m["name"].lower() == name), None)
            if not item:
                raise ValueError(f"Menu item not found: {raw_name}")
            if item["stock"] <= 0:
                raise ValueError(f"'{item['name']}' is out of stock.")
            resolved.append(deepcopy(item))

        total = sum(i["price"] for i in resolved)
        proposal = {
            "tool": "place_order",
            "guest_id": ctx.guest_id,
            "room": ctx.room,
            "items": [{"id": i["id"], "name": i["name"], "price": i["price"]} for i in resolved],
            "total": total,
            "message": (
                f"Propose order to room {ctx.room}: "
                + ", ".join(i["name"] for i in resolved)
                + f" (total ₹{total})."
            ),
        }
        if not confirmed:
            return {"needs_approval": True, "proposal": proposal}

        for ordered in resolved:
            for menu_item in self._menu:
                if menu_item["id"] == ordered["id"]:
                    menu_item["stock"] -= 1
                    break
        self._write_menu()
        return {
            "needs_approval": False,
            "confirmed": True,
            "room": ctx.room,
            "items": proposal["items"],
            "total": total,
            "message": f"Order placed for room {ctx.room}. Total ₹{total}.",
        }
