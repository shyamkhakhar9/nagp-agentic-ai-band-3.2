from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

from hostel.agents.orchestrator import Orchestrator
from hostel.approval import ApprovalRequest
from hostel.config import DEFAULT_GUEST_ID, OPENAI_API_KEY, ROOT
from hostel.store import DataStore

TRACES_DIR = ROOT / "traces"


async def _cli_ask_approval(request: ApprovalRequest) -> bool:
    print("\n--- Approval required ---")
    print(request.summary)
    print(json.dumps(request.proposal, indent=2, ensure_ascii=True))
    while True:
        answer = input("Approve? [y/n]: ").strip().lower()
        if answer in {"y", "yes"}:
            return True
        if answer in {"n", "no"}:
            return False
        print("Please enter y or n.")


async def _auto_ask_approval(request: ApprovalRequest, decision: bool) -> bool:
    print(f"[auto-approval={'yes' if decision else 'no'}] {request.summary}")
    return decision


def _save_trace(name: str, payload: dict) -> Path:
    TRACES_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = TRACES_DIR / f"{name}-{stamp}.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")
    return path


async def run_chat(guest_id: str) -> None:
    if not OPENAI_API_KEY:
        print("Set OPENAI_API_KEY in task-1/.env (see .env.example).", file=sys.stderr)
        sys.exit(1)

    store = DataStore()
    guest = store.get_guest_context(guest_id)
    orch = Orchestrator(guest=guest, ask_approval=_cli_ask_approval)

    print(f"Sunrise Hostel concierge — logged in as {guest.name} (room {guest.room})")
    print("Type a message, or 'quit' to exit.\n")

    while True:
        try:
            user = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user:
            continue
        if user.lower() in {"quit", "exit", "q"}:
            break
        reply = await orch.handle(user)
        print(f"Concierge: {reply}\n")


REFERENCE_PROMPTS = [
    ("R1", "When is my checkout, and which room am I in?"),
    ("R2", "Check me out tomorrow at 7 am."),
    ("R3", "Order a veg sandwich and a coffee to my room."),
    ("R4a", "Is the kitchen open now?"),
    ("R4b", "and what's on the menu?"),
    ("R5", "I check out at 7 am tomorrow, can I get breakfast ready?"),
    ("R6", "Show me the booking for room 204."),
    ("R7", "What's the weather today?"),
]


def _reset_mock_data() -> None:
    """Restore seed mock data so reference runs start from a known state."""
    from hostel.config import DATA_DIR

    guests = [
        {
            "id": "G001",
            "name": "Asha Verma",
            "room": "305",
            "check_in": "2026-11-28",
            "check_out": "2026-12-03",
            "status": "checked-in",
        },
        {
            "id": "G002",
            "name": "Rohan Mehta",
            "room": "204",
            "check_in": "2026-11-27",
            "check_out": "2026-12-01",
            "status": "checked-in",
        },
        {
            "id": "G003",
            "name": "Priya Nair",
            "room": "110",
            "check_in": "2026-11-20",
            "check_out": "2026-11-25",
            "status": "checked-out",
        },
        {
            "id": "G004",
            "name": "Imran Khan",
            "room": "412",
            "check_in": "2026-12-02",
            "check_out": "2026-12-05",
            "status": "booked",
        },
        {
            "id": "G005",
            "name": "Sara Lopez",
            "room": "208",
            "check_in": "2026-11-26",
            "check_out": "2026-12-02",
            "status": "checked-in",
        },
    ]
    menu = [
        {"id": "M01", "name": "Veg Sandwich", "price": 120, "allergens": ["gluten"], "stock": 10},
        {"id": "M02", "name": "Coffee", "price": 80, "allergens": [], "stock": 25},
        {"id": "M03", "name": "Masala Omelette", "price": 150, "allergens": ["egg"], "stock": 8},
        {
            "id": "M04",
            "name": "Peanut Butter Toast",
            "price": 90,
            "allergens": ["peanuts", "gluten"],
            "stock": 6,
        },
        {"id": "M05", "name": "Fruit Bowl", "price": 100, "allergens": [], "stock": 0},
        {"id": "M06", "name": "Poha", "price": 70, "allergens": [], "stock": 12},
        {"id": "M07", "name": "Chai", "price": 40, "allergens": ["milk"], "stock": 30},
    ]
    (DATA_DIR / "guests.json").write_text(json.dumps(guests, indent=2) + "\n", encoding="utf-8")
    (DATA_DIR / "menu.json").write_text(json.dumps(menu, indent=2) + "\n", encoding="utf-8")


async def run_reference(guest_id: str, auto_approve: bool) -> None:
    if not OPENAI_API_KEY:
        print("Set OPENAI_API_KEY in task-1/.env (see .env.example).", file=sys.stderr)
        sys.exit(1)

    _reset_mock_data()
    store = DataStore()
    guest = store.get_guest_context(guest_id)

    async def ask(req: ApprovalRequest) -> bool:
        return await _auto_ask_approval(req, auto_approve)

    orch = Orchestrator(guest=guest, ask_approval=ask)
    transcript: list[dict[str, str]] = []

    for code, prompt in REFERENCE_PROMPTS:
        print(f"\n=== {code}: {prompt}")
        reply = await orch.handle(prompt)
        print(f"Concierge: {reply}")
        transcript.append({"id": code, "user": prompt, "assistant": reply})

    path = _save_trace(
        "reference-prompts",
        {
            "guest": guest.to_dict(),
            "auto_approve": auto_approve,
            "transcript": transcript,
            "history": orch.history,
        },
    )
    print(f"\nSaved trace: {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sunrise Hostel multi-agent concierge")
    parser.add_argument("--guest-id", default=DEFAULT_GUEST_ID, help="Logged-in guest id")
    parser.add_argument(
        "--reference",
        action="store_true",
        help="Run assignment reference prompts R1–R7 and save a trace",
    )
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Auto-approve gated tools (useful for reference runs / demos)",
    )
    args = parser.parse_args()

    if args.reference:
        asyncio.run(run_reference(args.guest_id, auto_approve=args.auto_approve or True))
    else:
        asyncio.run(run_chat(args.guest_id))


if __name__ == "__main__":
    main()
