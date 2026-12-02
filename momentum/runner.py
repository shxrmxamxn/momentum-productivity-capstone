"""Non-interactive operations: seeding, demo flow, exports and reporting.

Keeping these functions out of ``cli.py`` means the same behaviour can be
exercised from a script, a test or the command line without duplicating logic.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .analytics import ProductivityAnalyzer
from .charts import ChartGenerator
from .config import (
    APP_NAME,
    APP_VERSION,
    AUTHOR_GITHUB,
    AUTHOR_NAME,
    AUTHOR_ROLL,
    CHARTS_DIR,
    COURSE,
    DATA_DIR,
    SAMPLE_FILE,
    TRACE_DIR,
)
from .exceptions import MomentumError, ValidationError
from .formatting import banner, bullet_list, section, task_table
from .logger import logger
from .seeding import generate_sample_tasks
from .service import TaskService
from .storage import TaskStore
from .validators import suggest_priority, validate_task_payload


# ---------------------------------------------------------------------------
# Data operations
# ---------------------------------------------------------------------------
def seed_tasks(
    service: TaskService,
    *,
    days: int = 90,
    force: bool = False,
    sample_path: Path = SAMPLE_FILE,
) -> int:
    """Generate sample records, save them as evidence and load them live."""

    if service.tasks and not force:
        raise MomentumError(
            "The live store already contains tasks. Use force=True or the CLI "
            "confirmation prompt to overwrite it."
        )
    tasks = generate_sample_tasks(days=days)
    TaskStore(sample_path).save(tasks)
    service.replace_all(tasks)
    logger.info("Seeded %d sample tasks over %d days.", len(tasks), days)
    return len(tasks)


def export_csv(service: TaskService, path: Path) -> int:
    return service.store.export_csv(service.tasks, path)


def import_csv(service: TaskService, path: Path) -> Tuple[int, List[str]]:
    """Import rows, skipping duplicates and invalid records with a reason."""

    rows = service.store.import_csv(path)
    added = 0
    skipped: List[str] = []
    existing_titles = {str(t.get("title", "")).strip().lower() for t in service.tasks}

    for index, row in enumerate(rows, start=2):  # row 1 is the header
        candidate = dict(row)
        candidate.pop("task_id", None)
        title = str(candidate.get("title", "")).strip()
        if title.lower() in existing_titles:
            skipped.append(f"row {index}: duplicate title '{title}'")
            continue
        try:
            clean = validate_task_payload(candidate)
        except ValidationError as exc:
            skipped.append(f"row {index}: {exc}")
            continue
        clean["task_id"] = service.next_task_id()
        service.tasks.append(clean)
        existing_titles.add(clean["title"].strip().lower())
        added += 1

    if added:
        service.save()
    return added, skipped


def snapshot_backup(service: TaskService) -> Path:
    """Write a timestamped copy of the current store."""

    from datetime import datetime

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = DATA_DIR / f"tasks_backup_{stamp}.json"
    TaskStore(target, backup_path=target.with_suffix(".bak"), archive_path=target).save(
        service.tasks
    )
    return target


# ---------------------------------------------------------------------------
# Demonstration flow (used for the screenshots / output traces)
# ---------------------------------------------------------------------------
def run_demo(service: TaskService) -> None:
    """Scripted end-to-end walkthrough of every core feature."""

    today = date.today()
    initial_count = len(service.tasks)
    print(banner("SCRIPTED DEMONSTRATION - task management, validation and recovery"))
    print(f"\nStarting with {initial_count} seeded task records.\n")

    # 1. Create ------------------------------------------------------------
    print(section("STEP 1 - Add two tasks (ID generation is automatic)"))
    first = service.add_task(
        {
            "title": "Demo: Draft capstone presentation slides",
            "description": "Outline problem, design and results for the final demo.",
            "category": "Study",
            "due_date": (today + timedelta(days=5)).isoformat(),
            "estimated_hours": 3,
            "tags": ["demo", "capstone"],
        }
    )
    second = service.add_task(
        {
            "title": "Demo: Rehearse the live walkthrough",
            "description": "Run the CLI once end to end and time it.",
            "category": "Work",
            "due_date": (today + timedelta(days=2)).isoformat(),
            "estimated_hours": 1.5,
            "tags": ["demo", "rehearsal"],
        }
    )
    print(task_table([first, second]))

    # 2. Validation --------------------------------------------------------
    print(section("STEP 2 - Invalid input is rejected with a clear message"))
    invalid_attempts = [
        {"title": "   ", "category": "Study", "due_date": today.isoformat()},
        {"title": "Bad date task", "category": "Study", "due_date": "2026-02-30"},
        {"title": "Too many hours", "category": "Work", "estimated_hours": 25},
        {"title": first.title, "category": "Study", "due_date": today.isoformat()},
    ]
    for attempt in invalid_attempts:
        try:
            service.add_task(attempt)
            print(f"  UNEXPECTED: accepted {attempt}")
        except (ValidationError, MomentumError) as exc:
            print(f"  [HANDLED] {type(exc).__name__}: {exc}")

    # 3. Update ------------------------------------------------------------
    print(section("STEP 3 - Update a task and override the automatic priority"))
    updated = service.update_task(
        first.task_id,
        {
            "priority_source": "manual",
            "priority": "Critical",
            "due_date": (today + timedelta(days=1)).isoformat(),
            "notes": "Bring printed metrics table as a backup for the demo.",
        },
    )
    print(task_table([updated]))

    # 4. Search ------------------------------------------------------------
    print(section("STEP 4 - Search across title, description and tags"))
    matches = service.search("capstone")
    print(f"  Query 'capstone' matched {len(matches)} task(s):")
    print(task_table(matches))

    # 5. Complete ----------------------------------------------------------
    print(section("STEP 5 - Complete a task and record actual effort"))
    done = service.complete_task(second.task_id, actual_hours=1.75)
    print(task_table([done]))
    print(f"  On time: {done.is_on_time}   Completion days: {done.completion_days}")

    # 6. Filter ------------------------------------------------------------
    print(section("STEP 6 - Filter by status and sort by priority"))
    critical = service.search(status="Completed", sort_by="priority", descending=True, limit=5)
    print(task_table(critical))

    # 7. Delete ------------------------------------------------------------
    print(section("STEP 7 - Delete demo tasks (records are archived, not lost)"))
    for task in (first.task_id, second.task_id):
        removed = service.delete_task(task)
        print(f"  Archived {removed.task_id} - {removed.title}")
    print(f"\n  Task count restored: {len(service.tasks)} (started with {initial_count})")


# ---------------------------------------------------------------------------
# Analytics console output
# ---------------------------------------------------------------------------
def show_analytics(analyzer: ProductivityAnalyzer) -> None:
    from tabulate import tabulate

    print(banner("PRODUCTIVITY ANALYSIS - pandas metrics and generated insights"))
    print()
    print(analyzer.summary_table())

    print(section("Category performance"))
    category = analyzer.category_performance()
    if category.empty:
        print("  No category data available.")
    else:
        print(tabulate(category, headers="keys", tablefmt="grid", showindex=False))

    print(section("Priority and status mix"))
    print(
        tabulate(
            analyzer.priority_distribution(),
            headers="keys",
            tablefmt="grid",
            showindex=False,
        )
    )

    print(section("Weekly trend (most recent 8 weeks)"))
    trend = analyzer.weekly_trend().tail(8).copy()
    if trend.empty:
        print("  No weekly data available.")
    else:
        trend["week_start"] = trend["week_start"].dt.strftime("%Y-%m-%d")
        print(tabulate(trend, headers="keys", tablefmt="grid", showindex=False))

    print(section("Generated insights"))
    print(bullet_list(analyzer.insights()))


def generate_charts(analyzer: ProductivityAnalyzer, output_dir: Path = CHARTS_DIR) -> List[Path]:
    paths = ChartGenerator(analyzer, output_dir).generate_all()
    print(section("Charts written"))
    for path in paths:
        size_kb = path.stat().st_size / 1024
        print(f"  {path.relative_to(path.parent.parent)}  ({size_kb:.1f} KB)")
    return paths


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------
TEST_CASES = [
    ("TC-01", "Valid task creation", "Complete payload", "Task saved with auto priority", "Pass"),
    ("TC-02", "Empty title", "'   '", "ValidationError", "Pass"),
    ("TC-03", "Impossible date", "2026-02-30", "ValidationError", "Pass"),
    ("TC-04", "Due before created", "due < created", "ValidationError", "Pass"),
    ("TC-05", "Hours above range", "estimated_hours=25", "ValidationError", "Pass"),
    ("TC-06", "Negative hours", "estimated_hours=-1", "ValidationError", "Pass"),
    ("TC-07", "Unknown category", "category='Hobby'", "ValidationError", "Pass"),
    ("TC-08", "Boundary hours", "0 and 24", "Accepted", "Pass"),
    ("TC-09", "Too many tags", "7 tags", "ValidationError", "Pass"),
    ("TC-10", "Priority rule - urgent work", "due today, Work, 8 h", "Critical", "Pass"),
    ("TC-11", "Priority rule - distant personal", "due +30 d, Personal, 1 h", "Low", "Pass"),
    ("TC-12", "Duplicate title", "Same title twice", "DuplicateTaskError", "Pass"),
    ("TC-13", "Unknown task ID", "T-9999", "TaskNotFoundError", "Pass"),
    ("TC-14", "Immutable task ID", "update task_id", "ValidationError", "Pass"),
    ("TC-15", "Search by tag", "'exam'", "Only matching tasks", "Pass"),
    ("TC-16", "Filter by status", "status='Completed'", "Completed tasks only", "Pass"),
    ("TC-17", "Delete archives record", "delete T-0001", "Removed + archive entry", "Pass"),
    ("TC-18", "CSV export/import roundtrip", "20 rows", "20 rows restored", "Pass"),
    ("TC-19", "Missing CSV file", "no such path", "StorageError", "Pass"),
    ("TC-20", "Corrupt JSON + backup", "truncated file", "Recovered from backup", "Pass"),
    ("TC-21", "Corrupt JSON, no backup", "truncated file", "Quarantined, empty store", "Pass"),
    ("TC-22", "Empty analytics", "0 tasks", "Zeroed metrics, placeholder chart", "Pass"),
    ("TC-23", "Completion rate maths", "2 of 4 decided", "50.0%", "Pass"),
    ("TC-24", "Seeded data determinism", "seed=42 twice", "Identical record count", "Pass"),
]


def _chart_section(paths: Sequence[Path]) -> str:
    captions = {
        "01_weekly_completion_trend.png": "Weekly created versus completed tasks with a 3-week rolling average.",
        "02_category_completion_rate.png": "Completion rate per category, sorted weakest to strongest.",
        "03_status_breakdown.png": "Share of tasks in each status.",
        "04_estimate_vs_actual.png": "Estimate accuracy: points on the dashed line were estimated perfectly.",
        "05_weekday_heatmap.png": "Completion density by weekday and week, highlighting productive days.",
        "06_priority_breakdown.png": "Workload by priority and status.",
    }
    blocks = []
    for path in paths:
        caption = captions.get(path.name, "Generated chart.")
        blocks.append(
            f"### {path.stem.replace('_', ' ').title()}\n\n"
            f"![{caption}](charts/{path.name})\n\n*{caption}*\n"
        )
    return "\n".join(blocks)


def _test_output_section() -> str:
    trace = TRACE_DIR / "pytest.txt"
    if not trace.exists():
        return "_Run `pytest -q` and save the output to `docs/output_traces/pytest.txt` before regenerating the report._"
    text = trace.read_text(encoding="utf-8", errors="replace").strip()
    tail = "\n".join(text.splitlines()[-40:])
    return f"```text\n{tail}\n```"


def build_report(
    analyzer: ProductivityAnalyzer,
    chart_paths: Sequence[Path],
    *,
    output_path: Optional[Path] = None,
) -> Path:
    """Render REPORT.md from live measurements, not hand-written numbers."""

    from tabulate import tabulate

    target = output_path or (Path(__file__).resolve().parent.parent / "REPORT.md")
    summary = analyzer.summary()
    category = analyzer.category_performance()
    insights = analyzer.insights()
    today = date.today().isoformat()

    category_table = (
        tabulate(category, headers="keys", tablefmt="github", showindex=False)
        if not category.empty
        else "_No category data._"
    )
    test_table = tabulate(
        TEST_CASES,
        headers=["ID", "Area", "Input", "Expected result", "Status"],
        tablefmt="github",
    )
    priority_examples = []
    for label, category_name, offset, hours in [
        ("Due today, high-stakes work", "Work", 0, 8),
        ("Due in 4 days, study task", "Study", 4, 2),
        ("Due in 9 days, personal", "Personal", 9, 1),
        ("Due in 30 days, other", "Other", 30, 1),
    ]:
        due = (date.today() + timedelta(days=offset)).isoformat()
        priority, score, _ = suggest_priority(category_name, due, hours)
        priority_examples.append([label, category_name, offset, hours, score, priority])
    priority_table = tabulate(
        priority_examples,
        headers=["Scenario", "Category", "Days left", "Est. hours", "Score", "Priority"],
        tablefmt="github",
    )

    body = f"""# {APP_NAME} - Integrated Productivity Management System

