from __future__ import annotations

import json
import os
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Any

from .config import Settings, settings


class DatasetCatalog:
    """Small single-process JSON catalog; all dataset paths are derived from UUIDs."""

    def __init__(self, config: Settings = settings):
        self.config = config
        self._lock = threading.RLock()
        self.config.data_dir.mkdir(parents=True, exist_ok=True)
        self.config.datasets_dir.mkdir(parents=True, exist_ok=True)
        self._items: dict[str, dict[str, Any]] = self._load()

    def _load(self) -> dict[str, dict[str, Any]]:
        path = self.config.metadata_path
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise RuntimeError("Dataset metadata must be a JSON object")
            return {
                key: value for key, value in data.items()
                if self._valid_id(key) and isinstance(value, dict) and value.get("dataset_id") == key
            }
        except (OSError, json.JSONDecodeError) as exc:
            # Do not silently overwrite a catalog that may still describe user data.
            raise RuntimeError("Dataset metadata cannot be read; preserve the file and restore a valid copy.") from exc

    @staticmethod
    def _valid_id(dataset_id: str) -> bool:
        try:
            return str(uuid.UUID(dataset_id)) == dataset_id
        except (ValueError, AttributeError, TypeError):
            return False

    def _persist(self) -> None:
        self.config.data_dir.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix="metadata-", suffix=".tmp", dir=self.config.data_dir)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(self._items, stream, indent=2, ensure_ascii=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, self.config.metadata_path)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)

    def add(self, metadata: dict[str, Any]) -> None:
        with self._lock:
            dataset_id = metadata["dataset_id"]
            previous = self._items.get(dataset_id)
            self._items[metadata["dataset_id"]] = metadata
            try:
                self._persist()
            except Exception:
                if previous is None:
                    self._items.pop(dataset_id, None)
                else:
                    self._items[dataset_id] = previous
                raise

    def get(self, dataset_id: str) -> dict[str, Any] | None:
        if not self._valid_id(dataset_id):
            return None
        with self._lock:
            return self._items.get(dataset_id)

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return sorted(self._items.values(), key=lambda item: item.get("created_at", ""), reverse=True)

    def storage_usage_bytes(self) -> int:
        with self._lock:
            total = 0
            for dataset_id in self._items:
                path = self.database_path(dataset_id)
                try:
                    total += path.stat().st_size
                except FileNotFoundError:
                    continue
            return total

    def database_path(self, dataset_id: str) -> Path:
        if not self._valid_id(dataset_id):
            raise ValueError("Invalid dataset identifier")
        root = self.config.datasets_dir.resolve()
        candidate = root / f"{dataset_id}.sqlite3"
        if candidate.is_symlink():
            raise ValueError("Dataset storage path cannot be a symbolic link")
        path = candidate.resolve()
        if path.parent != root:
            raise ValueError("Dataset path is outside the configured data directory")
        return path

    def delete(self, dataset_id: str) -> bool:
        with self._lock:
            if dataset_id not in self._items:
                return False
            db_path = self.database_path(dataset_id)
            previous = self._items.pop(dataset_id)
            try:
                self._persist()
                db_path.unlink(missing_ok=True)
            except OSError:
                # Restore catalog visibility if storage deletion failed.
                self._items[dataset_id] = previous
                self._persist()
                raise
            except Exception:
                self._items[dataset_id] = previous
                raise
            return True


catalog = DatasetCatalog()
