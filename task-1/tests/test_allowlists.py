from __future__ import annotations

import pytest

from hostel.config import BOOKING_TOOLS, KITCHEN_TOOLS
from hostel.context import GuestContext
from hostel.mcp_client import McpToolClient


class FakeSession:
    pass


def test_booking_cannot_call_kitchen_tool() -> None:
    client = McpToolClient(session=FakeSession(), allowlist=BOOKING_TOOLS)
    with pytest.raises(PermissionError, match="not on this specialist"):
        client.assert_allowed("get_menu_and_hours")
    with pytest.raises(PermissionError, match="not on this specialist"):
        client.assert_allowed("place_order")


def test_kitchen_cannot_call_booking_tool() -> None:
    client = McpToolClient(session=FakeSession(), allowlist=KITCHEN_TOOLS)
    with pytest.raises(PermissionError, match="not on this specialist"):
        client.assert_allowed("get_booking")
    with pytest.raises(PermissionError, match="not on this specialist"):
        client.assert_allowed("request_check_in_or_out")


def test_allowlists_are_disjoint() -> None:
    assert BOOKING_TOOLS.isdisjoint(KITCHEN_TOOLS)
