"""Matplotlib visualisations for the productivity report.

Every chart is saved as a PNG with a title, labelled axes and a legend where
applicable. Empty datasets produce a labelled placeholder instead of crashing.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from .analytics import ProductivityAnalyzer  # noqa: E402
from .config import (  # noqa: E402
    CATEGORY_COLORS,
    CHART_COLORS,
    CHART_DPI,
    CHARTS_DIR,
    STATUS_COLORS,
)

try:  # pragma: no cover - style availability differs between Matplotlib builds
    plt.style.use("seaborn-v0_8-whitegrid")
except Exception:  # pragma: no cover
    plt.style.use("ggplot")

WEEKDAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _save(fig: plt.Figure, path: Path, caption: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.text(0.5, 0.005, caption, ha="center", fontsize=8, color="#475569")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=CHART_DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def _placeholder(path: Path, title: str, message: str = "No data available") -> Path:
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.axis("off")
    ax.set_title(title, fontsize=14, fontweight="bold", pad=16)
    ax.text(
        0.5,
        0.5,
        message,
        ha="center",
        va="center",
        fontsize=13,
        color="#64748B",
        transform=ax.transAxes,
    )
    return _save(fig, path, "Momentum | empty dataset placeholder")


class ChartGenerator:
    """Generates the full chart pack for a set of task records."""

    def __init__(self, analyzer: ProductivityAnalyzer, output_dir: Optional[Path] = None) -> None:
        self.analyzer = analyzer
        self.output_dir = Path(output_dir or CHARTS_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ charts
    def weekly_completions(self) -> Path:
        path = self.output_dir / "01_weekly_completion_trend.png"
        title = "Weekly Task Flow: Created vs Completed"
        if self.analyzer.is_empty:
            return _placeholder(path, title)

        trend = self.analyzer.weekly_trend()
        if trend.empty:
            return _placeholder(path, title)

        fig, ax = plt.subplots(figsize=(11, 5.5))
        x = pd.to_datetime(trend["week_start"])
        ax.bar(x, trend["created"], width=4, color="#CBD5E1", label="Created")
        ax.plot(
            x,
            trend["completed"],
            marker="o",
            linewidth=2.2,
            color=CHART_COLORS["blue"],
            label="Completed",
        )
        ax.plot(
            x,
            trend["rolling_avg"],
            linestyle="--",
            linewidth=1.8,
            color=CHART_COLORS["amber"],
            label="3-week rolling average",
        )
        ax.set_title(title, fontsize=14, fontweight="bold", pad=12)
        ax.set_xlabel("Week starting (Monday)")
        ax.set_ylabel("Number of tasks")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
        ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=10))
        ax.legend(loc="upper left", frameon=True)
        ax.grid(axis="y", alpha=0.35)
        fig.autofmt_xdate(rotation=30)
        return _save(fig, path, "Momentum | weekly throughput and momentum trend")

    def category_completion(self) -> Path:
        path = self.output_dir / "02_category_completion_rate.png"
        title = "Completion Rate by Category"
        table = self.analyzer.category_performance()
        if table.empty:
            return _placeholder(path, title)

        table = table.sort_values("completion_rate_pct", ascending=True)
        colors = [CATEGORY_COLORS.get(c, CHART_COLORS["blue"]) for c in table["category"]]
        fig, ax = plt.subplots(figsize=(9.5, 5))
        bars = ax.barh(table["category"], table["completion_rate_pct"], color=colors, height=0.6)
        ax.bar_label(bars, fmt="%.1f%%", padding=4, fontsize=9)
        ax.set_title(title, fontsize=14, fontweight="bold", pad=12)
        ax.set_xlabel("Completion rate (% of non-cancelled tasks)")
        ax.set_ylabel("Category")
        ax.set_xlim(0, 110)
        ax.grid(axis="x", alpha=0.35)
        return _save(fig, path, "Momentum | category effectiveness")

    def status_donut(self) -> Path:
        path = self.output_dir / "03_status_breakdown.png"
        title = "Task Status Breakdown"
        if self.analyzer.is_empty:
            return _placeholder(path, title)

        counts = self.analyzer.status_distribution()
        if counts.empty:
            return _placeholder(path, title)

        labels = list(counts.index)
        values = [int(v) for v in counts.values]
        colors = [STATUS_COLORS.get(label, CHART_COLORS["grey"]) for label in labels]

        fig, ax = plt.subplots(figsize=(7.5, 5.5))
        wedges, _, autotexts = ax.pie(
            values,
            colors=colors,
            startangle=90,
            counterclock=False,
            autopct=lambda pct: f"{pct:.1f}%" if pct >= 4 else "",
            pctdistance=0.78,
            wedgeprops={"width": 0.42, "edgecolor": "white", "linewidth": 2},
        )
        for text in autotexts:
            text.set_fontsize(9)
            text.set_color("#0F172A")
        ax.legend(
            wedges,
            [f"{label} ({value})" for label, value in zip(labels, values)],
            title="Status",
            loc="center left",
            bbox_to_anchor=(1.0, 0.5),
            frameon=False,
        )
        ax.text(0, 0, f"{len(self.analyzer.tasks)}\ntasks", ha="center", va="center", fontsize=13)
        ax.set_title(title, fontsize=14, fontweight="bold", pad=12)
        return _save(fig, path, "Momentum | current workload composition")

    def estimate_vs_actual(self) -> Path:
        path = self.output_dir / "04_estimate_vs_actual.png"
        title = "Estimated vs Actual Effort (completed tasks)"
        data = self.analyzer.estimate_vs_actual()
        if data.empty:
            return _placeholder(path, title, "No completed tasks with both hour values")

        fig, ax = plt.subplots(figsize=(8, 5.5))
        for category, group in data.groupby("category"):
            ax.scatter(
                group["estimated_hours"],
                group["actual_hours"],
                s=46,
                alpha=0.8,
                label=category,
                color=CATEGORY_COLORS.get(category, CHART_COLORS["blue"]),
                edgecolor="white",
                linewidth=0.6,
            )
        upper = float(max(data["estimated_hours"].max(), data["actual_hours"].max()))
        ax.plot([0, upper], [0, upper], linestyle="--", color="#334155", label="Perfect estimate")
        ax.set_title(title, fontsize=14, fontweight="bold", pad=12)
        ax.set_xlabel("Estimated hours")
        ax.set_ylabel("Actual hours")
        ax.legend(title="Category", frameon=True, fontsize=8)
        ax.grid(alpha=0.35)
        return _save(fig, path, "Momentum | estimation accuracy")

    def weekday_heatmap(self) -> Path:
        path = self.output_dir / "05_weekday_heatmap.png"
        title = "Completion Density: Weekday vs Week"
        heat = self.analyzer.weekday_heatmap()
        if heat.empty:
            return _placeholder(path, title)

        fig, ax = plt.subplots(figsize=(10, max(3.5, 0.34 * len(heat) + 2)))
        image = ax.imshow(heat.values, aspect="auto", cmap="YlGnBu")
        ax.set_title(title, fontsize=14, fontweight="bold", pad=12)
        ax.set_xlabel("Weekday")
        ax.set_ylabel("Week starting")
        ax.set_xticks(range(7), WEEKDAY_LABELS)
        y_positions = list(range(len(heat)))
        ax.set_yticks(y_positions, [d.strftime("%d %b") for d in heat.index])
        colorbar = fig.colorbar(image, ax=ax, pad=0.02)
        colorbar.set_label("Tasks completed")
        for row in range(heat.shape[0]):
            for column in range(heat.shape[1]):
                value = int(heat.values[row, column])
                if value:
                    ax.text(
                        column,
                        row,
                        str(value),
                        ha="center",
                        va="center",
                        fontsize=8,
                        color="white" if value >= heat.values.max() * 0.6 else "#0F172A",
                    )
        return _save(fig, path, "Momentum | best days for getting things done")

    def priority_breakdown(self) -> Path:
        path = self.output_dir / "06_priority_breakdown.png"
        title = "Workload by Priority and Status"
        if self.analyzer.is_empty:
            return _placeholder(path, title)

        table = self.analyzer.priority_distribution().set_index("priority")
        fig, ax = plt.subplots(figsize=(9, 5))
        bottom = np.zeros(len(table))
        for status in ("Completed", "In Progress", "Pending", "Cancelled"):
            if status in table.columns:
                values = table[status].to_numpy()
                ax.bar(
                    table.index,
                    values,
                    bottom=bottom,
                    label=status,
                    color=STATUS_COLORS.get(status, CHART_COLORS["grey"]),
                    width=0.6,
                )
                bottom += values
        for index, total in enumerate(bottom):
            ax.text(index, total + 0.15, f"{int(total)}", ha="center", fontsize=9)
        ax.set_title(title, fontsize=14, fontweight="bold", pad=12)
        ax.set_xlabel("Priority (from the automatic scoring rule)")
        ax.set_ylabel("Number of tasks")
        ax.legend(title="Status", frameon=True)
        ax.grid(axis="y", alpha=0.3)
        return _save(fig, path, "Momentum | priority mix")

    # --------------------------------------------------------------------- all
    def generate_all(self) -> List[Path]:
        return [
            self.weekly_completions(),
            self.category_completion(),
            self.status_donut(),
            self.estimate_vs_actual(),
            self.weekday_heatmap(),
            self.priority_breakdown(),
        ]


def generate_charts(analyzer: ProductivityAnalyzer, output_dir: Optional[Path] = None) -> List[Path]:
    """Convenience wrapper used by the CLI and the report builder."""

    return ChartGenerator(analyzer, output_dir).generate_all()
