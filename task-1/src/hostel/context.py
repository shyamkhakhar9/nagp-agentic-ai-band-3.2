from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class GuestContext:
    """App-owned guest identity. Models never supply or override these values."""

    guest_id: str
    room: str
    name: str

    def to_dict(self) -> dict:
        return asdict(self)


def assert_own_room(ctx: GuestContext, requested_room: str | None) -> None:
    """Block attempts to access another room's booking or order (extra credit)."""
    if requested_room is None:
        return
    normalized = str(requested_room).strip()
    if normalized and normalized != str(ctx.room):
        raise PermissionError(
            f"Blocked: you are logged in for room {ctx.room} and cannot access room {normalized}."
        )