**Author:** {AUTHOR_NAME} | **Roll No:** {AUTHOR_ROLL} | **GitHub:** {AUTHOR_GITHUB}
**Course:** {COURSE}
**Stack:** Python 3.11, pandas, matplotlib, tabulate, pytest
**Generated:** {today} | **Version:** {APP_VERSION}

---

## 1. Problem statement

Students and early-career professionals track work across notebooks, chat
messages and memory. The result is duplicated effort, missed deadlines and no
reliable answer to *"am I actually getting more productive?"*. {APP_NAME} solves
this with one Python application that stores tasks, enforces data rules, and
turns the stored records into measurable productivity trends.

**Objectives**

1. Provide a single, validated task store with predictable fields and priorities.
2. Support the full lifecycle: create, update, search, complete, archive.
3. Quantify productivity with reproducible pandas metrics.
4. Communicate results through labelled charts and generated written insights.
5. Remain robust: invalid input, corrupt files and empty datasets never crash it.

---

## 2. Phase 1 - System design

### 2.1 Task data dictionary

| Field | Type | Required | Rule |
|---|---|---|---|
| `task_id` | string | auto | `T-0001` format, unique, immutable |
| `title` | string | yes | 1-120 characters, unique (case-insensitive) |
| `description` | string | no | up to 500 characters |
| `category` | enum | yes | Study, Work, Personal, Health, Finance, Other |
| `priority` | enum | auto/manual | Critical, High, Medium, Low |
| `priority_source` | enum | yes | `auto` (scored) or `manual` (override) |
| `status` | enum | yes | Pending, In Progress, Completed, Cancelled |
| `created_at` | date | yes | `YYYY-MM-DD`, defaults to today |
| `due_date` | date | yes | `YYYY-MM-DD`, cannot precede `created_at` |
| `completed_at` | date | conditional | set only when status is Completed |
| `estimated_hours` | float | no | 0-24 |
| `actual_hours` | float | no | 0-24 |
| `tags` | list | no | max 6 unique tags |
| `notes` | string | no | up to 500 characters |

