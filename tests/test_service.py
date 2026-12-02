"""CRUD, search, filtering and status-transition behaviour."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from momentum.exceptions import (
    DuplicateTaskError,
    TaskNotFoundError,
    ValidationError,
)
from tests.helpers import make_payload


def test_add_assigns_sequential_ids(service):
    first = service.add_task(make_payload(title="First task"))
    second = service.add_task(make_payload(title="Second task"))
    assert (first.task_id, second.task_id) == ("T-0001", "T-0002")


def test_duplicate_title_is_rejected_case_insensitively(service):
    service.add_task(make_payload(title="Unique Title"))
    with pytest.raises(DuplicateTaskError, match="already exists"):
        service.add_task(make_payload(title="  unique title  "))


def test_update_recomputes_automatic_priority(service):
    today = date.today()
    task = service.add_task(
        make_payload(
            title="Distant personal task",
            category="Personal",
            created_at=today.isoformat(),
            due_date=(today + timedelta(days=30)).isoformat(),
            estimated_hours=1,
        )
    )
    assert task.priority == "Low"

    updated = service.update_task(task.task_id, {"due_date": today.isoformat()})
    assert updated.priority == "High"  # urgency 5 + importance 1


def test_manual_priority_survives_later_updates(service):
    task = service.add_task(
        make_payload(priority_source="manual", priority="Critical")
    )
    updated = service.update_task(task.task_id, {"title": "Renamed task"})
    assert updated.priority == "Critical"
    assert updated.priority_source == "manual"


def test_update_unknown_id_raises(service):
    with pytest.raises(TaskNotFoundError):
        service.update_task("T-9999", {"title": "Nope"})


def test_task_id_is_immutable(service):
    task = service.add_task(make_payload())
    with pytest.raises(ValidationError, match="immutable"):
        service.update_task(task.task_id, {"task_id": "T-9999"})


def test_delete_archives_the_record(service, store):
    task = service.add_task(make_payload(title="Delete me"))
    service.delete_task(task.task_id)

    with pytest.raises(TaskNotFoundError):
        service.get_task(task.task_id)
    assert store.archive_path.exists()
    assert task.task_id in store.archive_path.read_text(encoding="utf-8")


def test_search_matches_title_tags_and_notes(service):
    service.add_task(make_payload(title="Physics revision", tags=["exam"]))
    service.add_task(make_payload(title="Buy groceries", tags=["home"], notes="milk"))

    assert len(service.search("physics")) == 1
    assert len(service.search("exam")) == 1
    assert len(service.search("milk")) == 1
    assert len(service.search("nothing-here")) == 0


def test_filters_by_category_status_and_priority(service):
    service.add_task(make_payload(title="Study task", category="Study"))
    work = service.add_task(
        make_payload(title="Work task", category="Work", priority_source="manual", priority="Critical")
    )
    service.complete_task(work.task_id, actual_hours=2)

    assert len(service.search(category="Study")) == 1
    assert len(service.search(status="Completed")) == 1
    assert len(service.search(priority="Critical")) == 1


def test_complete_records_status_date_and_effort(service):
    task = service.add_task(make_payload())
    done = service.complete_task(task.task_id, actual_hours=2.5)

    assert done.status == "Completed"
    assert done.completed_at == date.today().isoformat()
    assert done.actual_hours == 2.5
    assert done.is_on_time is True


def test_sorting_by_priority_descending(service):
    service.add_task(
        make_payload(
            title="Low priority",
            category="Personal",
            due_date=(date.today() + timedelta(days=30)).isoformat(),
            estimated_hours=1,
        )
    )
    service.add_task(
        make_payload(
            title="Critical priority",
            category="Work",
            due_date=date.today().isoformat(),
            estimated_hours=8,
        )
    )
    ordered = service.search(sort_by="priority", descending=True)
    assert ordered[0].priority == "Critical"


def test_invalid_sort_key_is_rejected(service):
    with pytest.raises(ValueError, match="Unknown sort key"):
        service.search(sort_by="nonsense")


def test_limit_truncates_results(service):
    for index in range(5):
        service.add_task(make_payload(title=f"Task {index}"))
    assert len(service.search(limit=2)) == 2


def test_start_and_cancel_transitions(service):
    task = service.add_task(make_payload())
    assert service.start_task(task.task_id).status == "In Progress"
    assert service.cancel_task(task.task_id).status == "Cancelled"
