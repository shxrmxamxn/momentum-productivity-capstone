"""Persistent JSON storage with atomic writes, backup and CSV interchange."""

from __future__ import annotations

import csv
import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .config import APP_NAME, SCHEMA_VERSION
from .exceptions import StorageError
from .logger import logger
from .models import Task

CSV_FIELDS = [
    "task_id",
    "title",
    "description",
    "category",
    "priority",
    "priority_source",
    "status",
    "created_at",
    "due_date",
    "completed_at",
    "estimated_hours",
    "actual_hours",
    "tags",
    "notes",
]


class TaskStore:
    """Repository for task records.

    Writes go to a temporary file in the same directory and are then moved
    with :func:`os.replace`, so a crash can never leave a half-written file.
    """

    def __init__(
        self,
        path: Optional[Path] = None,
        backup_path: Optional[Path] = None,
        archive_path: Optional[Path] = None,
        corrupt_dir: Optional[Path] = None,
    ) -> None:
        from .config import ARCHIVE_FILE, BACKUP_FILE, CORRUPT_DIR, TASKS_FILE

        self.path = Path(path or TASKS_FILE)
        self.backup_path = Path(backup_path or BACKUP_FILE)
        self.archive_path = Path(archive_path or ARCHIVE_FILE)
        self.corrupt_dir = Path(corrupt_dir or CORRUPT_DIR)

    # --------------------------------------------------------------- reading
    @staticmethod
    def _extract_tasks(raw: Any) -> List[Dict[str, Any]]:
        if isinstance(raw, dict):
            tasks = raw.get("tasks")
        elif isinstance(raw, list):
            tasks = raw
        else:
            raise ValueError("Top-level JSON must be an object with 'tasks' or a list.")
        if not isinstance(tasks, list):
            raise ValueError("The 'tasks' value must be a list.")
        for index, task in enumerate(tasks):
            if not isinstance(task, dict):
                raise ValueError(f"Task at position {index} is not an object.")
        return [dict(task) for task in tasks]

    def load(self) -> List[Dict[str, Any]]:
        """Load tasks, recovering from backup when the primary file is bad."""

        if not self.path.exists():
            logger.info("No task file at %s; starting with an empty store.", self.path)
            recovered = self._load_backup()
            return recovered if recovered is not None else []

        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            tasks = self._extract_tasks(raw)
            logger.info("Loaded %d task(s) from %s.", len(tasks), self.path)
            return tasks
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            logger.error("Primary store is unreadable (%s); attempting recovery.", exc)
            self._quarantine()
            recovered = self._load_backup()
            if recovered is not None:
                logger.warning("Recovered %d task(s) from backup.", len(recovered))
                return recovered
            logger.warning("No usable backup found; starting with an empty store.")
            return []

    def _load_backup(self) -> Optional[List[Dict[str, Any]]]:
        if not self.backup_path.exists():
            return None
        try:
            raw = json.loads(self.backup_path.read_text(encoding="utf-8"))
            return self._extract_tasks(raw)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            logger.error("Backup file is also unreadable: %s", exc)
            return None

    def _quarantine(self) -> None:
        """Move a corrupt file aside so it can be inspected, never deleted."""

        try:
            self.corrupt_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            target = self.corrupt_dir / f"tasks_corrupt_{stamp}.json"
            shutil.move(str(self.path), str(target))
            logger.warning("Quarantined corrupt store to %s.", target)
        except OSError as exc:
            logger.error("Could not quarantine corrupt store: %s", exc)

    # --------------------------------------------------------------- writing
    @staticmethod
    def _atomic_write(path: Path, payload: Dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".tmp")
        try:
            temporary.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            os.replace(temporary, path)
        except OSError as exc:
            temporary.unlink(missing_ok=True)
            raise StorageError(f"Could not write '{path}': {exc}") from exc

    def save(self, tasks: Sequence[Dict[str, Any]]) -> None:
        """Atomically persist all tasks and refresh the rolling backup."""

        data = list(tasks)
        if self.path.exists():
            try:
                shutil.copy2(self.path, self.backup_path)
            except OSError as exc:
                logger.warning("Could not refresh backup: %s", exc)

        payload = {
            "application": APP_NAME,
            "schema_version": SCHEMA_VERSION,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "count": len(data),
            "tasks": data,
        }
        self._atomic_write(self.path, payload)
        logger.info("Saved %d task(s) to %s.", len(data), self.path)

    def archive(self, task: Dict[str, Any]) -> None:
        """Append a deleted task to the archive for audit purposes."""

        archived: List[Dict[str, Any]] = []
        if self.archive_path.exists():
            try:
                content = json.loads(self.archive_path.read_text(encoding="utf-8"))
                if isinstance(content, dict) and isinstance(content.get("tasks"), list):
                    archived = content["tasks"]
            except (OSError, json.JSONDecodeError, ValueError) as exc:
                logger.warning("Archive unreadable, starting a new one: %s", exc)
        record = dict(task)
        record["archived_at"] = datetime.now().isoformat(timespec="seconds")
        archived.append(record)
        self._atomic_write(
            self.archive_path,
            {"application": APP_NAME, "count": len(archived), "tasks": archived},
        )

    # ------------------------------------------------------------ CSV interchange
    def export_csv(self, tasks: Sequence[Dict[str, Any]], path: Path) -> int:
        """Export tasks to CSV. Returns the number of rows written."""

        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            with destination.open("w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
                writer.writeheader()
                for task in tasks:
                    row = dict(task)
                    if isinstance(row.get("tags"), (list, tuple)):
                        row["tags"] = "|".join(str(t) for t in row["tags"])
                    writer.writerow({field: row.get(field, "") for field in CSV_FIELDS})
        except OSError as exc:
            raise StorageError(f"Could not export CSV to '{destination}': {exc}") from exc
        logger.info("Exported %d task(s) to %s.", len(tasks), destination)
        return len(tasks)

    def import_csv(self, path: Path) -> List[Dict[str, Any]]:
        """Import tasks from a CSV previously produced by :meth:`export_csv`."""

        source = Path(path)
        if not source.exists():
            raise StorageError(f"CSV file not found: '{source}'.")
        tasks: List[Dict[str, Any]] = []
        try:
            with source.open("r", newline="", encoding="utf-8-sig") as handle:
                reader = csv.DictReader(handle)
                if reader.fieldnames is None or "title" not in reader.fieldnames:
                    raise StorageError("CSV must contain a 'title' column.")
                for row in reader:
                    clean = {k: (v or "").strip() for k, v in row.items() if k is not None}
                    clean["tags"] = [t for t in clean.get("tags", "").split("|") if t]
                    for key in ("estimated_hours", "actual_hours"):
                        try:
                            clean[key] = float(clean.get(key) or 0)
                        except ValueError:
                            clean[key] = 0.0
                    tasks.append(Task.from_dict(clean).to_dict())
        except (OSError, UnicodeDecodeError) as exc:
            raise StorageError(f"Could not read CSV '{source}': {exc}") from exc
        logger.info("Imported %d task(s) from %s.", len(tasks), source)
        return tasks