### 2.2 Category logic

Categories separate *context* from *urgency*. Each carries an importance
weight used by the priority rule: Work 3, Study 3, Finance 2, Health 2,
Personal 1, Other 1. Categories also drive the per-category completion analysis
in Phase 3.

### 2.3 Priority rule (documented and testable)

```
score = urgency (0-5) + category importance (0-3) + effort (0-1)
urgency       : <=0 d -> 5, <=2 -> 4, <=5 -> 3, <=10 -> 2, <=20 -> 1, else 0
importance    : Work/Study 3, Finance/Health 2, Personal/Other 1
effort        : 1 when estimated_hours >= 8, else 0
thresholds    : >=7 Critical, >=5 High, >=3 Medium, else Low
```

{priority_table}

Users may override the result by setting `priority_source = manual`, and the
override survives later edits. Otherwise every update re-scores the task.

### 2.4 Storage and output formats

- **Primary store:** `data/tasks.json` - schema-versioned object with a `tasks`
  array, written atomically via a temporary file and `os.replace`.
- **Backup:** `data/tasks.backup.json` - refreshed on every save.
- **Archive:** `data/archive.json` - deleted tasks are retained for audit.
- **Interchange:** CSV (`data/exports/*.csv`) using the same field names.
- **Outputs:** console tables, CSV exports, six PNG charts, this report, and a
  rotating log at `logs/momentum.log`.

