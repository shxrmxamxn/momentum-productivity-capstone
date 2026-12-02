# Momentum — Integrated Productivity Management System

A single Python application for managing tasks, analysing productivity trends and
generating visual insights. Built as a capstone project covering design,
implementation, analytics, testing and documentation.

| Capstone submission | |
|---|---|
| **Author** | Aman Sharma |
| **Roll No.** | 2601060055 |
| **Course** | Python Programming - Capstone Project |
| **GitHub** | [@shxrmxamxn](https://github.com/shxrmxamxn) |
| **Submission PDF** | [Momentum_Capstone_Report_Aman_Sharma_2601060055.pdf](Momentum_Capstone_Report_Aman_Sharma_2601060055.pdf) |

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-2.x-150458?logo=pandas&logoColor=white)
![matplotlib](https://img.shields.io/badge/matplotlib-3.9-11557C?logo=matplotlib&logoColor=white)
![tests](https://img.shields.io/badge/tests-67%20passed-16A34A)
![license](https://img.shields.io/badge/license-MIT-2563EB)

---

## Overview

Most task lists record *what* to do but never answer *am I getting more
productive?* Momentum closes that loop:

- **Task management** — add, update, search, filter, complete and archive tasks
  stored in a validated JSON file.
- **Automatic prioritisation** — a documented urgency + importance + effort
  scoring rule, with manual override when judgement matters.
- **Productivity analysis** — pandas metrics for completion rate, on-time
  delivery, estimate accuracy, streaks and weekly throughput.
- **Visual insights** — six labelled matplotlib charts plus written insights
  generated from the data itself.
- **Robust engineering** — atomic saves, automatic backup recovery, a custom
  exception hierarchy and 67 automated tests.

Everything runs from one entry point: `python main.py`.

---

## Screenshots

| Main menu with live dashboard | Scripted feature demonstration |
|---|---|
| ![Main menu](docs/screenshots/01_main_menu.png) | ![Demo](docs/screenshots/02_demo_session.png) |

| Productivity analytics | Automated test results |
|---|---|
| ![Analytics](docs/screenshots/03_analytics.png) | ![Tests](docs/screenshots/04_test_results.png) |

---

## Quick start

```bash
# 1. Install dependencies
python -m pip install -r requirements.txt

# 2. Load the reproducible 90-day sample dataset (about 160 records)
python main.py --seed

# 3. Launch the interactive menu
python main.py
```

Or run the whole evidence pipeline in one command:

```bash
python main.py --all     # seed -> demo -> analytics -> charts -> REPORT.md
```

### Requirements

- Python 3.10+ (developed on 3.11)
- pandas, matplotlib, tabulate, pytest

---

## Command reference

| Command | What it does |
|---|---|
| `python main.py` | Interactive menu (default) |
| `python main.py --seed` | Regenerate and load the 90-day sample dataset |
| `python main.py --seed --days 30` | Seed a different window |
| `python main.py --demo` | Scripted end-to-end walkthrough |
| `python main.py --analyze` | Print metrics, tables and insights |
| `python main.py --charts` | Regenerate the six PNG charts |
| `python main.py --report` | Rebuild `REPORT.md` from live data |
| `python main.py --all` | Everything above, in order |
| `python -m pytest` | Run the 67-case test suite |
| `python scripts/build_pdf.py` | Rebuild the black-and-white submission PDF |

### Interactive menu

```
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
```

---

## Project structure

```
momentum-productivity/
├── main.py                  # single entry point (menu + scripted commands)
├── momentum/
│   ├── config.py            # paths, enums, weights, thresholds
│   ├── models.py            # Task dataclass and derived date properties
│   ├── validators.py        # field validation + priority scoring rule
│   ├── storage.py           # atomic JSON store, backup, archive, CSV I/O
│   ├── service.py           # CRUD, search, filters, status transitions
│   ├── analytics.py         # pandas metrics, trends, streaks, insights
│   ├── charts.py            # six labelled matplotlib charts
│   ├── cli.py               # menu interface and validated prompts
│   ├── formatting.py        # console tables and dashboard rendering
│   ├── seeding.py           # deterministic sample-data generator
│   ├── runner.py            # seeding, demo, exports, report builder
│   ├── exceptions.py        # custom exception hierarchy
│   ├── logger.py            # rotating file log
│   └── console.py           # UTF-8 console setup
├── tests/                   # 67 pytest cases
├── scripts/
│   ├── seed_data.py         # regenerate data/sample_tasks.json
│   ├── make_screenshots.py  # render console traces as PNG screenshots
│   └── build_pdf.py         # build the submission PDF (black and white)
├── data/
│   ├── tasks.json           # live store (schema-versioned)
│   ├── sample_tasks.json    # shipped sample records
│   ├── archive.json         # deleted tasks retained for audit
│   └── corrupt/             # quarantined unreadable files
├── charts/                  # generated PNG charts
├── docs/
│   ├── output_traces/       # raw console output evidence
│   └── screenshots/         # rendered terminal screenshots
├── REPORT.md                # generated capstone report
├── Momentum_Capstone_Report_Aman_Sharma_2601060055.pdf
└── requirements.txt
```

---

## Data model

| Field | Type | Required | Rule |
|---|---|---|---|
| `task_id` | string | auto | `T-0001` format, unique, immutable |
| `title` | string | yes | 1–120 characters, unique (case-insensitive) |
| `description` | string | no | up to 500 characters |
| `category` | enum | yes | Study, Work, Personal, Health, Finance, Other |
| `priority` | enum | auto/manual | Critical, High, Medium, Low |
| `priority_source` | enum | yes | `auto` or `manual` |
| `status` | enum | yes | Pending, In Progress, Completed, Cancelled |
| `created_at` | date | yes | `YYYY-MM-DD` |
| `due_date` | date | yes | cannot precede `created_at` |
| `completed_at` | date | conditional | set only when status is Completed |
| `estimated_hours` | float | no | 0–24 |
| `actual_hours` | float | no | 0–24 |
| `tags` | list | no | maximum 6 unique tags |
| `notes` | string | no | up to 500 characters |

### Priority rule

```
score = urgency (0-5) + category importance (0-3) + effort (0-1)

urgency      <=0 days -> 5, <=2 -> 4, <=5 -> 3, <=10 -> 2, <=20 -> 1, else 0
importance   Work/Study 3, Finance/Health 2, Personal/Other 1
effort       1 when estimated_hours >= 8, else 0
thresholds   >=7 Critical, >=5 High, >=3 Medium, else Low
```

Set `priority_source = manual` in the update menu to override the rule; the
override is preserved until the user explicitly returns to automatic mode.

### Task lifecycle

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
```

---

## Productivity analytics

| Metric | Definition |
|---|---|
| Completion rate | Completed ÷ (total − cancelled) |
| On-time rate | Completed on or before due date ÷ completed |
| Overdue tasks | Unfinished tasks past their due date |
| Average days to complete | Mean of `completed_at − created_at` |
| Estimate accuracy | 1 − mean relative error between estimated and actual hours |
| Productivity score | 0.5 × completion + 0.3 × on-time + 0.2 × estimate accuracy |
| Streaks | Consecutive days with at least one completion |
| Weekly throughput | Completions per ISO week, with a 3-week rolling average |

### Charts

| Weekly flow | Category completion |
|---|---|
| ![](charts/01_weekly_completion_trend.png) | ![](charts/02_category_completion_rate.png) |

| Status breakdown | Estimate vs actual |
|---|---|
| ![](charts/03_status_breakdown.png) | ![](charts/04_estimate_vs_actual.png) |

| Weekday heatmap | Priority mix |
|---|---|
| ![](charts/05_weekday_heatmap.png) | ![](charts/06_priority_breakdown.png) |

All charts are regenerated from live data with `python main.py --charts`.

---

## Testing

```bash
python -m pytest            # 67 passed
python -m pytest -v         # verbose, one line per test
```

Coverage includes:

- **Valid inputs** — creation, updates, completion, CSV roundtrip, report build.
- **Invalid inputs** — empty titles, impossible dates, bad enums, out-of-range
  hours, duplicate titles, unknown IDs, missing files.
- **Boundary inputs** — 0 and 24 hours, due date equal to creation date, six vs
  seven tags, empty dataset analytics and placeholder charts.
- **Recovery** — corrupt JSON with and without a backup, CSV without a title
  column, unexpected CLI errors.

Latest raw output: [`docs/output_traces/pytest.txt`](docs/output_traces/pytest.txt).

---

## Error handling

```
MomentumError
├── ValidationError      # bad user input
├── TaskNotFoundError    # unknown task ID
├── DuplicateTaskError   # duplicate title or ID
├── StorageError         # read/write/import/export failure
└── AnalyticsError       # analysis cannot be produced
```

- Every CLI action is wrapped in one boundary handler: users see
  `[!] <message>` and the menu continues.
- Unexpected failures are logged with a full traceback to `logs/momentum.log`.
- Saves are atomic (`tasks.json.tmp` → `os.replace`).
- Every save refreshes `data/tasks.backup.json`.
- An unreadable primary file is moved to `data/corrupt/` and the backup loads.

---

## Sample records

`data/sample_tasks.json` contains a deterministic 90-day dataset generated with
`seed=42`: roughly 160 tasks across all six categories, with realistic
completion, cancellation, on-time and overdue patterns.

Regenerate it with:

```bash
python scripts/seed_data.py
```

---

## Documentation

- **[Submission PDF](Momentum_Capstone_Report_Aman_Sharma_2601060055.pdf)** —
  print-ready black-and-white report; colour appears only in the charts.
- **[REPORT.md](REPORT.md)** — full capstone report with design decisions,
  live metrics, generated insights and test evidence.
- **[docs/output_traces/](docs/output_traces/)** — raw console output from every
  demonstrated command.

### Phase mapping

| Phase | Deliverable | Where |
|---|---|---|
| 1 — Design & planning | Data dictionary, category logic, priority rule, storage design | `REPORT.md` §2, `momentum/config.py` |
| 2 — Implementation & storage | CRUD, validation, atomic JSON, CSV I/O | `momentum/service.py`, `storage.py`, `cli.py` |
| 3 — Analysis & visualisation | pandas metrics, insights, six charts | `momentum/analytics.py`, `charts.py`, `charts/` |
| 4 — Testing & exceptions | 67 pytest cases, recovery, logging | `tests/`, `momentum/exceptions.py` |
| 5 — Report & demonstration | README, REPORT.md, screenshots, traces | `README.md`, `REPORT.md`, `docs/` |

---

## Limitations and future work

- Single-user local store; a database or REST API would enable collaboration.
- Priority scoring is rule-based rather than learned from behaviour.
- Charts are static PNGs; an interactive dashboard would improve exploration.
- Planned: calendar integration, reminders and recurring tasks.

---

## Author

**Aman Sharma** — Roll No. **2601060055**
Python Programming - Capstone Project

- GitHub: [@shxrmxamxn](https://github.com/shxrmxamxn)
- Repository: [momentum-productivity-capstone](https://github.com/shxrmxamxn/momentum-productivity-capstone)

---

## License

MIT — see [LICENSE](LICENSE).
