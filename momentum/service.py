"""Business-logic layer: CRUD, search, filters and status transitions."""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .config import PRIORITY_RANK
from .exceptions import DuplicateTaskError, TaskNotFoundError, ValidationError
from .logger import logger
from .models import Task
from .storage import TaskStore
from .validators import validate_task_payload

ID_PATTERN = re.compile(r"^T-(\d{4})$")
SORT_KEYS = ("due_date", "created_at", "priority", "title", "status", "category")


class TaskService:
    """Manages the in-memory task collection and persists every mutation."""

    def __init__(self, store: Optional[TaskStore] = None) -> None:
        self.store = store or TaskStore()
        self.tasks: List[Dict[str, Any]] = []

    # ------------------------------------------------------------- lifecycle
    def load(self) -> List[Dict[str, Any]]:
        self.tasks = self.store.load()
        return self.tasks

    def save(self) -> None:
        self.store.save(self.tasks)

    def replace_all(self, tasks: Sequence[Dict[str, Any]]) -> int:
        """Replace the whole collection (used by the seeder and CSV import)."""

        self.tasks = [dict(task) for task in tasks]
        self.save()
        return len(self.tasks)

    # ---------------------------------------------------------------- lookups
    def _index_of(self, task_id: str) -> int:
        normalised = str(task_id).strip().upper()
        for index, task in enumerate(self.tasks):
            if str(task.get("task_id", "")).upper() == normalised:
                return index
        raise TaskNotFoundError(f"No task with ID '{task_id}' was found.")

    def get_task(self, task_id: str) -> Task:
        return Task.from_dict(self.tasks[self._index_of(task_id)])

    def _next_id(self) -> str:
        numbers = [
            int(match.group(1))
            for task in self.tasks
            if (match := ID_PATTERN.match(str(task.get("task_id", ""))))
        ]
        return f"T-{max(numbers, default=0) + 1:04d}"

    def next_task_id(self) -> str:
        """Public helper used by the CSV importer."""

        return self._next_id()

    # ------------------------------------------------------------------- CRUD
    def add_task(self, payload: Dict[str, Any]) -> Task:
        """Create a task, generating its ID and auto priority when needed."""

        candidate = dict(payload)
        if not str(candidate.get("task_id", "")).strip():
            candidate["task_id"] = self._next_id()
        else:
            candidate["task_id"] = str(candidate["task_id"]).strip().upper()
            if any(
                str(t.get("task_id", "")).upper() == candidate["task_id"]
                for t in self.tasks
            ):
                raise DuplicateTaskError(
                    f"Task ID '{candidate['task_id']}' already exists."
                )

        raw_title = str(candidate.get("title", "")).strip()
        for task in self.tasks:
            if str(task.get("title", "")).strip().lower() == raw_title.lower():
                raise DuplicateTaskError(f"A task titled '{raw_title}' already exists.")

        clean = validate_task_payload(candidate, existing_ids=())
        self.tasks.append(clean)
        self.save()
        logger.info("Added task %s (%s).", clean["task_id"], clean["title"])
        return Task.from_dict(clean)

    def update_task(self, task_id: str, changes: Dict[str, Any]) -> Task:
        """Patch an existing task and re-evaluate an automatic priority."""

        index = self._index_of(task_id)
        current = dict(self.tasks[index])
        if "task_id" in changes and str(changes["task_id"]).strip().upper() != current["task_id"]:
            raise ValidationError("task_id is immutable; create a new task instead.")

        # Recompute auto priority when its inputs change.
        merged = {**current, **{k: v for k, v in changes.items() if v is not None}}
        if merged.get("priority_source") == "auto":
            merged["priority"] = "Medium"  # forced below by the rule

        other_ids = [t["task_id"] for t in self.tasks if t["task_id"] != current["task_id"]]
        clean = validate_task_payload(merged, existing_ids=other_ids)
        clean["task_id"] = current["task_id"]
        self.tasks[index] = clean
        self.save()
        logger.info("Updated task %s. Fields: %s.", task_id, ", ".join(changes))
        return Task.from_dict(clean)

    def delete_task(self, task_id: str) -> Task:
        """Remove a task while preserving it in the archive file."""

        index = self._index_of(task_id)
        removed = Task.from_dict(self.tasks.pop(index))
        self.store.archive(removed.to_dict())
        self.save()
        logger.info("Deleted (archived) task %s.", task_id)
        return removed

    def complete_task(
        self,
        task_id: str,
        *,
        completed_at: Optional[str] = None,
        actual_hours: Optional[float] = None,
    ) -> Task:
        """Mark a task completed, stamping the date and optional effort."""

        changes: Dict[str, Any] = {
            "status": "Completed",
            "completed_at": completed_at or date.today().isoformat(),
        }
        if actual_hours is not None:
            changes["actual_hours"] = actual_hours
        return self.update_task(task_id, changes)

    def start_task(self, task_id: str) -> Task:
        return self.update_task(task_id, {"status": "In Progress"})

    def cancel_task(self, task_id: str) -> Task:
        return self.update_task(task_id, {"status": "Cancelled"})

    # ---------------------------------------------------------- query methods
    def search(
        self,
        query: str = "",
        *,
        category: Optional[str] = None,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        tag: Optional[str] = None,
        due_before: Optional[str] = None,
        sort_by: str = "due_date",
        descending: bool = False,
        limit: Optional[int] = None,
    ) -> List[Task]:
        """Filter and sort tasks; an empty query returns every task."""

        if sort_by not in SORT_KEYS:
            raise ValueError(f"Unknown sort key '{sort_by}'. Choose from {SORT_KEYS}.")

        needle = query.strip().lower()
        results: List[Task] = []
        for raw in self.tasks:
            task = Task.from_dict(raw)
            haystack = " ".join(
                [task.task_id, task.title, task.description, task.notes, *task.tags]
            ).lower()
            if needle and needle not in haystack:
                continue
            if category and task.category != category:
                continue
            if status and task.status != status:
                continue
            if priority and task.priority != priority:
                continue
            if tag and tag.strip().lower() not in [t.lower() for t in task.tags]:
                continue
            if due_before and task.due_date_obj and task.due_date_obj > date.fromisoformat(due_before):
                continue
            results.append(task)

        def sort_key(item: Task) -> Any:
            if sort_by == "priority":
                return PRIORITY_RANK.get(item.priority, 0)
            value = getattr(item, "due_date_obj" if sort_by == "due_date" else sort_by)
            return (value is None, value if value is not None else "")

        results.sort(key=sort_key, reverse=descending)
        return results[:limit] if limit else results

    def count_by_status(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for task in self.tasks:
            status = str(task.get("status", "Pending"))
            counts[status] = counts.get(status, 0) + 1
        return counts
