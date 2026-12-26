"""Append-only audit trail for LLM calls: one JSON line per call. The raw user
query is never written, only a short fingerprint, because devotional questions
can be deeply personal.
"""

import hashlib
import hmac
import json
from datetime import UTC, datetime
from pathlib import Path


def query_fingerprint(text, key):
    """Keyed fingerprint (HMAC-SHA256) of a query, or None when no key is configured.

    Unkeyed hashes of short queries ("ansiedad") can be reversed with a word list, so
    without a secret key no fingerprint is written at all.
    """
    if not key:
        return None
    return hmac.new(key.encode("utf-8"), text.strip().encode("utf-8"), hashlib.sha256).hexdigest()[:16]


class AuditLog:
    def __init__(self, path):
        self.path = Path(path)

    def record(self, **fields):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = {"timestamp": datetime.now(UTC).isoformat(timespec="seconds"), **fields}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")

    def spent_today(self):
        """USD spent on real (non dry-run) calls recorded today (UTC); unreadable lines are skipped."""
        if not self.path.exists():
            return 0.0
        today = datetime.now(UTC).date().isoformat()
        total = 0.0
        for raw in self.path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                record = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(record, dict):
                continue
            cost = record.get("cost_usd")
            if (
                str(record.get("timestamp", "")).startswith(today)
                and not record.get("dry_run")
                and isinstance(cost, int | float)
            ):
                total += cost
        return total
