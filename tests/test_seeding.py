"""The sample dataset must be deterministic and valid."""

from __future__ import annotations

from datetime import date, timedelta

from momentum.config import VALID_CATEGORIES, VALID_STATUSES
from momentum.seeding import generate_sample_tasks


def test_seed_is_deterministic():
    first = generate_sample_tasks(days=30, seed=42)
    second = generate_sample_tasks(days=30, seed=42)
    assert [t["task_id"] for t in first] == [t["task_id"] for t in second]
    assert [t["title"] for t in first] == [t["title"] for t in second]


def test_seed_records_are_valid_and_within_window():
    today = date.today()
    tasks = generate_sample_tasks(days=60, seed=7, today=today)
    assert 50 <= len(tasks) <= 200

    earliest = today - timedelta(days=60)
    for task in tasks:
        assert task["category"] in VALID_CATEGORIES
        assert task["status"] in VALID_STATUSES
        created = date.fromisoformat(task["created_at"])
        assert earliest <= created <= today
        assert date.fromisoformat(task["due_date"]) >= created
        assert 0 <= task["estimated_hours"] <= 24
        assert 0 <= task["actual_hours"] <= 24
