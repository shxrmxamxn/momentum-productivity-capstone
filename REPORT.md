# Momentum - Integrated Productivity Management System

**Author:** Aman Sharma | **Roll No:** 2601060055 | **GitHub:** https://github.com/shxrmxamxn
**Course:** Python Programming - Capstone Project
**Stack:** Python 3.11, pandas, matplotlib, tabulate, pytest
**Generated:** 2026-12-02 | **Version:** 1.0.0

---

## 1. Problem statement

Students and early-career professionals track work across notebooks, chat
messages and memory. The result is duplicated effort, missed deadlines and no
reliable answer to *"am I actually getting more productive?"*. Momentum solves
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

| Scenario                    | Category   |   Days left |   Est. hours |   Score | Priority   |
|-----------------------------|------------|-------------|--------------|---------|------------|
| Due today, high-stakes work | Work       |           0 |            8 |       9 | Critical   |
| Due in 4 days, study task   | Study      |           4 |            2 |       6 | High       |
| Due in 9 days, personal     | Personal   |           9 |            1 |       3 | Medium     |
| Due in 30 days, other       | Other      |          30 |            1 |       1 | Low        |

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
| Total tasks | 161 |
| Completed | 128 |
| Pending | 14 |
| In progress | 10 |
| Cancelled | 9 |
| Completion rate | 84.2% |
| On-time completion rate | 80.5% |
| Currently overdue | 17 |
| Average days to complete | 4.2 |
| Estimate accuracy | 84.2% |
| **Productivity score** | **83.1/100** |
| Current streak | 5 day(s) |
| Best streak | 7 day(s) |
| Active completion days | 60 |
| Period covered | 2026-09-04 to 2026-12-02 |

**Productivity score** = 0.5 x completion rate + 0.3 x on-time rate +
0.2 x estimate accuracy, giving a single 0-100 indicator that rewards finishing
work, finishing it on time, and planning effort realistically.

### 4.2 Category performance

| category   |   total |   completed |   pending |   completion_rate_pct |   on_time_rate_pct |   avg_days |
|------------|---------|-------------|-----------|-----------------------|--------------------|------------|
| Work       |      47 |          37 |         2 |                  84.1 |               78.4 |        4.6 |
| Study      |      43 |          35 |         6 |                  83.3 |               88.6 |        3.8 |
| Personal   |      27 |          20 |         2 |                  80   |               75   |        3.5 |
| Health     |      21 |          17 |         1 |                  89.5 |               76.5 |        4.1 |
| Other      |      13 |          11 |         2 |                  84.6 |               90.9 |        3.6 |
| Finance    |      10 |           8 |         1 |                  88.9 |               62.5 |        6.9 |

### 4.3 Generated insights

1. You completed 128 of 152 active tasks (84.2%), with a productivity score of 83.1/100.
2. On-time delivery is 80.5%; 17 task(s) are currently overdue and should be reviewed first.
3. Health has the strongest completion rate at 89.5% across 21 tasks.
4. Finance has the weakest on-time rate at 62.5%; consider tighter deadlines there.
5. Effort estimates are 84.2% accurate on average; tasks take 4.2 days from creation to completion.
6. Weekly throughput is rising: 10.2 tasks/week recently versus 6.5 tasks/week early in the period.
7. Your best completion streak is 7 day(s); the current streak ending at your latest completion is 5 day(s).

These sentences are generated from the DataFrame at run time, so they change
automatically as the task data changes.

### 4.4 Charts

### 01 Weekly Completion Trend

![Weekly created versus completed tasks with a 3-week rolling average.](charts/01_weekly_completion_trend.png)

*Weekly created versus completed tasks with a 3-week rolling average.*

### 02 Category Completion Rate

![Completion rate per category, sorted weakest to strongest.](charts/02_category_completion_rate.png)

*Completion rate per category, sorted weakest to strongest.*

### 03 Status Breakdown

![Share of tasks in each status.](charts/03_status_breakdown.png)

*Share of tasks in each status.*

### 04 Estimate Vs Actual

![Estimate accuracy: points on the dashed line were estimated perfectly.](charts/04_estimate_vs_actual.png)

*Estimate accuracy: points on the dashed line were estimated perfectly.*

### 05 Weekday Heatmap

