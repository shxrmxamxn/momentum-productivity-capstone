"""Valid, invalid and boundary checks for field validation and priority rules."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from momentum.exceptions import ValidationError
from momentum.validators import suggest_priority, validate_task_payload
from tests.helpers import make_payload


def test_valid_payload_is_normalised():
    clean = validate_task_payload(make_payload())
    assert clean["status"] == "Pending"
    assert clean["priority"] in ("Critical", "High", "Medium", "Low")
    assert clean["priority_source"] == "auto"
    assert clean["tags"] == ["capstone", "report"]


def test_empty_title_is_rejected():
    with pytest.raises(ValidationError, match="title cannot be empty"):
        validate_task_payload(make_payload(title="   "))


def test_impossible_date_is_rejected():
    with pytest.raises(ValidationError, match="due_date"):
        validate_task_payload(make_payload(due_date="2026-02-30"))


def test_due_before_created_is_rejected():
    payload = make_payload(
        created_at="2026-01-10",
        due_date="2026-01-05",
    )
    with pytest.raises(ValidationError, match="earlier than created_at"):
        validate_task_payload(payload)


def test_hours_above_range_is_rejected():
    with pytest.raises(ValidationError, match="between 0 and 24"):
        validate_task_payload(make_payload(estimated_hours=25))


def test_negative_hours_is_rejected():
    with pytest.raises(ValidationError, match="between 0 and 24"):
        validate_task_payload(make_payload(estimated_hours=-1))


@pytest.mark.parametrize("hours", [0, 24])
def test_hour_boundaries_are_accepted(hours):
    clean = validate_task_payload(make_payload(estimated_hours=hours))
    assert clean["estimated_hours"] == float(hours)


def test_unknown_category_is_rejected():
    with pytest.raises(ValidationError, match="category must be one of"):
        validate_task_payload(make_payload(category="Hobby"))


def test_unknown_status_is_rejected():
    with pytest.raises(ValidationError, match="status must be one of"):
        validate_task_payload(make_payload(status="Blocked"))


def test_tags_are_trimmed_and_deduplicated():
    clean = validate_task_payload(make_payload(tags="exam, exam , revision"))
    assert clean["tags"] == ["exam", "revision"]


def test_too_many_tags_are_rejected():
    with pytest.raises(ValidationError, match="At most 6 tags"):
        validate_task_payload(make_payload(tags=["a", "b", "c", "d", "e", "f", "g"]))


def test_priority_rule_marks_urgent_effortful_work_critical():
    priority, score, _ = suggest_priority("Work", date.today().isoformat(), 8)
    assert priority == "Critical"
    assert score == 9


def test_priority_rule_marks_distant_personal_task_low():
    due = (date.today() + timedelta(days=30)).isoformat()
    priority, score, _ = suggest_priority("Personal", due, 1)
    assert priority == "Low"
    assert score == 1


def test_completed_status_stamps_completion_date():
    clean = validate_task_payload(make_payload(status="Completed"))
    assert clean["completed_at"] == clean["created_at"]


def test_pending_status_clears_completion_date():
    clean = validate_task_payload(
        make_payload(status="Pending", completed_at="2026-01-01")
    )
    assert clean["completed_at"] is None


def test_manual_priority_is_preserved():
    clean = validate_task_payload(
        make_payload(priority_source="manual", priority="Critical", due_date="2099-01-01")
    )
    assert clean["priority"] == "Critical"
    assert clean["priority_source"] == "manual"


def test_invalid_task_id_format_is_rejected():
    with pytest.raises(ValidationError, match="T-0001"):
        validate_task_payload(make_payload(task_id="ABC-12"))
