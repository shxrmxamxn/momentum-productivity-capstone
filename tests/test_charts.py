"""Chart generation, including graceful handling of an empty dataset."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from momentum.analytics import ProductivityAnalyzer
from momentum.charts import ChartGenerator
from momentum.validators import validate_task_payload


def _completed_task():
    today = date.today()
    return validate_task_payload(
        {
            "title": "Chart task",
            "category": "Study",
            "status": "Completed",
            "created_at": (today - timedelta(days=6)).isoformat(),
            "due_date": (today - timedelta(days=2)).isoformat(),
            "completed_at": (today - timedelta(days=3)).isoformat(),
            "estimated_hours": 2,
            "actual_hours": 2.4,
        },
        today=today,
    )


def test_generate_all_creates_six_non_empty_pngs(tmp_path):
    analyzer = ProductivityAnalyzer([_completed_task()])
    paths = ChartGenerator(analyzer, tmp_path).generate_all()

    assert len(paths) == 6
    for path in paths:
        assert path.exists()
        assert path.suffix == ".png"
        assert path.stat().st_size > 5_000


def test_empty_dataset_produces_placeholders(tmp_path):
    paths = ChartGenerator(ProductivityAnalyzer([]), tmp_path).generate_all()
    assert len(paths) == 6
    assert all(path.exists() for path in paths)
