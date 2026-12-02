"""Shared pytest fixtures: isolated stores and services."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from momentum.service import TaskService  # noqa: E402
from momentum.storage import TaskStore  # noqa: E402


@pytest.fixture()
def store(tmp_path: Path) -> TaskStore:
    return TaskStore(
        path=tmp_path / "tasks.json",
        backup_path=tmp_path / "tasks.backup.json",
        archive_path=tmp_path / "archive.json",
        corrupt_dir=tmp_path / "corrupt",
    )


@pytest.fixture()
def service(store: TaskStore) -> TaskService:
    instance = TaskService(store)
    instance.load()
    return instance
