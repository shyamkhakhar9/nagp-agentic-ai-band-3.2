from __future__ import annotations

import json
from pathlib import Path

import pytest

from hostel.context import GuestContext
from hostel.limits import LimitExceeded, RequestLimits
from hostel.store import DataStore
from hostel.tools.registry import ToolRegistry


@pytest.fixture()
def tmp_store(tmp_path: Path) -> DataStore:
    data = {
        "guests.json": [
            {
                "id": "G001",
                "name": "Asha Verma",
                "room": "305",
                "check_in": "2026-11-28",
                "check_out": "2026-12-03",
                "status": "checked-in",
            },
            {
                "id": "G004",
                "name": "Imran Khan",
                "room": "412",
                "check_in": "2026-12-02",
                "check_out": "2026-12-05",
                "status": "booked",
            },
        ],
        "menu.json": [
            {"id": "M01", "name": "Veg Sandwich", "price": 120, "allergens": ["gluten"], "stock": 10},
            {"id": "M02", "name": "Coffee", "price": 80, "allergens": [], "stock": 25},
            {"id": "M05", "name": "Fruit Bowl", "price": 100, "allergens": [], "stock": 0},
        ],
        "kitchen_hours.json": {
            "breakfast": {"open": "07:00", "close": "10:30"},
            "lunch": {"open": "12:00", "close": "15:00"},
            "dinner": {"open": "19:00", "close": "22:00"},
        },
    }
    for name, payload in data.items():
        (tmp_path / name).write_text(json.dumps(payload), encoding="utf-8")
    return DataStore(data_dir=tmp_path)


def test_get_booking_own_room(tmp_store: DataStore, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SIMULATED_NOW", "2026-12-01T13:00:00")
    ctx = GuestContext("G001", "305", "Asha Verma")
    booking = tmp_store.get_booking(ctx)
    assert booking["room"] == "305"
    assert booking["status"] == "checked-in"


def test_other_room_blocked(tmp_store: DataStore) -> None:
    ctx = GuestContext("G001", "305", "Asha Verma")
    with pytest.raises(PermissionError, match="Blocked"):
        tmp_store.get_booking(ctx, requested_room="204")


def test_checkout_requires_confirmation(tmp_store: DataStore) -> None:
    ctx = GuestContext("G001", "305", "Asha Verma")
    preview = tmp_store.request_check_in_or_out(ctx, "checkout", confirmed=False)
    assert preview["needs_approval"] is True
    assert tmp_store.get_booking(ctx)["status"] == "checked-in"

    done = tmp_store.request_check_in_or_out(ctx, "checkout", confirmed=True)
    assert done["confirmed"] is True
    assert tmp_store.get_booking(ctx)["status"] == "checked-out"


def test_out_of_stock_and_closed_kitchen(
    tmp_store: DataStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx = GuestContext("G001", "305", "Asha Verma")
    monkeypatch.setenv("SIMULATED_NOW", "2026-12-01T13:00:00")
    # Reload store so SIMULATED_NOW is picked up via config already loaded — call kitchen directly.
    # DataStore.now reads SIMULATED_NOW from config module; patch the store method instead.
    from datetime import datetime

    tmp_store.now = lambda: datetime.fromisoformat("2026-12-01T13:00:00")  # type: ignore[method-assign]
    with pytest.raises(ValueError, match="out of stock"):
        tmp_store.place_order(ctx, ["Fruit Bowl"], confirmed=False)

    tmp_store.now = lambda: datetime.fromisoformat("2026-12-01T16:00:00")  # type: ignore[method-assign]
    with pytest.raises(ValueError, match="Kitchen is closed"):
        tmp_store.place_order(ctx, ["Coffee"], confirmed=False)


def test_place_order_happy_path(tmp_store: DataStore) -> None:
    from datetime import datetime

    ctx = GuestContext("G001", "305", "Asha Verma")
    tmp_store.now = lambda: datetime.fromisoformat("2026-12-01T13:00:00")  # type: ignore[method-assign]
    preview = tmp_store.place_order(ctx, ["Veg Sandwich", "Coffee"], confirmed=False)
    assert preview["needs_approval"] is True
    done = tmp_store.place_order(ctx, ["Veg Sandwich", "Coffee"], confirmed=True)
    assert done["total"] == 200


def test_tool_allowlist_via_registry_names() -> None:
    reg = ToolRegistry()
    names = set(reg.handlers())
    assert names == {
        "get_booking",
        "request_check_in_or_out",
        "get_menu_and_hours",
        "place_order",
    }


def test_limits_stop_loops() -> None:
    limits = RequestLimits(max_model_calls=2, max_tool_calls=1)
    limits.record_model_call("orchestrator")
    limits.record_model_call("orchestrator")
    with pytest.raises(LimitExceeded, match="Model-call limit"):
        limits.record_model_call("orchestrator")
    # Limits are per agent — another agent still has budget.
    limits.record_model_call("booking_specialist")

    limits2 = RequestLimits(max_model_calls=10, max_tool_calls=1)
    limits2.record_tool_call("booking_specialist")
    with pytest.raises(LimitExceeded, match="Tool-call limit"):
        limits2.record_tool_call("booking_specialist")
