"""Persistence, atomic writes, corruption recovery and CSV interchange."""

from __future__ import annotations

import json

import pytest

from momentum.exceptions import StorageError
from momentum.storage import TaskStore
from tests.helpers import make_payload
from momentum.validators import validate_task_payload


def _clean_task(**overrides):
    return validate_task_payload(make_payload(**overrides))


def test_save_and_load_roundtrip(store):
    tasks = [_clean_task(title="One"), _clean_task(title="Two")]
    store.save(tasks)
    assert len(store.load()) == 2
    payload = json.loads(store.path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1
    assert payload["count"] == 2


def test_atomic_save_leaves_no_temporary_file(store):
    store.save([_clean_task()])
    assert not (store.path.parent / (store.path.name + ".tmp")).exists()


def test_corrupt_primary_recovers_from_backup(store):
    first = _clean_task(title="Survivor")
    store.save([first])          # initial write, no backup yet
    store.save([first, _clean_task(title="Second")])  # backup now holds 1 task

    store.path.write_text("{ this is not json", encoding="utf-8")
    recovered = store.load()

    assert len(recovered) == 1
    assert recovered[0]["title"] == "Survivor"
    assert any(store.corrupt_dir.iterdir())


def test_corrupt_without_backup_quarantines_and_returns_empty(store):
    store.path.parent.mkdir(parents=True, exist_ok=True)
    store.path.write_text("not json at all", encoding="utf-8")

    assert store.load() == []
    assert list(store.corrupt_dir.glob("tasks_corrupt_*.json"))


def test_csv_roundtrip_preserves_fields(store, tmp_path):
    original = [
        _clean_task(title="Alpha", tags=["one", "two"], estimated_hours=1.5),
        _clean_task(title="Beta", category="Work", estimated_hours=3),
    ]
    csv_path = tmp_path / "export.csv"
    assert store.export_csv(original, csv_path) == 2

    imported = store.import_csv(csv_path)
    assert len(imported) == 2
    assert imported[0]["tags"] == ["one", "two"]
    assert imported[1]["estimated_hours"] == 3.0


def test_csv_missing_file_raises(store, tmp_path):
    with pytest.raises(StorageError, match="not found"):
        store.import_csv(tmp_path / "missing.csv")


def test_csv_without_title_column_raises(store, tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("id,notes\n1,hello\n", encoding="utf-8")
    with pytest.raises(StorageError, match="title"):
        store.import_csv(path)


def test_missing_store_starts_empty(tmp_path):
    fresh = TaskStore(
        path=tmp_path / "none.json",
        backup_path=tmp_path / "none.backup.json",
        archive_path=tmp_path / "archive.json",
        corrupt_dir=tmp_path / "corrupt",
    )
    assert fresh.load() == []
