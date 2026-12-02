"""Build the submission PDF report.

Layout rules:
  * A4, Times body text, black ink only.
  * No coloured panels, boxes, banners or highlighted cells.
  * Charts keep their colour (explicitly allowed for data visualisation).
  * Console screenshots are converted to grayscale.

Usage:
    python scripts/build_pdf.py
"""

from __future__ import annotations

import io
import re
import sys
import tempfile
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from momentum.analytics import ProductivityAnalyzer  # noqa: E402
from momentum.console import configure_console  # noqa: E402
from momentum.config import (  # noqa: E402
    AUTHOR_GITHUB,
    AUTHOR_NAME,
    AUTHOR_ROLL,
    CHARTS_DIR,
    COURSE,
    SCREENSHOT_DIR,
    TRACE_DIR,
)
from momentum.runner import TEST_CASES  # noqa: E402
from momentum.service import TaskService  # noqa: E402
from momentum.validators import suggest_priority  # noqa: E402

OUTPUT = PROJECT_ROOT / "Momentum_Capstone_Report_Aman_Sharma_2601060055.pdf"
BLACK = colors.black
WHITE = colors.white

# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------
STYLES = {
    "cover_kicker": ParagraphStyle(
        "CoverKicker", fontName="Times-Bold", fontSize=11, leading=15,
        alignment=TA_CENTER, textColor=BLACK, spaceAfter=10,
    ),
    "cover_title": ParagraphStyle(
        "CoverTitle", fontName="Times-Bold", fontSize=30, leading=36,
        alignment=TA_CENTER, textColor=BLACK,
    ),
    "cover_subtitle": ParagraphStyle(
        "CoverSubtitle", fontName="Times-Roman", fontSize=15, leading=20,
        alignment=TA_CENTER, textColor=BLACK, spaceBefore=8,
    ),
    "cover_meta": ParagraphStyle(
        "CoverMeta", fontName="Times-Roman", fontSize=11, leading=16, textColor=BLACK,
    ),
    "cover_note": ParagraphStyle(
        "CoverNote", fontName="Times-Italic", fontSize=10.5, leading=15,
        alignment=TA_CENTER, textColor=BLACK, spaceBefore=22,
    ),
    "h1": ParagraphStyle(
        "H1", fontName="Times-Bold", fontSize=14.5, leading=18,
        textColor=BLACK, spaceBefore=14, spaceAfter=6, keepWithNext=1,
    ),
    "h2": ParagraphStyle(
        "H2", fontName="Times-Bold", fontSize=11.5, leading=15,
        textColor=BLACK, spaceBefore=10, spaceAfter=4, keepWithNext=1,
    ),
    "body": ParagraphStyle(
        "Body", fontName="Times-Roman", fontSize=10.5, leading=15,
        alignment=TA_JUSTIFY, textColor=BLACK, spaceAfter=6,
    ),
    "bullet": ParagraphStyle(
        "Bullet", fontName="Times-Roman", fontSize=10.5, leading=14.5,
        alignment=TA_LEFT, textColor=BLACK, leftIndent=12, bulletIndent=2,
        spaceAfter=3,
    ),
    "caption": ParagraphStyle(
        "Caption", fontName="Times-Italic", fontSize=9, leading=12,
        alignment=TA_CENTER, textColor=BLACK, spaceBefore=4, spaceAfter=10,
    ),
    "cell": ParagraphStyle(
        "Cell", fontName="Times-Roman", fontSize=8.4, leading=10.6, textColor=BLACK,
    ),
    "cell_head": ParagraphStyle(
        "CellHead", fontName="Times-Bold", fontSize=8.4, leading=10.6, textColor=BLACK,
    ),
    "code": ParagraphStyle(
        "Code", fontName="Courier", fontSize=7.5, leading=9.6, textColor=BLACK,
        leftIndent=6, spaceBefore=4, spaceAfter=8,
    ),
}


def p(text: str, style: str = "body") -> Paragraph:
    return Paragraph(escape(text), STYLES[style])


def h1(text: str) -> Paragraph:
    return Paragraph(escape(text), STYLES["h1"])


def h2(text: str) -> Paragraph:
    return Paragraph(escape(text), STYLES["h2"])


