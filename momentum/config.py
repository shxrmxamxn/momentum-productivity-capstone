"""Central configuration for the Momentum productivity system.

All paths are resolved relative to the project root so the application behaves
the same regardless of the directory it is launched from.
"""

from pathlib import Path

APP_NAME = "Momentum"
APP_VERSION = "1.0.0"
SCHEMA_VERSION = 1

AUTHOR_NAME = "Aman Sharma"
AUTHOR_ROLL = "2601060055"
AUTHOR_GITHUB = "https://github.com/shxrmxamxn"
COURSE = "Python Programming - Capstone Project"

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
CHARTS_DIR = ROOT_DIR / "charts"
DOCS_DIR = ROOT_DIR / "docs"
TRACE_DIR = DOCS_DIR / "output_traces"
SCREENSHOT_DIR = DOCS_DIR / "screenshots"
LOG_DIR = ROOT_DIR / "logs"

TASKS_FILE = DATA_DIR / "tasks.json"
BACKUP_FILE = DATA_DIR / "tasks.backup.json"
ARCHIVE_FILE = DATA_DIR / "archive.json"
SAMPLE_FILE = DATA_DIR / "sample_tasks.json"
CORRUPT_DIR = DATA_DIR / "corrupt"

# --------------------------------------------------------------------------
# Domain rules
# --------------------------------------------------------------------------
DATE_FORMAT = "%Y-%m-%d"

VALID_CATEGORIES = ("Study", "Work", "Personal", "Health", "Finance", "Other")
VALID_STATUSES = ("Pending", "In Progress", "Completed", "Cancelled")
VALID_PRIORITIES = ("Critical", "High", "Medium", "Low")
VALID_PRIORITY_SOURCES = ("auto", "manual")

# Category importance is one input to the automatic priority rule.
CATEGORY_WEIGHTS = {
    "Work": 3,
    "Study": 3,
    "Finance": 2,
    "Health": 2,
    "Personal": 1,
    "Other": 1,
}

PRIORITY_RANK = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}

HOURS_MIN = 0.0
HOURS_MAX = 24.0
TITLE_MAX = 120
DESCRIPTION_MAX = 500
NOTES_MAX = 500
MAX_TAGS = 6

# Priority score thresholds (score range 0-9).
PRIORITY_THRESHOLDS = ((7, "Critical"), (5, "High"), (3, "Medium"), (0, "Low"))

SEED = 42
CHART_DPI = 150

CHART_COLORS = {
    "blue": "#2563EB",
    "green": "#16A34A",
    "amber": "#F59E0B",
    "red": "#DC2626",
    "purple": "#7C3AED",
    "teal": "#0D9488",
    "grey": "#94A3B8",
}

CATEGORY_COLORS = {
    "Study": "#2563EB",
    "Work": "#16A34A",
    "Personal": "#F59E0B",
    "Health": "#DC2626",
    "Finance": "#7C3AED",
    "Other": "#94A3B8",
}

STATUS_COLORS = {
    "Pending": "#94A3B8",
    "In Progress": "#F59E0B",
    "Completed": "#16A34A",
    "Cancelled": "#DC2626",
}

# Ensure runtime directories exist on import.
for _directory in (DATA_DIR, CHARTS_DIR, DOCS_DIR, TRACE_DIR, SCREENSHOT_DIR, LOG_DIR):
    _directory.mkdir(parents=True, exist_ok=True)
