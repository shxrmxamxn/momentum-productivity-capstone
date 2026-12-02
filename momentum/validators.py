"""Field-level validation and the automatic priority scoring rule."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .config import (
    CATEGORY_WEIGHTS,
    DATE_FORMAT,
    DESCRIPTION_MAX,
    HOURS_MAX,
    HOURS_MIN,
    MAX_TAGS,
    NOTES_MAX,
    PRIORITY_THRESHOLDS,
    TITLE_MAX,
    VALID_CATEGORIES,
    VALID_PRIORITIES,
    VALID_PRIORITY_SOURCES,
    VALID_STATUSES,
)
from .exceptions import ValidationError

TASK_ID_PATTERN = re.compile(r"^T-\d{4}$")


def parse_date(value: Any, field_name: str = "date") -> date:
    """Parse a strict ``YYYY-MM-DD`` date, raising :class:`ValidationError`."""

    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} is required (format YYYY-MM-DD).")
    try:
        return datetime.strptime(value.strip(), DATE_FORMAT).date()
    except ValueError as exc:
        raise ValidationError(
            f"{field_name} must be a real date in YYYY-MM-DD format; got '{value}'."
        ) from exc


def validate_text(
    value: Any,
    field_name: str,
    *,
    required: bool = True,
    max_length: int = 255,
) -> str:
    """Trim and validate a free-text field."""

    if value is None:
        value = ""
    text = str(value).strip()
    if required and not text:
        raise ValidationError(f"{field_name} cannot be empty.")
    if len(text) > max_length:
        raise ValidationError(
            f"{field_name} cannot exceed {max_length} characters (got {len(text)})."
        )
    return text


def validate_choice(value: Any, choices: Sequence[str], field_name: str) -> str:
    """Ensure ``value`` is one of the permitted options."""

    text = str(value).strip() if value is not None else ""
    if text not in choices:
        allowed = ", ".join(choices)
        raise ValidationError(f"{field_name} must be one of: {allowed} (got '{text}').")
    return text


def validate_hours(value: Any, field_name: str, *, default: float = 0.0) -> float:
    """Validate a non-negative hour value within the configured range."""

    if value in (None, ""):
        return float(default)
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field_name} must be a number; got '{value}'.") from exc
    if number != number or number in (float("inf"), float("-inf")):
        raise ValidationError(f"{field_name} must be a finite number.")
    if not HOURS_MIN <= number <= HOURS_MAX:
        raise ValidationError(
            f"{field_name} must be between {HOURS_MIN:g} and {HOURS_MAX:g}; got {number:g}."
        )
    return round(number, 2)


def validate_tags(value: Any) -> List[str]:
    """Normalise tags: trim, drop blanks, deduplicate, enforce the limit."""

    if value is None or value == "":
        return []
    if isinstance(value, str):
        raw: Iterable[Any] = value.split(",")
    elif isinstance(value, (list, tuple, set)):
        raw = value
    else:
        raise ValidationError("tags must be a comma-separated string or a list.")

    result: List[str] = []
    for item in raw:
        tag = str(item).strip()
        if tag and tag not in result:
            result.append(tag)
    if len(result) > MAX_TAGS:
        raise ValidationError(f"At most {MAX_TAGS} tags are allowed (got {len(result)}).")
    return result


def suggest_priority(
    category: str,
    due_date: str,
    estimated_hours: float,
    *,
    created_at: Optional[str] = None,
    today: Optional[date] = None,
) -> Tuple[str, int, str]:
    """Return ``(priority, score, explanation)`` from the documented rule.

    Score = urgency (0-5) + category importance (0-3) + effort (0-1).
    Thresholds: >=7 Critical, >=5 High, >=3 Medium, else Low.
    """

    due = parse_date(due_date, "due_date")
    reference = today or date.today()
    if created_at:
        parse_date(created_at, "created_at")  # validate the date as part of the rule
    days_left = (due - reference).days

    if days_left <= 0:
        urgency, urgency_note = 5, "due now/overdue"
    elif days_left <= 2:
        urgency, urgency_note = 4, "due within 2 days"
    elif days_left <= 5:
        urgency, urgency_note = 3, "due within 5 days"
    elif days_left <= 10:
        urgency, urgency_note = 2, "due within 10 days"
    elif days_left <= 20:
        urgency, urgency_note = 1, "due within 20 days"
    else:
        urgency, urgency_note = 0, "due later"

    importance = CATEGORY_WEIGHTS.get(category, 1)
    effort = 1 if float(estimated_hours) >= 8 else 0
    score = urgency + importance + effort

    priority = next(label for minimum, label in PRIORITY_THRESHOLDS if score >= minimum)
    explanation = (
        f"urgency={urgency} ({urgency_note}) + importance={importance} "
        f"({category}) + effort={effort} = {score}"
    )
    return priority, score, explanation


def validate_task_payload(
    payload: Dict[str, Any],
    *,
    existing_ids: Iterable[str] = (),
    today: Optional[date] = None,
) -> Dict[str, Any]:
    """Validate a complete task dictionary and return its normalised copy.

    Missing optional fields receive defaults. Required fields (``title`` and
    ``due_date``) must be present for a new task.
    """

    if not isinstance(payload, dict):
        raise ValidationError("A task must be supplied as a dictionary.")

    reference = today or date.today()
    data = dict(payload)

    task_id = validate_text(data.get("task_id", ""), "task_id", required=False, max_length=32)
    if task_id and not TASK_ID_PATTERN.match(task_id):
        raise ValidationError(f"task_id must look like T-0001; got '{task_id}'.")
    if task_id in set(existing_ids):
        raise ValidationError(f"task_id '{task_id}' already exists.")

    title = validate_text(data.get("title"), "title", max_length=TITLE_MAX)
    description = validate_text(
        data.get("description", ""), "description", required=False, max_length=DESCRIPTION_MAX
    )
    notes = validate_text(data.get("notes", ""), "notes", required=False, max_length=NOTES_MAX)

    category = validate_choice(data.get("category", "Other"), VALID_CATEGORIES, "category")
    status = validate_choice(data.get("status", "Pending"), VALID_STATUSES, "status")
    priority_source = validate_choice(
        data.get("priority_source", "auto"), VALID_PRIORITY_SOURCES, "priority_source"
    )

    created_at = data.get("created_at") or reference.strftime(DATE_FORMAT)
    created = parse_date(created_at, "created_at")

    due_raw = data.get("due_date")
    if due_raw in (None, ""):
        due = created + timedelta(days=7)
    else:
        due = parse_date(due_raw, "due_date")
    if due < created:
        raise ValidationError("due_date cannot be earlier than created_at.")

    if status == "Completed":
        completed_raw = data.get("completed_at") or created.strftime(DATE_FORMAT)
        completed = parse_date(completed_raw, "completed_at")
        if completed < created:
            raise ValidationError("completed_at cannot be earlier than created_at.")
        completed_at = completed.strftime(DATE_FORMAT)
    else:
        completed_at = None

    estimated = validate_hours(data.get("estimated_hours", 0.0), "estimated_hours")
    actual = validate_hours(data.get("actual_hours", 0.0), "actual_hours", default=0.0)
    tags = validate_tags(data.get("tags", []))

    if priority_source == "manual":
        priority = validate_choice(data.get("priority", "Medium"), VALID_PRIORITIES, "priority")
    else:
        priority, _score, _why = suggest_priority(
            category,
            due.strftime(DATE_FORMAT),
            estimated,
            created_at=created.strftime(DATE_FORMAT),
            today=reference,
        )

    return {
        "task_id": task_id,
        "title": title,
        "description": description,
        "category": category,
        "priority": priority,
        "priority_source": priority_source,
        "status": status,
        "created_at": created.strftime(DATE_FORMAT),
        "due_date": due.strftime(DATE_FORMAT),
        "completed_at": completed_at,
        "estimated_hours": estimated,
        "actual_hours": actual,
        "tags": tags,
        "notes": notes,
    }
