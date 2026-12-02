"""Interactive menu interface.

All user input passes through validated prompt helpers. The dispatcher catches
application errors at a single boundary so a bad input never terminates the
program.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from tabulate import tabulate

from .analytics import ProductivityAnalyzer
from .config import (
    CHARTS_DIR,
    DATA_DIR,
    DESCRIPTION_MAX,
    NOTES_MAX,
    TITLE_MAX,
    VALID_CATEGORIES,
    VALID_PRIORITIES,
    VALID_STATUSES,
)
from .console import configure_console
from .exceptions import MomentumError, ValidationError
from .formatting import banner, bullet_list, dashboard, section, task_detail, task_table
from .logger import logger
from .runner import (
    export_csv,
    generate_charts,
    import_csv,
    seed_tasks,
    show_analytics,
    snapshot_backup,
)
from .service import TaskService
from .validators import parse_date, validate_hours, validate_tags, validate_text

MENU = """
 TASK MANAGEMENT
   1  Dashboard                    2  List / filter tasks
   3  Search tasks                 4  Add task
   5  View task details            6  Update task
   7  Complete task                8  Start task
   9  Delete task (archives)
 ANALYTICS & OUTPUT
  10  Productivity summary        11  Category / priority tables
  12  Generate charts             13  Rebuild report
 DATA TOOLS
  14  Seed sample data            15  Export tasks to CSV
  16  Import tasks from CSV       17  Create timestamped backup
   0  Exit