![Completion density by weekday and week, highlighting productive days.](charts/05_weekday_heatmap.png)

*Completion density by weekday and week, highlighting productive days.*

### 06 Priority Breakdown

![Workload by priority and status.](charts/06_priority_breakdown.png)

*Workload by priority and status.*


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

| ID    | Area                             | Input                    | Expected result                   | Status   |
|-------|----------------------------------|--------------------------|-----------------------------------|----------|
| TC-01 | Valid task creation              | Complete payload         | Task saved with auto priority     | Pass     |
| TC-02 | Empty title                      | '   '                    | ValidationError                   | Pass     |
| TC-03 | Impossible date                  | 2026-02-30               | ValidationError                   | Pass     |
| TC-04 | Due before created               | due < created            | ValidationError                   | Pass     |
| TC-05 | Hours above range                | estimated_hours=25       | ValidationError                   | Pass     |
| TC-06 | Negative hours                   | estimated_hours=-1       | ValidationError                   | Pass     |
| TC-07 | Unknown category                 | category='Hobby'         | ValidationError                   | Pass     |
| TC-08 | Boundary hours                   | 0 and 24                 | Accepted                          | Pass     |
| TC-09 | Too many tags                    | 7 tags                   | ValidationError                   | Pass     |
| TC-10 | Priority rule - urgent work      | due today, Work, 8 h     | Critical                          | Pass     |
| TC-11 | Priority rule - distant personal | due +30 d, Personal, 1 h | Low                               | Pass     |
| TC-12 | Duplicate title                  | Same title twice         | DuplicateTaskError                | Pass     |
| TC-13 | Unknown task ID                  | T-9999                   | TaskNotFoundError                 | Pass     |
| TC-14 | Immutable task ID                | update task_id           | ValidationError                   | Pass     |
| TC-15 | Search by tag                    | 'exam'                   | Only matching tasks               | Pass     |
| TC-16 | Filter by status                 | status='Completed'       | Completed tasks only              | Pass     |
| TC-17 | Delete archives record           | delete T-0001            | Removed + archive entry           | Pass     |
| TC-18 | CSV export/import roundtrip      | 20 rows                  | 20 rows restored                  | Pass     |
| TC-19 | Missing CSV file                 | no such path             | StorageError                      | Pass     |
| TC-20 | Corrupt JSON + backup            | truncated file           | Recovered from backup             | Pass     |
| TC-21 | Corrupt JSON, no backup          | truncated file           | Quarantined, empty store          | Pass     |
| TC-22 | Empty analytics                  | 0 tasks                  | Zeroed metrics, placeholder chart | Pass     |
| TC-23 | Completion rate maths            | 2 of 4 decided           | 50.0%                             | Pass     |
| TC-24 | Seeded data determinism          | seed=42 twice            | Identical record count            | Pass     |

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

```text
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-8.3.3, pluggy-1.7.0
rootdir: C:\Users\amans\OneDrive\ドキュメント\Default Project\momentum-productivity
configfile: pytest.ini
testpaths: tests
collected 67 items

tests\test_analytics.py .........                                        [ 13%]
tests\test_charts.py ..                                                  [ 16%]
tests\test_cli.py .........                                              [ 29%]
tests\test_runner.py .....                                               [ 37%]
tests\test_seeding.py ..                                                 [ 40%]
tests\test_service.py ..............                                     [ 61%]
tests\test_storage.py ........                                           [ 73%]
tests\test_validators.py ..................                              [100%]

============================= 67 passed in 4.67s ==============================
```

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

Momentum meets all five capstone phases in a single application: a documented
design, a validated CRUD layer with safe JSON storage, reproducible pandas
analysis, six labelled charts, a 67-case automated test suite, and generated
documentation. The measured result is a completion rate of
**84.2%**, an on-time rate of
**80.5%** and a productivity score of
**83.1/100** across 161 records.

### Limitations and future work

- The store is single-user and local; a database or API would enable sharing.
- Priority scoring is rule-based rather than learned from behaviour.
- Charts are static PNGs; an interactive dashboard (Streamlit/Plotly) would
  improve exploration.
- Next step: calendar integration and reminder notifications.

---

*Report generated by `momentum/runner.py` from live application data.*
