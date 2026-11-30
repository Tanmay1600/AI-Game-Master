"""Structured JSONL turn logger for observability and the UI debug panel."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class TurnLogger:
    """Appends structured per-turn diagnostics to a JSONL file."""

    def __init__(self, log_dir: Path) -> None:
        self._log_dir = log_dir
        self._log_file = log_dir / "turns.jsonl"
        self._log_dir.mkdir(parents=True, exist_ok=True)

    @property
    def log_file(self) -> Path:
        return self._log_file

    def log_turn(self, record: dict[str, Any]) -> None:
        """Append a single turn record to turns.jsonl."""
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            **record,
        }
        with self._log_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def get_session_logs(self, session_id: str, limit: int = 50) -> list[dict[str, Any]]:
        """Read recent turn logs for a specific session_id."""
        if not self._log_file.exists():
            return []
        records: list[dict[str, Any]] = []
        with self._log_file.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if data.get("session_id") == session_id:
                    records.append(data)
        return records[-limit:]