"""


class ProductivityCLI:
    """Menu-driven front end for :class:`TaskService`."""

    def __init__(self, service: Optional[TaskService] = None) -> None:
        self.service = service or TaskService()
        self.service.load()
        self._actions: Dict[str, Callable[[], None]] = {
            "1": self.show_dashboard,
            "2": self.list_tasks,
            "3": self.search_tasks,
            "4": self.add_task,
            "5": self.view_task,
            "6": self.update_task,
            "7": self.complete_task,
            "8": self.start_task,
            "9": self.delete_task,
            "10": self.productivity_summary,
            "11": self.category_tables,
            "12": self.make_charts,
            "13": self.rebuild_report,
            "14": self.seed,
            "15": self.export_tasks,
            "16": self.import_tasks,
            "17": self.backup,
        }

    # ------------------------------------------------------------ main loop
    def run(self) -> None:
        configure_console()
        print(banner("Welcome. Everything is stored locally in data/tasks.json."))
        while True:
            try:
                print()
                print(dashboard(self.service))
                print(MENU)
                choice = input("  Select an option: ").strip()
                if choice == "0":
                    print("\n  Data saved. Goodbye.\n")
                    return
                action = self._actions.get(choice)
                if action is None:
                    print("  [!] Invalid option. Enter a number from the menu.")
                    continue
                self._dispatch(action)
            except (KeyboardInterrupt, EOFError):
                print("\n\n  Interrupted. Your saved data is safe. Goodbye.\n")
                return

    def _dispatch(self, action: Callable[[], None]) -> None:
        try:
            action()
        except MomentumError as exc:
            logger.warning("Handled %s: %s", type(exc).__name__, exc)
            print(f"\n  [!] {exc}")
        except ValueError as exc:
            logger.warning("Handled ValueError: %s", exc)
            print(f"\n  [!] {exc}")
        except Exception as exc:  # pragma: no cover - last-resort safety net
            logger.exception("Unexpected error")
            print(f"\n  [!] Unexpected error ({type(exc).__name__}): {exc}")
            print("      Details were written to logs/momentum.log.")

    # --------------------------------------------------------------- prompts
    def _ask(self, label: str, *, default: Optional[str] = None) -> str:
        suffix = f" [{default}]" if default not in (None, "") else ""
        return input(f"  {label}{suffix}: ").strip()

    def _text(
        self,
        label: str,
        *,
        required: bool = True,
        default: str = "",
        max_length: int = 255,
    ) -> str:
        while True:
            raw = self._ask(label, default=default or None)
            if not raw and default:
                return default
            if not raw and not required:
                return ""
            try:
                return validate_text(raw, label.lower(), required=required, max_length=max_length)
            except ValidationError as exc:
                print(f"   ! {exc}")

    def _choice(
        self,
        label: str,
        options: Sequence[str],
        *,
        default: Optional[str] = None,
        allow_any: bool = False,
    ) -> Optional[str]:
        print(f"  {label}:")
        for index, option in enumerate(options, start=1):
            print(f"    {index}. {option}")
        while True:
            prompt = f"  Choose {label.lower()}"
            if allow_any:
                prompt += " (blank = any)"
            raw = self._ask(prompt, default=default)
            if not raw:
                if allow_any:
                    return None
                if default:
                    return default
                print("   ! Please choose an option.")
                continue
            if raw.isdigit() and 1 <= int(raw) <= len(options):
                return options[int(raw) - 1]
            for option in options:
                if option.lower() == raw.lower():
                    return option
            print(f"   ! Enter 1-{len(options)} or the option name.")

    def _date(self, label: str, *, default: Optional[str] = None) -> str:
        while True:
            raw = self._ask(label, default=default)
            if not raw and default:
                return default
            try:
                return parse_date(raw, label.lower()).isoformat()
            except ValidationError as exc:
                print(f"   ! {exc}")

    def _hours(self, label: str, *, default: Optional[float] = None) -> float:
        while True:
            raw = self._ask(label, default=f"{default:g}" if default is not None else None)
            if not raw and default is not None:
                return float(default)
            try:
                return validate_hours(raw, label.lower())
            except ValidationError as exc:
                print(f"   ! {exc}")

    def _confirm(self, question: str) -> bool:
        return self._ask(f"{question} (y/n)").lower() in ("y", "yes")

    def _ask_task_id(self) -> str:
        raw = self._ask("Task ID (e.g. T-0001)")
        if not raw:
            raise ValidationError("A task ID is required.")
        self.service.get_task(raw)  # raises TaskNotFoundError when absent
        return raw.strip().upper()

    def _current_analyzer(self) -> ProductivityAnalyzer:
        return ProductivityAnalyzer(self.service.tasks)

    # --------------------------------------------------------------- actions
    def show_dashboard(self) -> None:
        print(section("Dashboard"))
        print(dashboard(self.service))
        counts = self.service.count_by_status()
        print("\n  Status counts:", ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))

    def list_tasks(self) -> None:
        print(section("List / filter tasks"))
        category = self._choice("Category filter", VALID_CATEGORIES, allow_any=True)
        status = self._choice("Status filter", VALID_STATUSES, allow_any=True)
        priority = self._choice("Priority filter", VALID_PRIORITIES, allow_any=True)
        sort_by = self._choice(
            "Sort by",
            ["due_date", "priority", "created_at", "title", "status", "category"],
            default="due_date",
        )
        descend = self._confirm("Sort descending?")
        tasks = self.service.search(
            category=category, status=status, priority=priority, sort_by=sort_by, descending=descend
        )
        print(f"\n  {len(tasks)} task(s) matched.\n")
        print(task_table(tasks))

    def search_tasks(self) -> None:
        print(section("Search tasks"))
        query = self._text("Keyword (title, description, tags, notes, ID)", required=False)
        tasks = self.service.search(query, limit=100)
        print(f"\n  {len(tasks)} result(s) for '{query}'.\n")
        print(task_table(tasks))

    def add_task(self) -> None:
        print(section("Add a task"))
        created = self._date("Created date", default=date.today().isoformat())
        default_due = (date.fromisoformat(created) + timedelta(days=7)).isoformat()
        payload: Dict[str, Any] = {
            "title": self._text("Title", max_length=TITLE_MAX),
            "description": self._text(
                "Description (optional)", required=False, max_length=DESCRIPTION_MAX
            ),
            "category": self._choice("Category", VALID_CATEGORIES, default="Other"),
            "status": self._choice("Status", VALID_STATUSES, default="Pending"),
            "created_at": created,
            "due_date": self._date("Due date", default=default_due),
            "estimated_hours": self._hours("Estimated hours", default=1.0),
            "tags": validate_tags(
                self._text("Tags (comma separated, optional)", required=False)
            ),
            "notes": self._text("Notes (optional)", required=False, max_length=NOTES_MAX),
        }
        mode = self._choice(
            "Priority mode", ["Automatic (rule-based)", "Manual override"], default="Automatic (rule-based)"
        )
        if mode.startswith("Manual"):
            payload["priority_source"] = "manual"
            payload["priority"] = self._choice("Priority", VALID_PRIORITIES, default="Medium")
        if payload["status"] == "Completed":
            payload["completed_at"] = self._date("Completed date", default=date.today().isoformat())

        task = self.service.add_task(payload)
        print(f"\n  Created {task.task_id} with priority {task.priority} "
              f"(source: {task.priority_source}).")
        print(task_detail(task))

    def view_task(self) -> None:
        print(section("View task"))
        task = self.service.get_task(self._ask_task_id())
        print(task_detail(task))

    def update_task(self) -> None:
        print(section("Update task"))
        task_id = self._ask_task_id()
        print(task_detail(self.service.get_task(task_id)))

        options = [
            "title",
            "description",
            "category",
            "priority",
            "status",
            "created_at",
            "due_date",
            "estimated_hours",
            "actual_hours",
            "tags",
            "notes",
        ]
        while True:
            field = self._choice("Field to update (blank to finish)", options, allow_any=True)
            if field is None:
                print("  Update finished.")
                return

            changes: Dict[str, Any] = {}
            if field == "title":
                changes["title"] = self._text("New title", max_length=TITLE_MAX)
            elif field == "description":
                changes["description"] = self._text(
                    "New description", required=False, max_length=DESCRIPTION_MAX
                )
            elif field == "category":
                changes["category"] = self._choice("Category", VALID_CATEGORIES)
            elif field == "priority":
                value = self._choice(
                    "Priority source / value", ["auto", *VALID_PRIORITIES], default="auto"
                )
                if value == "auto":
                    changes["priority_source"] = "auto"
                else:
                    changes["priority_source"] = "manual"
                    changes["priority"] = value
            elif field == "status":
                value = self._choice("Status", VALID_STATUSES)
                changes["status"] = value
                if value == "Completed":
                    changes["completed_at"] = self._date(
                        "Completed date", default=date.today().isoformat()
                    )
            elif field in ("created_at", "due_date"):
                changes[field] = self._date(f"New {field.replace('_', ' ')}")
            elif field == "estimated_hours":
                changes["estimated_hours"] = self._hours("Estimated hours")
            elif field == "actual_hours":
                changes["actual_hours"] = self._hours("Actual hours")
            elif field == "tags":
                changes["tags"] = validate_tags(
                    self._text("New tags (comma separated)", required=False)
                )
            elif field == "notes":
                changes["notes"] = self._text(
                    "New notes", required=False, max_length=NOTES_MAX
                )

            updated = self.service.update_task(task_id, changes)
            print(f"\n  Updated {updated.task_id}.")
            print(task_detail(updated))

    def complete_task(self) -> None:
        print(section("Complete task"))
        task_id = self._ask_task_id()
        completed_at = self._date("Completion date", default=date.today().isoformat())
        hours_raw = self._ask("Actual hours (blank to keep current)")
        actual: Optional[float] = None
        if hours_raw:
            actual = validate_hours(hours_raw, "actual hours")
        task = self.service.complete_task(
            task_id, completed_at=completed_at, actual_hours=actual
        )
        flag = "on time" if task.is_on_time else "late"
        print(f"\n  Completed {task.task_id} ({flag}).")
        print(task_detail(task))

    def start_task(self) -> None:
        print(section("Start task"))
        task = self.service.start_task(self._ask_task_id())
        print(f"\n  {task.task_id} is now '{task.status}'.")
        print(task_table([task]))

    def delete_task(self) -> None:
        print(section("Delete task"))
        task = self.service.get_task(self._ask_task_id())
        print(task_detail(task))
        if not self._confirm("Move this task to the archive?"):
            print("  Cancelled; nothing was deleted.")
            return
        removed = self.service.delete_task(task.task_id)
        print(f"\n  Archived {removed.task_id}. The live store now has "
              f"{len(self.service.tasks)} task(s).")

    def productivity_summary(self) -> None:
        show_analytics(self._current_analyzer())

    def category_tables(self) -> None:
        print(section("Category performance"))
        analyzer = self._current_analyzer()
        category = analyzer.category_performance()
        if category.empty:
            print("  No tasks available.")
            return
        print(tabulate(category, headers="keys", tablefmt="grid", showindex=False))
        print(section("Priority and status"))
        print(
            tabulate(
                analyzer.priority_distribution(),
                headers="keys",
                tablefmt="grid",
                showindex=False,
            )
        )
        print(section("Insights"))
        print(bullet_list(analyzer.insights()))

    def make_charts(self) -> None:
        paths = generate_charts(self._current_analyzer())
        print(f"\n  {len(paths)} charts saved to {CHARTS_DIR}.")

    def rebuild_report(self) -> None:
        from .runner import build_report

        analyzer = self._current_analyzer()
        paths = generate_charts(analyzer)
        report = build_report(analyzer, paths)
        print(f"\n  Report rebuilt from live data: {report}")

    def seed(self) -> None:
        print(section("Seed sample data"))
        if self.service.tasks and not self._confirm(
            f"This replaces the {len(self.service.tasks)} live task(s). Continue?"
        ):
            print("  Cancelled.")
            return
        count = seed_tasks(self.service, days=90, force=True)
        print(f"  Loaded {count} sample tasks covering the last 90 days.")
        print(f"  A copy was written to data/sample_tasks.json.")

    def export_tasks(self) -> None:
        print(section("Export tasks to CSV"))
        default = DATA_DIR / "exports" / f"tasks_{date.today().isoformat()}.csv"
        raw = self._ask("Destination path", default=str(default))
        path = Path(raw).expanduser()
        count = export_csv(self.service, path)
        print(f"  Exported {count} task(s) to {path}.")

    def import_tasks(self) -> None:
        print(section("Import tasks from CSV"))
        raw = self._ask("CSV path")
        if not raw:
            raise ValidationError("A CSV path is required.")
        added, skipped = import_csv(self.service, Path(raw).expanduser())
        print(f"  Imported {added} task(s).")
        if skipped:
            print(f"  Skipped {len(skipped)} row(s):")
            for reason in skipped[:10]:
                print(f"    - {reason}")
            if len(skipped) > 10:
                print(f"    ... and {len(skipped) - 10} more.")

    def backup(self) -> None:
        print(section("Create backup"))
        path = snapshot_backup(self.service)
        print(f"  Backup written to {path}.")


def main() -> None:
    ProductivityCLI().run()


if __name__ == "__main__":  # pragma: no cover
    main()
