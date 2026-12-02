"""Seeding, CSV interchange and report generation via the runner module."""

from __future__ import annotations

import pytest

from momentum.analytics import ProductivityAnalyzer
from momentum.exceptions import MomentumError
from momentum.runner import build_report, export_csv, import_csv, seed_tasks
from momentum.service import TaskService
from momentum.storage import TaskStore
from tests.helpers import make_payload


def test_seed_tasks_populates_service_and_sample_file(service, tmp_path):
    count = seed_tasks(service, days=30, sample_path=tmp_path / "sample.json")
    assert count == len(service.tasks)
    assert count > 20
    assert (tmp_path / "sample.json").exists()


def test_seed_refuses_to_overwrite_without_force(service, tmp_path):
    seed_tasks(service, days=10, sample_path=tmp_path / "sample.json")
    with pytest.raises(MomentumError, match="already contains tasks"):
        seed_tasks(service, days=10, sample_path=tmp_path / "sample.json")


def test_csv_export_import_roundtrip(service, tmp_path):
    for index in range(3):
        service.add_task(make_payload(title=f"Roundtrip {index}"))

    csv_path = tmp_path / "tasks.csv"
    assert export_csv(service, csv_path) == 3

    fresh_store = TaskStore(
        path=tmp_path / "other.json",
        backup_path=tmp_path / "other.backup.json",
        archive_path=tmp_path / "other_archive.json",
        corrupt_dir=tmp_path / "corrupt",
    )
    fresh = TaskService(fresh_store)
    fresh.load()
    added, skipped = import_csv(fresh, csv_path)

    assert added == 3
    assert skipped == []
    assert len(fresh.tasks) == 3


def test_csv_import_skips_duplicate_titles(service, tmp_path):
    service.add_task(make_payload(title="Only once"))
    csv_path = tmp_path / "one.csv"
    export_csv(service, csv_path)

    added, skipped = import_csv(service, csv_path)
    assert added == 0
    assert skipped and "duplicate title" in skipped[0]


def test_build_report_contains_live_metrics(service, tmp_path):
    seed_tasks(service, days=20, sample_path=tmp_path / "sample.json")
    analyzer = ProductivityAnalyzer(service.tasks)
    summary = analyzer.summary()

    target = tmp_path / "REPORT.md"
    written = build_report(analyzer, [], output_path=target)
    text = written.read_text(encoding="utf-8")

    assert written == target
    assert "# Momentum" in text
    assert "Phase 1" in text
    assert f"| Total tasks | {summary['total_tasks']} |" in text
    assert "Generated insights" in text
