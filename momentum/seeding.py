"""Deterministic generator for realistic sample task records.

The generator uses a fixed random seed so the charts, report numbers and test
fixtures are reproducible from one run to the next.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from .config import SEED
from .validators import validate_task_payload

SUBJECTS = ["Statistics", "Python", "Databases", "Networks", "Economics", "Discrete Maths"]
PROJECTS = ["Capstone", "Dashboard", "Client portal", "API migration", "Design system"]
TAG_POOL = {
    "Study": ["revision", "assignment", "exam", "notes"],
    "Work": ["meeting", "deadline", "review", "documentation"],
    "Personal": ["errand", "home", "family", "weekend"],
    "Health": ["exercise", "nutrition", "appointment", "wellbeing"],
    "Finance": ["budget", "bills", "savings", "tax"],
    "Other": ["admin", "maintenance", "reading", "misc"],
}
TITLE_TEMPLATES = {
    "Study": [
        "Revise {subject} notes",
        "Complete {subject} assignment",
        "Practice {subject} problems",
        "Read {subject} chapter",
        "Prepare for {subject} quiz",
    ],
    "Work": [
        "Finish {project} report",
        "Team sync on {project}",
        "Review {project} pull requests",
        "Update {project} documentation",
        "Plan {project} sprint",
    ],
    "Personal": [
        "Groceries and errands",
        "Call family",
        "Clean workspace",
        "Plan weekend trip",
        "Organise photo library",
    ],
    "Health": [
        "Morning run",
        "Gym session",
        "Meal prep for the week",
        "Doctor appointment",
        "Evening walk",
    ],
    "Finance": [
        "Review monthly budget",
        "Pay utility bills",
        "Update expense tracker",
        "Compare savings accounts",
        "File tax receipts",
    ],
    "Other": [
        "Renew subscription",
        "Back up laptop",
        "Fix desk setup",
        "Read article backlog",
        "Sort email inbox",
    ],
}
DESCRIPTIONS = [
    "Break the work into small steps and finish the first one today.",
    "Follow up on outstanding items and record the outcome.",
    "Block 45 minutes of focused time and remove distractions.",
    "Double-check the requirements before marking this done.",
    "Capture notes so the next session starts quickly.",
]
CATEGORY_WEIGHTS = {"Study": 24, "Work": 26, "Personal": 18, "Health": 14, "Finance": 10, "Other": 8}
ESTIMATES = [0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0]


def generate_sample_tasks(
    days: int = 90,
    seed: int = SEED,
    today: Optional[date] = None,
) -> List[Dict[str, Any]]:
    """Generate roughly 1-3 tasks per day across the configured categories."""

    rng = random.Random(seed)
    anchor = today or date.today()
    start = anchor - timedelta(days=days - 1)
    tasks: List[Dict[str, Any]] = []
    counter = 0

    for offset in range(days):
        current = start + timedelta(days=offset)
        is_weekend = current.weekday() >= 5
        per_day = rng.choices([0, 1, 2, 3], weights=[8, 40, 36, 16] if is_weekend else [4, 38, 40, 18])[0]

        for _ in range(per_day):
            counter += 1
            category = rng.choices(
                list(CATEGORY_WEIGHTS), weights=list(CATEGORY_WEIGHTS.values()), k=1
            )[0]
            template = rng.choice(TITLE_TEMPLATES[category])
            title = template.format(
                subject=rng.choice(SUBJECTS), project=rng.choice(PROJECTS)
            )
            created = current
            due = created + timedelta(days=rng.choice([1, 2, 3, 5, 7, 10, 14]))
            estimated = rng.choice(ESTIMATES)

            age = (anchor - created).days
            if age >= 3:
                status = rng.choices(
                    ["Completed", "Cancelled", "Pending", "In Progress"],
                    weights=[78, 8, 9, 5],
                )[0]
            elif age >= 1:
                status = rng.choices(
                    ["Completed", "In Progress", "Pending"], weights=[55, 30, 15]
                )[0]
            else:
                status = rng.choices(
                    ["Pending", "In Progress", "Completed"], weights=[65, 25, 10]
                )[0]

            completed_at = None
            actual = 0.0
            if status == "Completed":
                window = (due - created).days
                if rng.random() < 0.78:
                    finish_offset = rng.randint(0, max(window, 0))
                else:
                    finish_offset = window + rng.randint(1, 5)
                finish = min(created + timedelta(days=finish_offset), anchor)
                if finish < created:
                    finish = created
                completed_at = finish.isoformat()
                actual = round(min(24.0, estimated * rng.uniform(0.7, 1.35)), 1)

            payload = {
                "task_id": f"T-{counter:04d}",
                "title": title,
                "description": rng.choice(DESCRIPTIONS),
                "category": category,
                "priority_source": "auto",
                "status": status,
                "created_at": created.isoformat(),
                "due_date": due.isoformat(),
                "completed_at": completed_at,
                "estimated_hours": estimated,
                "actual_hours": actual,
                "tags": rng.sample(TAG_POOL[category], k=2),
                "notes": "",
            }
            # Priority is scored as of the creation date so historic records
            # reflect the urgency known when the task was planned.
            tasks.append(validate_task_payload(payload, today=created))

    return tasks
