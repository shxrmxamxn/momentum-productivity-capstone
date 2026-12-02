"""Metric calculations, trend tables, streaks and insight generation."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from momentum.analytics import ProductivityAnalyzer
from momentum.validators import validate_task_payload


@pytest.fixture()
def known_tasks():
    today = date.today()

    def build(**overrides):
        payload = {
            "title": "Task",
            "category": "Study",
            "created_at": (today - timedelta(days=10)).isoformat(),
            "due_date": (today - timedelta(days=5)).isoformat(),
            "estimated_hours": 2,
            "actual_hours": 2,
        }
        payload.update(overrides)
        return validate_task_payload(payload, today=today)

    return [
        build(
            title="On time",
            status="Completed",
            created_at=(today - timedelta(days=10)).isoformat(),
            due_date=(today - timedelta(days=5)).isoformat(),
            completed_at=(today - timedelta(days=6)).isoformat(),
        ),
        build(
            title="Late",
            category="Work",
            status="Completed",
            created_at=(today - timedelta(days=8)).isoformat(),
            due_date=(today - timedelta(days=6)).isoformat(),
            completed_at=(today - timedelta(days=4)).isoformat(),
            estimated_hours=4,
            actual_hours=6,
        ),
        build(
            title="Overdue",
            category="Study",
            status="Pending",
            created_at=(today - timedelta(days=5)).isoformat(),
            due_date=(today - timedelta(days=2)).isoformat(),
            completed_at=None,
            estimated_hours=3,
        ),
        build(
            title="Cancelled",
            category="Finance",
            status="Cancelled",
            created_at=(today - timedelta(days=3)).isoformat(),
            due_date=(today + timedelta(days=1)).isoformat(),
            completed_at=None,
        ),
    ]


def test_empty_dataset_summary_is_zeroed():
    summary = ProductivityAnalyzer([]).summary()
    assert summary["total_tasks"] == 0
    assert summary["completion_rate_pct"] == 0.0
    assert summary["productivity_score"] == 0.0
    assert summary["best_streak_days"] == 0


def test_summary_metrics_are_accurate(known_tasks):
    summary = ProductivityAnalyzer(known_tasks).summary()
    assert summary["total_tasks"] == 4
    assert summary["completed"] == 2
    assert summary["cancelled"] == 1
    assert summary["completion_rate_pct"] == pytest.approx(66.7)
    assert summary["on_time_rate_pct"] == pytest.approx(50.0)
    assert summary["overdue_tasks"] == 1
    assert summary["avg_days_to_complete"] == pytest.approx(4.0)
    assert summary["estimate_accuracy_pct"] == pytest.approx(75.0)
    assert summary["productivity_score"] == pytest.approx(63.4)


def test_streaks_handle_non_consecutive_days(known_tasks):
    summary = ProductivityAnalyzer(known_tasks).summary()
    assert summary["best_streak_days"] == 1
    assert summary["current_streak_days"] == 1


def test_category_performance_table(known_tasks):
    table = ProductivityAnalyzer(known_tasks).category_performance()
    assert set(table["category"]) == {"Study", "Work", "Finance"}
    study = table.loc[table["category"] == "Study"].iloc[0]
    assert study["total"] == 2
    assert study["completed"] == 1


def test_weekly_trend_has_expected_columns(known_tasks):
    trend = ProductivityAnalyzer(known_tasks).weekly_trend()
    assert list(trend.columns) == ["week_start", "created", "completed", "rolling_avg"]
    assert trend["completed"].sum() == 2


def test_priority_distribution_includes_all_levels(known_tasks):
    table = ProductivityAnalyzer(known_tasks).priority_distribution()
    assert list(table["priority"]) == ["Critical", "High", "Medium", "Low"]


def test_estimate_vs_actual_only_includes_completed_effort(known_tasks):
    data = ProductivityAnalyzer(known_tasks).estimate_vs_actual()
    assert len(data) == 2
    assert {"estimated_hours", "actual_hours"} <= set(data.columns)


def test_insights_are_generated(known_tasks):
    insights = ProductivityAnalyzer(known_tasks).insights()
    assert len(insights) >= 5
    assert all(isinstance(line, str) and line for line in insights)


def test_insights_explain_empty_dataset():
    insights = ProductivityAnalyzer([]).insights()
    assert len(insights) == 1
    assert "No task records" in insights[0]