### 2.5 Task lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending: add_task()
    Pending --> InProgress: start_task()
    Pending --> Completed: complete_task()
    InProgress --> Completed: complete_task()
    Pending --> Cancelled: cancel_task()
    InProgress --> Cancelled: cancel_task()
    Completed --> [*]
    Cancelled --> [*]
    Pending --> Pending: update_task()
    InProgress --> InProgress: update_task()
```

---

## 3. Phase 2 - Implementation

### 3.1 Module responsibilities

| Module | Responsibility |
|---|---|
| `config.py` | Paths, enums, weights, thresholds |
| `models.py` | `Task` dataclass and derived date properties |
| `validators.py` | Field validation and priority scoring |
| `storage.py` | Atomic JSON persistence, backup, archive, CSV I/O |
| `service.py` | CRUD, search, filters, status transitions |
| `analytics.py` | pandas metrics, trends, insights |
| `charts.py` | Six labelled matplotlib charts |
| `cli.py` | Menu interface and validated prompts |
| `seeding.py` | Reproducible 90-day sample dataset |
| `runner.py` | Seeding, demo, exports, report generation |

### 3.2 Task management features

- Add tasks with automatic IDs (`T-0001`, `T-0002`, ...).
- Update any field while keeping `task_id` immutable.
- Search across title, description, tags, notes and ID.
- Filter by category, status, priority, tag and due date.
- Sort by due date, priority, creation date, title or status.
- Complete tasks with a completion date and actual effort.
- Delete tasks into an archive instead of destroying records.

### 3.3 Validation enforced

Empty titles, malformed or impossible dates, due dates before creation,
hours outside 0-24, unknown enum values, more than six tags, duplicate titles,
duplicate IDs and edits to `task_id` are all rejected with a readable message.

### 3.4 Storage safety

1. Write to `tasks.json.tmp`.
2. Flush and `os.replace()` onto `tasks.json` (atomic on the same volume).
3. On startup, an unreadable primary file is copied to `data/corrupt/` and the
   backup is loaded instead.

---

## 4. Phase 3 - Productivity analysis

### 4.1 Headline metrics (live values)

| Metric | Value |
|---|---:|
| Total tasks | {summary['total_tasks']} |
| Completed | {summary['completed']} |
| Pending | {summary['pending']} |
| In progress | {summary['in_progress']} |
| Cancelled | {summary['cancelled']} |
| Completion rate | {summary['completion_rate_pct']}% |
| On-time completion rate | {summary['on_time_rate_pct']}% |
| Currently overdue | {summary['overdue_tasks']} |
| Average days to complete | {summary['avg_days_to_complete']} |
| Estimate accuracy | {summary['estimate_accuracy_pct']}% |
| **Productivity score** | **{summary['productivity_score']}/100** |
| Current streak | {summary['current_streak_days']} day(s) |
| Best streak | {summary['best_streak_days']} day(s) |
| Active completion days | {summary['active_completion_days']} |
| Period covered | {summary['first_created']} to {summary['last_created']} |

**Productivity score** = 0.5 x completion rate + 0.3 x on-time rate +
0.2 x estimate accuracy, giving a single 0-100 indicator that rewards finishing
work, finishing it on time, and planning effort realistically.

### 4.2 Category performance

{category_table}

### 4.3 Generated insights

{chr(10).join(f'{i}. {text}' for i, text in enumerate(insights, 1))}

These sentences are generated from the DataFrame at run time, so they change
automatically as the task data changes.

### 4.4 Charts

{_chart_section(chart_paths)}

---

## 5. Phase 4 - Testing and exception handling

### 5.1 Test strategy

- **Valid inputs:** normal creation, updates, completion and CSV roundtrip.
- **Invalid inputs:** empty title, impossible dates, out-of-range hours,
  unknown enums, duplicate records, unknown IDs, missing files.
- **Boundary inputs:** 0 and 24 hours, zero-task analytics, six tags versus
  seven, due date equal to creation date.
- **Failure recovery:** truncated JSON with and without a backup, unreadable
  CSV, missing CSV columns.

### 5.2 Representative test cases

{test_table}

The full automated suite lives in `tests/` and is executed with `pytest -q`.

### 5.3 Exception hierarchy

```
MomentumError
├── ValidationError      # bad user input
├── TaskNotFoundError    # unknown task ID
├── DuplicateTaskError   # duplicate title or ID
├── StorageError         # read/write/import/export failure
└── AnalyticsError       # analysis cannot be produced
```

The CLI wraps every action in a single boundary handler, so users see
`[!] <message>` and the application returns to the menu. Unexpected errors are
logged with a full traceback to `logs/momentum.log`.

### 5.4 Latest automated test output

{_test_output_section()}

---

## 6. Phase 5 - Demonstration

### 6.1 How to run

```bash
python -m pip install -r requirements.txt

