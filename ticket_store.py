"""
Persistence for the historical ticket "database" (starter_kit/data/tickets.json).

Every new ticket a user submits through the CLI or dashboard gets appended here
as an open (unresolved) ticket, so it becomes part of the searchable history for
future tickets -- the assistant's corpus grows as it's used, instead of staying
frozen at the 40 seed tickets.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

_ID_PATTERN = re.compile(r"^T-(\d+)$")


def _next_ticket_id(tickets: list[dict]) -> str:
    existing = [int(m.group(1)) for t in tickets if (m := _ID_PATTERN.match(t.get("ticket_id", "")))]
    return f"T-{(max(existing) + 1) if existing else 1001}"


def append_new_ticket(new_ticket: dict, historical_path: str | Path) -> dict:
    """Append a user-submitted ticket to the historical dataset and return the stored record.

    The ticket is saved with status "open" and no resolution_notes, since it
    hasn't been resolved yet -- it's searchable immediately (as an unresolved
    precedent) and can be updated later once an agent resolves it.
    """
    historical_path = Path(historical_path)
    with open(historical_path, encoding="utf-8") as f:
        data = json.load(f)

    tickets = data.setdefault("tickets", [])
    record = {
        "ticket_id": _next_ticket_id(tickets),
        "category": new_ticket.get("category", "uncategorized"),
        "subject": new_ticket.get("subject", ""),
        "description": new_ticket.get("description", ""),
        "resolution_notes": new_ticket.get("resolution_notes", ""),
        "tags": new_ticket.get("tags", []),
        "created_at": date.today().isoformat(),
        "status": new_ticket.get("status", "open"),
    }
    tickets.append(record)

    with open(historical_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")

    return record
