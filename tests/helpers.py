"""Small helpers shared by the test modules."""

from __future__ import annotations

from datetime import date, timedelta


def make_payload(**overrides):
    """A valid task payload that individual tests can override."""

    today = date.today()
    payload = {
        "title": "Write capstone report",
        "description": "Summarise design, results and testing.",
        "category": "Study",
        "due_date": (today + timedelta(days=5)).isoformat(),
        "created_at": (today - timedelta(days=1)).isoformat(),
        "estimated_hours": 2.0,
        "tags": ["capstone", "report"],
    }
    payload.update(overrides)
    return payload
