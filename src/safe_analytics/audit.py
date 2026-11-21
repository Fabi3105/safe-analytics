"""Trilha de auditoria encadeada por hash. Nunca registra valores dos dados."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


def _digest(entry: dict) -> str:
    body = {key: value for key, value in entry.items() if key != "hash"}
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class AuditLog:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def _entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        with self.path.open(encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if line.strip()]

    def append(self, event: str, **details) -> dict:
        entries = self._entries()
        entry = {
            "seq": len(entries) + 1,
            "quando": datetime.now(timezone.utc).isoformat(),
            "evento": event,
            "detalhes": details,
            "anterior": entries[-1]["hash"] if entries else GENESIS,
        }
        entry["hash"] = _digest(entry)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def verify(self) -> tuple[bool, int, int | None]:
        """Retorna (integro, total de eventos, primeira sequencia invalida)."""
        try:
            entries = self._entries()
        except (json.JSONDecodeError, UnicodeDecodeError):
            return False, 0, None
        previous = GENESIS
        for position, entry in enumerate(entries, start=1):
            valid = (
                entry.get("seq") == position
                and entry.get("anterior") == previous
                and entry.get("hash") == _digest(entry)
            )
            if not valid:
                return False, len(entries), position
            previous = entry["hash"]
        return True, len(entries), None