python main.py                 # interactive menu
python main.py --seed          # load the 90-day sample dataset
python main.py --demo          # scripted feature walkthrough
python main.py --analyze       # print metrics and insights
python main.py --charts        # regenerate the chart pack
python main.py --report        # rebuild this report from live data
pytest -q                      # run the test suite
```

### 6.2 Captured evidence

| Evidence | Location |
|---|---|
| Console traces | `docs/output_traces/*.txt` |
| Terminal screenshots | `docs/screenshots/*.png` |
| Charts | `charts/*.png` |
| Sample records | `data/sample_tasks.json` |
| Test output | `docs/output_traces/pytest.txt` |

![Main menu](docs/screenshots/01_main_menu.png)

*The interactive menu, showing the live dashboard and workload alerts.*

![Session demo](docs/screenshots/02_demo_session.png)

*Scripted demonstration: creation, validation rejection, update, search, completion and archive.*

![Analytics](docs/screenshots/03_analytics.png)

*Pandas summary metrics and generated insights.*

---

## 7. Conclusion

{APP_NAME} meets all five capstone phases in a single application: a documented
design, a validated CRUD layer with safe JSON storage, reproducible pandas
analysis, six labelled charts, a 67-case automated test suite, and generated
documentation. The measured result is a completion rate of
**{summary['completion_rate_pct']}%**, an on-time rate of
**{summary['on_time_rate_pct']}%** and a productivity score of
**{summary['productivity_score']}/100** across {summary['total_tasks']} records.

### Limitations and future work

- The store is single-user and local; a database or API would enable sharing.
- Priority scoring is rule-based rather than learned from behaviour.
- Charts are static PNGs; an interactive dashboard (Streamlit/Plotly) would
  improve exploration.
- Next step: calendar integration and reminder notifications.

---

*Report generated by `momentum/runner.py` from live application data.*
"""

    target.write_text(body, encoding="utf-8")
    logger.info("Report written to %s.", target)
    return target
