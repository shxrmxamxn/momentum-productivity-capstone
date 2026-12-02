"""Console rendering helpers shared by the interactive CLI and demo runner."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence

from tabulate import tabulate

from .config import APP_NAME, APP_VERSION
from .models import Task
from .service import TaskService

LINE = "=" * 78


def banner(subtitle: Optional[str] = None) -> str:
    lines = [
        LINE,
        f" {APP_NAME.upper()}  v{APP_VERSION}   |   Integrated Productivity Management System",
        LINE,
    ]
    if subtitle:
        lines.append(f" {subtitle}")
        lines.append(LINE)
    return "\n".join(lines)


def _short(text: Any, width: int) -> str:
    value = "-" if text in (None, "") else str(text)
    return value if len(value) <= width else value[: width - 2] + ".."


def task_table(tasks: Sequence[Task], *, show_overdue: bool = True) -> str:
    """Render tasks as a fixed-width console table."""

    if not tasks:
        return "  (no tasks to display)"

    rows: List[List[Any]] = []
    for task in tasks:
        due = task.due_date or "-"
        if show_overdue and task.is_overdue():
            due = f"{due} !"
        rows.append(
            [
                task.task_id,
                _short(task.title, 34),
                task.category,
                task.priority,
                task.status,
                due,
                f"{task.estimated_hours:g}" if task.estimated_hours else "-",
                f"{task.actual_hours:g}" if task.actual_hours else "-",
                _short(task.display_tags(), 18),
            ]
        )
    return tabulate(
        rows,
        headers=["ID", "Title", "Category", "Priority", "Status", "Due", "Est h", "Act h", "Tags"],
        tablefmt="grid",
        disable_numparse=True,
    )


def task_detail(task: Task) -> str:
    rows = [
        ["ID", task.task_id],
        ["Title", task.title],
        ["Description", task.description or "-"],
        ["Category", task.category],
        ["Priority", f"{task.priority} ({task.priority_source})"],
        ["Status", task.status],
        ["Created", task.created_at],
        ["Due", task.due_date],
        ["Completed", task.completed_at or "-"],
        ["Estimated hours", f"{task.estimated_hours:g}"],
        ["Actual hours", f"{task.actual_hours:g}"],
        ["Tags", task.display_tags()],
        ["Notes", task.notes or "-"],
    ]
    return tabulate(rows, tablefmt="grid")


def dashboard(service: TaskService) -> str:
    """A compact overview of the current workload."""

    from .analytics import ProductivityAnalyzer

    tasks = [Task.from_dict(t) for t in service.tasks]
    total = len(tasks)
    counts = service.count_by_status()
    overdue = [t for t in tasks if t.is_overdue()]
    soon = [
        t
        for t in tasks
        if t.status == "Pending"
        and t.days_to_due() is not None
        and 0 <= (t.days_to_due() or 0) <= 7
    ]
    analyzer = ProductivityAnalyzer(service.tasks)
    summary = analyzer.summary()

    lines = [
        f"  Total tasks        : {total}",
        f"  Pending            : {counts.get('Pending', 0)}",
        f"  In progress        : {counts.get('In Progress', 0)}",
        f"  Completed          : {counts.get('Completed', 0)}",
        f"  Cancelled          : {counts.get('Cancelled', 0)}",
        f"  Overdue            : {len(overdue)}",
        f"  Due in next 7 days : {len(soon)}",
        f"  Completion rate    : {summary['completion_rate_pct']}%",
        f"  Productivity score : {summary['productivity_score']}/100",
    ]

    if overdue:
        lines += ["", "  Most urgent overdue tasks:"]
        ranked = sorted(overdue, key=lambda t: t.days_to_due() or 0)[:5]
        lines.append(
            tabulate(
                [
                    [
                        t.task_id,
                        _short(t.title, 30),
                        t.priority,
                        t.due_date,
                        abs(t.days_to_due() or 0),
                    ]
                    for t in ranked
                ],
                headers=["ID", "Title", "Priority", "Due", "Days late"],
                tablefmt="grid",
                disable_numparse=True,
            )
        )
    return "\n".join(lines)


def section(title: str) -> str:
    return f"\n--- {title} " + "-" * max(0, 74 - len(title))


def bullet_list(items: Iterable[str]) -> str:
    return "\n".join(f"  {index}. {item}" for index, item in enumerate(items, 1))