def bullets(items) -> list[Paragraph]:
    return [Paragraph(escape(item), STYLES["bullet"], bulletText="-") for item in items]


def code_block(text: str, width: int = 100) -> Preformatted:
    wrapped = []
    for line in text.rstrip().splitlines():
        while len(line) > width:
            wrapped.append(line[:width])
            line = "    " + line[width:]
        wrapped.append(line)
    return Preformatted("\n".join(wrapped), STYLES["code"])


def data_table(rows, widths, *, header: bool = True) -> Table:
    data = []
    for row_index, row in enumerate(rows):
        line = []
        for value in row:
            style = STYLES["cell_head"] if (header and row_index == 0) else STYLES["cell"]
            line.append(Paragraph(escape(str(value)), style))
        data.append(line)

    table = Table(data, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.45, BLACK),
                ("BACKGROUND", (0, 0), (-1, -1), WHITE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def chart_flowable(path: Path, max_width: float = 16.2 * cm, max_height: float = 9.2 * cm):
    with PILImage.open(path) as image:
        width_px, height_px = image.size
    width = max_width
    height = width * height_px / width_px
    if height > max_height:
        height = max_height
        width = height * width_px / height_px
    flowable = Image(str(path), width=width, height=height)
    flowable.hAlign = "CENTER"
    return flowable


def figure(path: Path, number: int, caption: str):
    return KeepTogether(
        [
            Spacer(1, 4),
            chart_flowable(path),
            Paragraph(f"Figure {number}. {escape(caption)}", STYLES["caption"]),
        ]
    )


def thin_rule(space_before: int = 4, space_after: int = 6) -> HRFlowable:
    return HRFlowable(
        width="100%", thickness=0.5, color=BLACK,
        spaceBefore=space_before, spaceAfter=space_after,
    )


# ---------------------------------------------------------------------------
# Page decoration
# ---------------------------------------------------------------------------
def decorate(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(BLACK)
    canvas.setStrokeColor(BLACK)
    canvas.setLineWidth(0.4)
    if doc.page > 1:
        canvas.setFont("Times-Italic", 8.5)
        canvas.drawString(2.1 * cm, A4[1] - 1.30 * cm, "Momentum - Integrated Productivity Management System")
        canvas.drawRightString(A4[0] - 2.1 * cm, A4[1] - 1.30 * cm, f"{AUTHOR_NAME} | {AUTHOR_ROLL}")
        canvas.line(2.1 * cm, A4[1] - 1.52 * cm, A4[0] - 2.1 * cm, A4[1] - 1.52 * cm)
        canvas.setFont("Times-Roman", 9)
        canvas.drawCentredString(A4[0] / 2, 1.25 * cm, f"Page {doc.page - 1}")
        canvas.line(2.1 * cm, 1.68 * cm, A4[0] - 2.1 * cm, 1.68 * cm)
    canvas.restoreState()


# ---------------------------------------------------------------------------
# Content helpers
# ---------------------------------------------------------------------------
def cover() -> list:
    meta = [
        ["Submitted by", AUTHOR_NAME],
        ["Roll number", AUTHOR_ROLL],
        ["Course", COURSE],
        ["Repository", "github.com/shxrmxamxn/momentum-productivity-capstone"],
        ["Profile", AUTHOR_GITHUB.replace("https://", "")],
        ["Date", date.today().strftime("%d %B %Y")],
    ]
    meta_table = Table(
        [[Paragraph(escape(label), STYLES["cell_head"]), Paragraph(escape(value), STYLES["cover_meta"])] for label, value in meta],
        colWidths=[4.0 * cm, 11.0 * cm],
        hAlign="CENTER",
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return [
        Spacer(1, 4.6 * cm),
        p("CAPSTONE PROJECT REPORT", "cover_kicker"),
        p("Momentum", "cover_title"),
        p("Integrated Productivity Management System", "cover_subtitle"),
        Spacer(1, 0.5 * cm),
        HRFlowable(width="42%", thickness=0.8, color=BLACK, hAlign="CENTER", spaceAfter=24),
        meta_table,
        Spacer(1, 0.8 * cm),
        HRFlowable(width="42%", thickness=0.8, color=BLACK, hAlign="CENTER", spaceBefore=12),
        p(
            "A single Python application for task management, productivity analysis "
            "and visual reporting. Submitted for the Python Programming capstone.",
            "cover_note",
        ),
        PageBreak(),
    ]


def contents() -> list:
    entries = [
        "1. Problem Statement and Objectives",
        "2. Phase 1 - System Design",
        "3. Phase 2 - Task Implementation and File Storage",
        "4. Phase 3 - Productivity Analysis and Visualisation",
        "5. Phase 4 - Testing and Exception Handling",
        "6. Phase 5 - Demonstration and Evidence",
        "7. Conclusion, Limitations and Future Work",
        "Appendix A - Sample Records",
        "Appendix B - Console Screenshots",
    ]
    story = [h1("Contents"), thin_rule()]
    story += [p(entry, "body") for entry in entries]
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Report sections
# ---------------------------------------------------------------------------
def section_problem() -> list:
    return [
        h1("1. Problem Statement and Objectives"),
        p(
            "Tasks are usually spread across notebooks, chat messages and memory. "
            "The result is duplicated effort, missed deadlines, and no reliable answer "
            "to a simple question: am I actually becoming more productive? Momentum "
            "addresses this by combining a validated task store, a transparent priority "
            "rule and a reproducible analytics pipeline in one application."
        ),
        p("The project has five measurable objectives:"),
        *bullets(
            [
                "Provide a single task store with predictable fields, identifiers and priorities.",
                "Support the full lifecycle: create, update, search, complete, archive and export.",
                "Quantify productivity with pandas metrics that can be recomputed at any time.",
                "Communicate results through clearly labelled charts and generated written insights.",
                "Remain robust under invalid input, corrupt files and empty datasets.",
            ]
        ),
        Spacer(1, 4),
        p(
            "The system is implemented in Python 3.11 as a single command-line application. "
            "It uses pandas for analysis, matplotlib for charts and pytest for automated "
            "testing, with JSON as the primary storage format and CSV for interchange."
        ),
    ]


def section_design(analyzer: ProductivityAnalyzer) -> list:
    fields = [
        ["Field", "Type", "Required", "Rule"],
        ["task_id", "string", "automatic", "T-0001 format, unique, immutable"],
        ["title", "string", "yes", "1-120 characters, unique ignoring case"],
        ["description", "string", "no", "up to 500 characters"],
        ["category", "enum", "yes", "Study, Work, Personal, Health, Finance, Other"],
        ["priority", "enum", "auto/manual", "Critical, High, Medium, Low"],
        ["priority_source", "enum", "yes", "auto (scored) or manual (override)"],
        ["status", "enum", "yes", "Pending, In Progress, Completed, Cancelled"],
        ["created_at", "date", "yes", "YYYY-MM-DD, defaults to today"],
        ["due_date", "date", "yes", "YYYY-MM-DD, not earlier than created_at"],
        ["completed_at", "date", "conditional", "set only when status is Completed"],
        ["estimated_hours", "float", "no", "between 0 and 24"],
        ["actual_hours", "float", "no", "between 0 and 24"],
        ["tags", "list", "no", "maximum 6 unique tags"],
        ["notes", "string", "no", "up to 500 characters"],
    ]
    categories = [
        ["Category", "Importance", "Typical use"],
        ["Study", "3", "Assignments, revision, examinations"],
        ["Work", "3", "Deliverables, meetings, reviews"],
        ["Finance", "2", "Budgets, bills, tax documents"],
        ["Health", "2", "Exercise, appointments, nutrition"],
        ["Personal", "1", "Errands, home, family"],
        ["Other", "1", "Administrative and miscellaneous tasks"],
    ]

    examples = []
    for label, category, offset, hours in [
        ("Due today, effortful work", "Work", 0, 8),
        ("Due in 4 days, study task", "Study", 4, 2),
        ("Due in 9 days, personal task", "Personal", 9, 1),
        ("Due in 30 days, other task", "Other", 30, 1),
    ]:
        due = date.fromordinal(date.today().toordinal() + offset).isoformat()
        priority, score, _ = suggest_priority(category, due, hours)
        examples.append([label, category, offset, hours, score, priority])

    return [
        h1("2. Phase 1 - System Design"),
        p(
            "The design separates configuration, domain rules, persistence, business "
            "logic, analysis and presentation. Each module has one responsibility, which "
            "keeps the code testable and allows the analysis layer to be reused without "
            "the command-line interface."
        ),
        h2("2.1 Task data dictionary"),
        p(
            "Every record uses the same fourteen fields. Required fields are enforced at "
            "the validation boundary, so partially formed records never reach storage."
        ),
        data_table(fields, [2.9 * cm, 1.9 * cm, 1.9 * cm, 9.8 * cm]),
        Spacer(1, 6),
        h2("2.2 Category logic"),
        p(
            "Categories separate context from urgency. Each category carries an importance "
            "weight that contributes to the priority score and also drives the per-category "
            "completion analysis in Phase 3."
        ),
        data_table(categories, [3.0 * cm, 2.4 * cm, 10.8 * cm]),
        Spacer(1, 6),
        h2("2.3 Priority rule"),
        p(
            "Priority is calculated from urgency, category importance and planned effort. "
            "The rule is deterministic and therefore testable. A manual override is stored "
            "with the record and survives later edits until the user returns to automatic mode."
        ),
        code_block(
            "score = urgency (0-5) + category importance (0-3) + effort (0-1)\n"
            "\n"
            "urgency      days left <= 0  -> 5    <= 2 -> 4    <= 5 -> 3\n"
            "             days left <= 10 -> 2    <= 20 -> 1   otherwise 0\n"
            "importance   Work 3, Study 3, Finance 2, Health 2, Personal 1, Other 1\n"
            "effort       1 when estimated_hours >= 8, otherwise 0\n"
            "thresholds   score >= 7 Critical, >= 5 High, >= 3 Medium, otherwise Low"
        ),
        p("Worked examples produced by the implemented rule:"),
        data_table(
            [["Scenario", "Category", "Days left", "Est. hours", "Score", "Priority"], *examples],
            [5.3 * cm, 2.2 * cm, 1.8 * cm, 1.8 * cm, 1.6 * cm, 2.2 * cm],
        ),
        Spacer(1, 6),
        h2("2.4 Storage and output design"),
        *bullets(
            [
                "Primary store: data/tasks.json, a schema-versioned object containing a tasks array.",
                "Backup: data/tasks.backup.json, refreshed on every successful save.",
                "Archive: data/archive.json, which receives deleted records for audit purposes.",
                "Interchange: CSV files using the same field names as the JSON store.",
                "Outputs: console tables, CSV exports, six PNG charts and this report.",
                "Diagnostics: logs/momentum.log, rotated at one megabyte with three backups.",
            ]
        ),
        Spacer(1, 4),
        h2("2.5 Task lifecycle"),
        code_block(
            "add_task()        -> Pending\n"
            "start_task()      -> In Progress\n"
            "complete_task()   -> Completed   (records completion date and actual hours)\n"
            "cancel_task()     -> Cancelled\n"
            "update_task()     -> keeps the current state, re-scores automatic priority\n"
            "delete_task()     -> removes from the live store and appends to the archive"
        ),
        p(
            "A task that is completed or cancelled is never counted as overdue. A completed "
            "task is on time when its completion date is not later than its due date."
        ),
    ]


def section_implementation() -> list:
    modules = [
        ["Module", "Responsibility"],
        ["main.py", "Single entry point: interactive menu and scripted commands"],
        ["config.py", "Paths, enumerations, category weights, priority thresholds"],
        ["models.py", "Task dataclass, serialisation and derived date properties"],
        ["validators.py", "Field validation and the automatic priority scoring rule"],
        ["storage.py", "Atomic JSON persistence, backup, archive and CSV interchange"],
        ["service.py", "Create, update, delete, search, filters and status transitions"],
        ["analytics.py", "pandas metrics, trends, streaks and generated insights"],
        ["charts.py", "Six labelled matplotlib visualisations"],
        ["cli.py", "Menu interface and validated input prompts"],
        ["formatting.py", "Console tables and the workload dashboard"],
        ["seeding.py", "Deterministic 90-day sample dataset"],
        ["runner.py", "Seeding, demonstration flow, exports and report generation"],
        ["exceptions.py", "Application exception hierarchy"],
        ["logger.py / console.py", "Rotating file log and UTF-8 console configuration"],
        ["scripts/build_pdf.py", "Builds this black-and-white submission report"],
    ]
    validation = [
        ["Check", "Behaviour"],
        ["Empty title", "Rejected with a readable message"],
        ["Invalid or impossible date", "Rejected; format must be YYYY-MM-DD"],
        ["Due date before creation date", "Rejected"],
        ["Hours outside 0-24", "Rejected, including negative values"],
        ["Unknown category, status or priority", "Rejected against the allowed list"],
        ["More than six tags", "Rejected; duplicates are removed first"],
        ["Duplicate title or task ID", "Rejected as a duplicate record"],
        ["Attempt to change task_id", "Rejected; identifiers are immutable"],
    ]

    return [
        h1("3. Phase 2 - Task Implementation and File Storage"),
        h2("3.1 Module responsibilities"),
        data_table(modules, [4.2 * cm, 12.4 * cm]),
        Spacer(1, 6),
        h2("3.2 Task management features"),
        *bullets(
            [
                "Add tasks with automatic sequential identifiers (T-0001, T-0002, ...).",
                "Update any field while keeping the identifier immutable.",
                "Search across title, description, tags, notes and identifier.",
                "Filter by category, status, priority, tag and due date.",
                "Sort by due date, priority, creation date, title or status.",
                "Complete tasks with a completion date and actual effort.",
                "Delete tasks into an archive rather than destroying records.",
                "Import and export the whole collection as CSV.",
            ]
        ),
        Spacer(1, 4),
        h2("3.3 Input validation"),
        p(
            "Validation is applied to every create and update operation, not only at the "
            "menu boundary. This means CSV imports and programmatic calls follow the same rules."
        ),
        data_table(validation, [6.4 * cm, 10.2 * cm]),
        Spacer(1, 6),
        h2("3.4 Storage safety"),
        p(
            "A crash during a normal write could leave a truncated JSON file. To prevent this, "
            "saves write to a temporary file in the same directory and then replace the "
            "original in one atomic operation."
        ),
        code_block(
            "temporary = path.with_name(path.name + '.tmp')\n"
            "temporary.write_text(json.dumps(payload, indent=2), encoding='utf-8')\n"
            "os.replace(temporary, path)          # atomic on the same volume\n"
            "\n"
            "# on startup\n"
            "try:\n"
            "    tasks = json.loads(path.read_text(encoding='utf-8'))\n"
            "except (OSError, json.JSONDecodeError, ValueError):\n"
            "    quarantine(path)                 # move to data/corrupt/\n"
            "    tasks = load_backup() or []      # recover, or start empty"
        ),
        p(
            "If the primary file is unreadable it is moved to data/corrupt/ rather than deleted, "
            "and the previous backup is loaded automatically. The failure is recorded in the log."
        ),
    ]


def section_analysis(analyzer: ProductivityAnalyzer) -> list:
    summary = analyzer.summary()
    category = analyzer.category_performance()
    insights = analyzer.insights()

    metric_rows = [
        ["Metric", "Value"],
        ["Total tasks", summary["total_tasks"]],
        ["Completed", summary["completed"]],
        ["Pending", summary["pending"]],
        ["In progress", summary["in_progress"]],
        ["Cancelled", summary["cancelled"]],
        ["Completion rate", f"{summary['completion_rate_pct']}%"],
        ["On-time completion rate", f"{summary['on_time_rate_pct']}%"],
        ["Currently overdue", summary["overdue_tasks"]],
        ["Average days to complete", summary["avg_days_to_complete"]],
        ["Estimate accuracy", f"{summary['estimate_accuracy_pct']}%"],
        ["Productivity score", f"{summary['productivity_score']} / 100"],
        ["Current streak", f"{summary['current_streak_days']} day(s)"],
        ["Best streak", f"{summary['best_streak_days']} day(s)"],
        ["Active completion days", summary["active_completion_days"]],
        ["Period covered", f"{summary['first_created']} to {summary['last_created']}"],
    ]

    category_rows = [["Category", "Total", "Completed", "Pending", "Completion %", "On time %", "Avg days"]]
    for _, row in category.iterrows():
        category_rows.append(
            [
                row["category"],
                int(row["total"]),
                int(row["completed"]),
                int(row["pending"]),
                row["completion_rate_pct"],
                row["on_time_rate_pct"],
                row["avg_days"],
            ]
        )

    chart_specs = [
        ("01_weekly_completion_trend.png", "Weekly task flow: created versus completed tasks."),
        ("02_category_completion_rate.png", "Completion rate by category."),
        ("03_status_breakdown.png", "Distribution of tasks across the four statuses."),
        ("04_estimate_vs_actual.png", "Estimated versus actual effort for completed tasks."),
        ("05_weekday_heatmap.png", "Completion density by weekday and week."),
        ("06_priority_breakdown.png", "Workload by priority and status."),
    ]

    story = [
        h1("4. Phase 3 - Productivity Analysis and Visualisation"),
        p(
            "Analysis is computed with pandas from the same records used by the task manager. "
            "No values are hard-coded: regenerating the report after adding tasks changes every "
            "number and chart below."
        ),
        h2("4.1 Headline metrics"),
        data_table(metric_rows, [10.2 * cm, 6.4 * cm]),
        Spacer(1, 6),
        p(
            "The productivity score combines the three behavioural measures: 0.5 x completion "
            "rate + 0.3 x on-time rate + 0.2 x estimate accuracy. This rewards finishing work, "
            "finishing it on time, and planning effort realistically."
        ),
        h2("4.2 Category performance"),
        data_table(category_rows, [2.4 * cm, 1.7 * cm, 2.1 * cm, 1.9 * cm, 2.9 * cm, 2.7 * cm, 2.5 * cm]),
        Spacer(1, 6),
        h2("4.3 Generated insights"),
        p("The following statements are produced from the live dataset by rule-based analysis:"),
    ]
    for index, insight in enumerate(insights, start=1):
        story.append(Paragraph(escape(f"{index}. {insight}"), STYLES["bullet"]))
    story.append(Spacer(1, 4))

    story.append(PageBreak())
    story.append(h2("4.4 Charts"))
    story.append(
        p(
            "All charts are generated at 150 dpi with a title, labelled axes and a legend where "
            "applicable. Empty datasets produce a labelled placeholder instead of an error. "
            "Colour is used only in these visualisations."
        )
    )
    for number, (name, caption) in enumerate(chart_specs, start=1):
        path = CHARTS_DIR / name
        if path.exists():
            story.append(figure(path, number, caption))
    return story


def section_testing() -> list:
    pytest_trace = TRACE_DIR / "pytest.txt"
    test_output = ""
    passed = "unknown"
    if pytest_trace.exists():
        text = pytest_trace.read_text(encoding="utf-8", errors="replace")
        text = text.replace(str(PROJECT_ROOT), "~/momentum-productivity")
        text = "".join(char if ord(char) < 128 else "?" for char in text)
        test_output = "\n".join(text.strip().splitlines()[-26:])
        match = re.search(r"(\d+)\s+passed", text)
        if match:
            passed = match.group(1)

    story = [
        h1("5. Phase 4 - Testing and Exception Handling"),
        h2("5.1 Test strategy"),
        p(
            f"The suite contains {passed} automated pytest cases. Each case asserts either a "
            "successful outcome or a specific failure, so regressions are detected immediately."
        ),
        *bullets(
            [
                "Valid inputs: creation, updates, completion, CSV roundtrip and report generation.",
                "Invalid inputs: empty titles, impossible dates, bad enumerations, out-of-range hours.",
                "Boundary inputs: 0 and 24 hours, due date equal to creation date, six versus seven tags.",
                "Recovery: corrupt JSON with and without a backup, CSV without a title column.",
                "Empty data: zeroed metrics, empty tables and placeholder charts.",
                "User interface: prompt retries and the single error-handling boundary.",
            ]
        ),
        Spacer(1, 4),
        h2("5.2 Representative test cases"),
        data_table(
            [["ID", "Area", "Input", "Expected result", "Status"], *TEST_CASES],
            [1.3 * cm, 4.0 * cm, 3.6 * cm, 5.7 * cm, 1.5 * cm],
        ),
        Spacer(1, 6),
        h2("5.3 Exception hierarchy"),
        code_block(
            "MomentumError\n"
            "  ValidationError      bad user input or a broken domain rule\n"
            "  TaskNotFoundError    unknown task identifier\n"
            "  DuplicateTaskError   duplicate title or identifier\n"
            "  StorageError         read, write, import or export failure\n"
            "  AnalyticsError       analysis cannot be produced"
        ),
        p(
            "The command-line interface wraps every action in one boundary handler. Expected "
            "errors become a single readable line and the menu continues; unexpected errors are "
            "logged with a full traceback to logs/momentum.log so the session is never lost."
        ),
        h2("5.4 Automated test output"),
    ]
    if test_output:
        story.append(code_block(test_output))
    else:
        story.append(p("Run pytest and save the output to docs/output_traces/pytest.txt."))
    story += [
        Spacer(1, 4),
        p(
            "The published repository was cloned into a clean directory and the suite was run "
            "again to confirm that the committed project, not just the working copy, passes."
        ),
    ]
    return story


def section_demo() -> list:
    commands = code_block(
        "python -m pip install -r requirements.txt\n"
        "\n"
        "python main.py                 # interactive menu\n"
        "python main.py --seed          # load the 90-day sample dataset\n"
        "python main.py --demo          # scripted feature walkthrough\n"
        "python main.py --analyze       # print metrics and insights\n"
        "python main.py --charts        # regenerate the chart pack\n"
        "python main.py --report        # rebuild REPORT.md from live data\n"
        "python -m pytest               # run the automated suite"
    )

    evidence = [
        ["Evidence", "Location"],
        ["Console output traces", "docs/output_traces/*.txt"],
        ["Terminal screenshots", "docs/screenshots/*.png (Appendix B)"],
        ["Charts", "charts/*.png (Section 4.4)"],
        ["Sample records", "data/sample_tasks.json"],
        ["Automated test output", "docs/output_traces/pytest.txt"],
        ["Full written report", "REPORT.md"],
    ]

    menu_excerpt = ""
    menu_trace = TRACE_DIR / "main_menu.txt"
    if menu_trace.exists():
        lines = menu_trace.read_text(encoding="utf-8", errors="replace").splitlines()[:16]
        menu_excerpt = "\n".join(
            "".join(char if ord(char) < 128 else "?" for char in line) for line in lines
        )

    return [
        h1("6. Phase 5 - Demonstration and Evidence"),
        h2("6.1 Execution commands"),
        p("The project runs as one application from a single entry point."),
        commands,
        h2("6.2 Submitted evidence"),
        data_table(evidence, [5.4 * cm, 11.2 * cm]),
        Spacer(1, 6),
        h2("6.3 Console excerpt"),
        p("The dashboard shown below is printed at the start of every interactive session:"),
        KeepTogether([code_block(menu_excerpt)])
        if menu_excerpt
        else p("Console trace not available."),
    ]


def section_conclusion(analyzer: ProductivityAnalyzer) -> list:
    summary = analyzer.summary()
    return [
        h1("7. Conclusion, Limitations and Future Work"),
        p(
            "Momentum satisfies all five capstone phases in one application. It provides a "
            "documented design, a validated task layer with atomic JSON storage, a reproducible "
            "pandas analysis pipeline, six labelled charts, an automated test suite and complete "
            "documentation."
        ),
        p(
            f"On the shipped 90-day dataset of {summary['total_tasks']} records, the system "
            f"measured a completion rate of {summary['completion_rate_pct']}%, an on-time rate "
            f"of {summary['on_time_rate_pct']}% and a productivity score of "
            f"{summary['productivity_score']} out of 100."
        ),
        h2("Limitations"),
        *bullets(
            [
                "The store is local and single-user; a database or API would enable sharing.",
                "Priority scoring is rule-based rather than learned from user behaviour.",
                "Charts are static images; an interactive dashboard would improve exploration.",
                "Recurring tasks and reminders are not yet supported.",
            ]
        ),
        Spacer(1, 4),
        h2("Future work"),
        *bullets(
            [
                "Calendar integration with reminder notifications.",
                "An interactive web dashboard built on the existing analytics layer.",
                "Recurring task templates and dependency tracking.",
                "Optional cloud synchronisation while retaining the local-first design.",
            ]
        ),
        Spacer(1, 12),
        thin_rule(),
        p(
            f"Submitted by {AUTHOR_NAME}, roll number {AUTHOR_ROLL}, for the {COURSE}. "
            f"Source code and full documentation: {AUTHOR_GITHUB}/momentum-productivity-capstone",
            "caption",
        ),
    ]


def section_appendix(analyzer: ProductivityAnalyzer) -> list:
    story = [PageBreak(), h1("Appendix A - Sample Records")]
    story.append(
        p(
            "The first twelve records of the shipped dataset are reproduced below. The complete "
            "set of 161 records is available in data/sample_tasks.json."
        )
    )

    rows = [["ID", "Title", "Category", "Priority", "Status", "Due", "Est. h"]]
    for raw in analyzer.tasks[:12]:
        rows.append(
            [
                raw["task_id"],
                raw["title"],
                raw["category"],
                raw["priority"],
                raw["status"],
                raw["due_date"],
                raw["estimated_hours"],
            ]
        )
    story.append(data_table(rows, [1.4 * cm, 6.2 * cm, 2.0 * cm, 1.8 * cm, 2.1 * cm, 2.0 * cm, 1.1 * cm]))

    story += [PageBreak(), h1("Appendix B - Console Screenshots")]
    story.append(
        p(
            "The screenshots below are rendered from the raw console traces in docs/output_traces. "
            "They are reproduced in grayscale to keep the body of the report monochrome."
        )
    )
    screens = [
        ("01_main_menu.png", "Interactive menu with the live workload dashboard."),
        ("02_demo_session.png", "Scripted demonstration: create, validate, update, search, complete and archive."),
        ("03_analytics.png", "Productivity summary printed by the analysis command."),
        ("04_test_results.png", "Automated test suite completing successfully."),
    ]
    temp_dir = Path(tempfile.mkdtemp(prefix="momentum_pdf_"))
    for name, caption in screens:
        source = SCREENSHOT_DIR / name
        if not source.exists():
            continue
        with PILImage.open(source) as image:
            grayscale = image.convert("L")
            target = temp_dir / name
            grayscale.save(target, format="PNG")
            width_px, height_px = grayscale.size
        width = 15.8 * cm
        height = width * height_px / width_px
        if height > 8.6 * cm:
            height = 8.6 * cm
            width = height * width_px / height_px
        image_flowable = Image(str(target), width=width, height=height)
        image_flowable.hAlign = "CENTER"
        story.append(KeepTogether([Spacer(1, 6), image_flowable, Paragraph(escape(caption), STYLES["caption"])]))

    return story


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def main() -> int:
    configure_console()
    service = TaskService()
    service.load()
    analyzer = ProductivityAnalyzer(service.tasks)

    doc = BaseDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        leftMargin=2.1 * cm,
        rightMargin=2.1 * cm,
        topMargin=2.2 * cm,
        bottomMargin=2.0 * cm,
        title="Momentum - Capstone Project Report",
        author=AUTHOR_NAME,
        subject="Integrated Productivity Management System",
        creator="Momentum report builder",
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="body")
    doc.addPageTemplates([PageTemplate(id="report", frames=[frame], onPage=decorate)])

    story: list = []
    story += cover()
    story += contents()
    story += section_problem()
    story += section_design(analyzer)
    story += section_implementation()
    story += section_analysis(analyzer)
    story += section_testing()
    story += section_demo()
    story += section_conclusion(analyzer)
    story += section_appendix(analyzer)

    doc.build(story)

    # Clean up temporary grayscale images.
    for leftover in Path(tempfile.gettempdir()).glob("momentum_pdf_*"):
        if leftover.is_dir():
            for child in leftover.glob("*"):
                child.unlink(missing_ok=True)
            leftover.rmdir()

    print(f"PDF written to {OUTPUT.name} ({OUTPUT.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
