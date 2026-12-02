"""Regenerate data/sample_tasks.json with the deterministic 90-day dataset."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from momentum.config import SAMPLE_FILE  # noqa: E402
from momentum.seeding import generate_sample_tasks  # noqa: E402
from momentum.storage import TaskStore  # noqa: E402


def main() -> int:
    tasks = generate_sample_tasks(days=90)
    TaskStore(SAMPLE_FILE).save(tasks)
    print(f"Wrote {len(tasks)} sample tasks to {SAMPLE_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
