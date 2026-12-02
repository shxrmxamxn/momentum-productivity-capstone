"""Productivity analytics built on pandas.

Raw task dictionaries are converted into a tidy DataFrame with derived numeric
and date columns; all metrics and tables are computed from that frame.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Sequence, Tuple

import pandas as pd

from .models import Task

FRAME_COLUMNS = [
    "task_id",
    "title",
    "category",
    "priority",
    "priority_source",
    "status",
    "created",
    "due",
    "completed",
    "estimated_hours",
    "actual_hours",
    "tags",
    "is_completed",
    "is_cancelled",
    "is_overdue",
    "days_to_due",
    "completion_days",
    "on_time",
]


class ProductivityAnalyzer:
    """Computes summary metrics, trends and textual insights."""

    def __init__(self, tasks: Sequence[Dict[str, Any]]) -> None:
        self.tasks: List[Dict[str, Any]] = [dict(t) for t in tasks]
        self.df = self._build_frame()
        self._summary: Dict[str, Any] | None = None

    # ------------------------------------------------------------ data frame
    def _build_frame(self) -> pd.DataFrame:
        rows: List[Dict[str, Any]] = []
        today = date.today()
        for raw in self.tasks:
            task = Task.from_dict(raw)
            rows.append(
                {
                    "task_id": task.task_id,
                    "title": task.title,
                    "category": task.category,
                    "priority": task.priority,
                    "priority_source": task.priority_source,
                    "status": task.status,
                    "created": task.created_date,
                    "due": task.due_date_obj,
                    "completed": task.completed_date,
                    "estimated_hours": float(task.estimated_hours or 0),
                    "actual_hours": float(task.actual_hours or 0),
                    "tags": ", ".join(task.tags),
                    "is_completed": task.status == "Completed",
                    "is_cancelled": task.status == "Cancelled",
                    "is_overdue": task.is_overdue(today),
                    "days_to_due": task.days_to_due(today),
                    "completion_days": task.completion_days,
                    "on_time": task.is_on_time,
                }
            )

        frame = pd.DataFrame(rows, columns=FRAME_COLUMNS)
        for column in ("created", "due", "completed"):
            frame[column] = pd.to_datetime(frame[column], errors="coerce")
        for column in ("estimated_hours", "actual_hours", "days_to_due", "completion_days"):
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        for column in ("is_completed", "is_cancelled", "is_overdue", "on_time"):
            frame[column] = frame[column].astype(bool)
        return frame

    @property
    def is_empty(self) -> bool:
        return self.df.empty

    # ---------------------------------------------------------------- summary
    def summary(self) -> Dict[str, Any]:
        """Return the full dictionary of headline productivity metrics."""

        if self._summary is not None:
            return self._summary

        frame = self.df
        total = int(len(frame))
        completed_mask = frame["is_completed"]
        completed = int(completed_mask.sum())
        cancelled = int(frame["is_cancelled"].sum())
        pending = int(frame["status"].eq("Pending").sum())
        in_progress = int(frame["status"].eq("In Progress").sum())

        decided = total - cancelled
        completion_rate = round(100 * completed / decided, 1) if decided else 0.0
        on_time = int(frame.loc[completed_mask, "on_time"].sum())
        on_time_rate = round(100 * on_time / completed, 1) if completed else 0.0
        overdue = int(frame["is_overdue"].sum())

        days = frame.loc[completed_mask, "completion_days"].dropna()
        avg_days = round(float(days.mean()), 1) if not days.empty else 0.0

        estimates = frame.loc[
            completed_mask & frame["estimated_hours"].gt(0), "estimated_hours"
        ]
        actuals = frame.loc[estimates.index, "actual_hours"]
        accuracy = 0.0
        if not estimates.empty:
            deviation = ((actuals - estimates).abs() / estimates).clip(upper=1)
            accuracy = round(100 * (1 - float(deviation.mean())), 1)

        productivity_score = round(
            0.5 * completion_rate + 0.3 * on_time_rate + 0.2 * max(accuracy, 0.0), 1
        )

        current_streak, best_streak = self._streaks()
        active_days = int(frame.loc[completed_mask, "completed"].dt.date.nunique())
        dates = frame["created"].dropna()
        result: Dict[str, Any] = {
            "total_tasks": total,
            "completed": completed,
            "pending": pending,
            "in_progress": in_progress,
            "cancelled": cancelled,
            "completion_rate_pct": completion_rate,
            "on_time_rate_pct": on_time_rate,
            "overdue_tasks": overdue,
            "avg_days_to_complete": avg_days,
            "estimate_accuracy_pct": accuracy,
            "productivity_score": productivity_score,
            "current_streak_days": current_streak,
            "best_streak_days": best_streak,
            "active_completion_days": active_days,
            "first_created": dates.min().date().isoformat() if not dates.empty else "-",
            "last_created": dates.max().date().isoformat() if not dates.empty else "-",
        }
        self._summary = result
        return result

    def _streaks(self) -> Tuple[int, int]:
        """Consecutive completion-day runs: current and best."""

        completed = self.df.loc[self.df["is_completed"], "completed"].dropna()
        dates = sorted({value.date() for value in completed})
        if not dates:
            return 0, 0

        best = current_run = 1
        for previous, following in zip(dates, dates[1:]):
            current_run = current_run + 1 if (following - previous).days == 1 else 1
            best = max(best, current_run)

        lookup = set(dates)
        cursor = dates[-1]
        current = 0
        while cursor in lookup:
            current += 1
            cursor = date.fromordinal(cursor.toordinal() - 1)
        return current, best

    # -------------------------------------------------------------- breakdowns
    def weekly_trend(self) -> pd.DataFrame:
        """Weekly created/completed counts with a 3-week rolling average."""

        frame = self.df.copy()
        created = (
            frame.dropna(subset=["created"])
            .assign(week=lambda d: d["created"].dt.to_period("W").dt.start_time)
            .groupby("week")
            .size()
            .rename("created")
        )
        finished = (
            frame[frame["is_completed"]]
            .dropna(subset=["completed"])
            .assign(week=lambda d: d["completed"].dt.to_period("W").dt.start_time)
            .groupby("week")
            .size()
            .rename("completed")
        )
        trend = pd.concat([created, finished], axis=1).fillna(0).astype(int).sort_index()
        trend["rolling_avg"] = trend["completed"].rolling(3, min_periods=1).mean().round(1)
        return trend.reset_index().rename(columns={"week": "week_start"})

    def category_performance(self) -> pd.DataFrame:
        """Per-category volume, completion rate, on-time rate and cycle time."""

        columns = [
            "category",
            "total",
            "completed",
            "pending",
            "completion_rate_pct",
            "on_time_rate_pct",
            "avg_days",
        ]
        frame = self.df
        if frame.empty:
            return pd.DataFrame(columns=columns)
        rows = []
        for category, group in frame.groupby("category"):
            done = group[group["is_completed"]]
            decided = len(group) - int(group["is_cancelled"].sum())
            days = done["completion_days"].dropna()
            rows.append(
                {
                    "category": category,
                    "total": int(len(group)),
                    "completed": int(len(done)),
                    "pending": int(group["status"].eq("Pending").sum()),
                    "completion_rate_pct": round(100 * len(done) / decided, 1)
                    if decided
                    else 0.0,
                    "on_time_rate_pct": round(100 * done["on_time"].mean(), 1)
                    if not done.empty
                    else 0.0,
                    "avg_days": round(float(days.mean()), 1) if not days.empty else 0.0,
                }
            )
        return (
            pd.DataFrame(rows, columns=columns)
            .sort_values("total", ascending=False)
            .reset_index(drop=True)
        )

    def priority_distribution(self) -> pd.DataFrame:
        """Task counts by priority and status."""

        if self.df.empty:
            table = pd.DataFrame(columns=["Pending", "In Progress", "Completed", "Cancelled"])
        else:
            table = pd.crosstab(self.df["priority"], self.df["status"])
        for column in ("Critical", "High", "Medium", "Low"):
            if column not in table.index:
                table.loc[column] = 0
        order = ["Critical", "High", "Medium", "Low"]
        return table.reindex(order).fillna(0).astype(int).reset_index()

    def status_distribution(self) -> pd.Series:
        return self.df["status"].value_counts()

    def weekday_heatmap(self) -> pd.DataFrame:
        """Completion counts by ISO week (rows) and weekday (columns)."""

        done = self.df[self.df["is_completed"]].dropna(subset=["completed"])
        if done.empty:
            return pd.DataFrame(columns=range(7))
        data = done.assign(
            week=done["completed"].dt.to_period("W").dt.start_time,
            weekday=done["completed"].dt.dayofweek,
        )
        heat = data.pivot_table(
            index="week", columns="weekday", values="task_id", aggfunc="count", fill_value=0
        )
        for day in range(7):
            if day not in heat.columns:
                heat[day] = 0
        return heat[list(range(7))].sort_index()

    def estimate_vs_actual(self) -> pd.DataFrame:
        """Completed tasks with positive estimated and actual hours."""

        done = self.df[
            self.df["is_completed"]
            & self.df["estimated_hours"].gt(0)
            & self.df["actual_hours"].gt(0)
        ]
        return done[["task_id", "title", "category", "estimated_hours", "actual_hours"]]

    # --------------------------------------------------------------- insights
    def insights(self) -> List[str]:
        """Generate rule-based, data-driven observations."""

        if self.is_empty:
            return ["No task records are available yet. Add tasks or seed sample data first."]

        s = self.summary()
        lines: List[str] = []
        lines.append(
            f"You completed {s['completed']} of {s['total_tasks'] - s['cancelled']} active tasks "
            f"({s['completion_rate_pct']}%), with a productivity score of "
            f"{s['productivity_score']}/100."
        )
        lines.append(
            f"On-time delivery is {s['on_time_rate_pct']}%; {s['overdue_tasks']} task(s) are "
            f"currently overdue and should be reviewed first."
        )

        categories = self.category_performance()
        if not categories.empty:
            best = categories.sort_values("completion_rate_pct", ascending=False).iloc[0]
            weakest = categories.sort_values("on_time_rate_pct").iloc[0]
            lines.append(
                f"{best['category']} has the strongest completion rate at "
                f"{best['completion_rate_pct']}% across {best['total']} tasks."
            )
            lines.append(
                f"{weakest['category']} has the weakest on-time rate at "
                f"{weakest['on_time_rate_pct']}%; consider tighter deadlines there."
            )

        if s["estimate_accuracy_pct"]:
            lines.append(
                f"Effort estimates are {s['estimate_accuracy_pct']}% accurate on average; "
                f"tasks take {s['avg_days_to_complete']} days from creation to completion."
            )

        trend = self.weekly_trend()
        if len(trend) >= 2:
            recent = trend["completed"].tail(4).mean()
            earlier = trend["completed"].head(max(1, len(trend) // 3)).mean()
            direction = "rising" if recent > earlier else "falling" if recent < earlier else "steady"
            lines.append(
                f"Weekly throughput is {direction}: {recent:.1f} tasks/week recently versus "
                f"{earlier:.1f} tasks/week early in the period."
            )

        lines.append(
            f"Your best completion streak is {s['best_streak_days']} day(s); the current "
            f"streak ending at your latest completion is {s['current_streak_days']} day(s)."
        )
        return lines

    # ------------------------------------------------------------------ export
    def summary_table(self) -> str:
        """A plain two-column table suitable for console and text traces."""

        from tabulate import tabulate

        rows = [[key.replace("_", " ").title(), value] for key, value in self.summary().items()]
        return tabulate(rows, headers=["Metric", "Value"], tablefmt="grid")

    def to_markdown(self) -> str:
        """Markdown block for the generated report."""

        s = self.summary()
        lines = ["| Metric | Value |", "|---|---:|"]
        lines += [f"| {k.replace('_', ' ').title()} | {v} |" for k, v in s.items()]
        lines += ["", "### Generated insights", ""]
        lines += [f"{i}. {text}" for i, text in enumerate(self.insights(), 1)]
        return "\n".join(lines)
