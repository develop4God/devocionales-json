"""Append-only audit trail for LLM calls: one JSON line per call. The raw user
query is never written, only a short fingerprint, because devotional questions
can be deeply personal.
"""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path


def query_fingerprint(text):
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()[:16]


class AuditLog:
    def __init__(self, path):
        self.path = Path(path)

    def record(self, **fields):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = {"timestamp": datetime.now(UTC).isoformat(timespec="seconds"), **fields}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
