"""Task domain model.

The :class:`Task` dataclass is the single in-memory representation used by the
service layer, analytics engine and chart generator.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from .config import DATE_FORMAT


def to_date(value: Optional[str]) -> Optional[date]:
    """Convert an ISO date string to ``date``; return ``None`` when absent."""

    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value), DATE_FORMAT).date()
    except (TypeError, ValueError):
        return None


@dataclass
class Task:
    """One productivity record."""

    task_id: str
    title: str
    description: str = ""
    category: str = "Other"
    priority: str = "Medium"
    priority_source: str = "auto"
    status: str = "Pending"
    created_at: str = ""
    due_date: str = ""
    completed_at: Optional[str] = None
    estimated_hours: float = 0.0
    actual_hours: float = 0.0
    tags: List[str] = field(default_factory=list)
    notes: str = ""

    # ---------------------------------------------------------------- props
    @property
    def created_date(self) -> Optional[date]:
        return to_date(self.created_at)

    @property
    def due_date_obj(self) -> Optional[date]:
        return to_date(self.due_date)

    @property
    def completed_date(self) -> Optional[date]:
        return to_date(self.completed_at)

    @property
    def is_finished(self) -> bool:
        return self.status in ("Completed", "Cancelled")

    def days_to_due(self, as_of: Optional[date] = None) -> Optional[int]:
        """Signed number of days until the due date (negative means overdue)."""

        due = self.due_date_obj
        if due is None:
            return None
        return (due - (as_of or date.today())).days

    def is_overdue(self, as_of: Optional[date] = None) -> bool:
        """A task is overdue when unfinished and past its due date."""

        days = self.days_to_due(as_of)
        return days is not None and days < 0 and not self.is_finished

    @property
    def completion_days(self) -> Optional[int]:
        """Calendar days between creation and completion."""

        start, end = self.created_date, self.completed_date
        return (end - start).days if start and end else None

    @property
    def is_on_time(self) -> bool:
        """Whether a completed task was finished on or before its due date."""

        end, due = self.completed_date, self.due_date_obj
        return bool(self.status == "Completed" and end and due and end <= due)

    # ---------------------------------------------------------- serialising
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Task":
        """Build a Task, silently dropping unknown/legacy keys."""

        allowed = {f.name for f in fields(cls)}
        cleaned: Dict[str, Any] = {k: v for k, v in data.items() if k in allowed}
        cleaned.setdefault("task_id", "")
        cleaned.setdefault("title", "")
        cleaned["tags"] = list(cleaned.get("tags") or [])
        return cls(**cleaned)

    def display_tags(self) -> str:
        return ", ".join(self.tags) if self.tags else "-"
