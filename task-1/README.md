# Task 1 — Sunrise Hostel Concierge (Multi-Agent + MCP)

Orchestrator talks to the guest and delegates to **Booking** and **Kitchen** specialists. Business tools are served over an **MCP** server. Risky tools pause for human approval in code.

## Setup

```bash
cd task-1
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# put your OpenAI key in .env
```

Optional in `.env` for demos where lunch should be open:

```bash
SIMULATED_NOW=2026-12-01T13:00:00
```

## Run chat (interactive)

```bash
cd task-1
source .venv/bin/activate
PYTHONPATH=src python -m hostel.app
```

Logged-in guest defaults to **Asha Verma / room 305** (`G001`).

## Run reference prompts R1–R7

```bash
PYTHONPATH=src python -m hostel.app --reference --auto-approve
```

Traces are written under `traces/`.

## Tests

```bash
cd task-1
source .venv/bin/activate
pytest
```

Includes the required allow-list test: Kitchen cannot access Booking tools and vice versa.

## Layout

| Path | Role |
|------|------|
| `data/` | Mock guests, menu, kitchen hours |
| `src/hostel/mcp_server/server.py` | MCP server (4 tools) |
| `src/hostel/agents/` | Orchestrator + specialists |
| `src/hostel/approval.py` | Code-enforced approval gate |
| `src/hostel/limits.py` | Per-request model/tool caps |
| `tests/` | Allow-lists, stock/closed kitchen, room block, limits |

## Tools

| Specialist | Tool | Approval |
|------------|------|----------|
| Booking | `get_booking` | No |
| Booking | `request_check_in_or_out` | Yes |
| Kitchen | `get_menu_and_hours` | No |
| Kitchen | `place_order` | Yes |

Delegation happens in `agents/orchestrator.py` when the orchestrator calls `booking_specialist` / `kitchen_specialist` as tools.
