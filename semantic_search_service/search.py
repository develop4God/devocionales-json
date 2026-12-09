"""Shared in-memory search core over the committed embeddings — the one
place brute-force cosine lookup is implemented, so the web API and any
future Dart client both go through this instead of each re-implementing
the same dot-product logic (see PR #118 discussion: query embedding stays
server-side too, so the client never needs the bge-m3 model itself).

No index, no vector DB: at ~14,600 rows, brute-force is sub-millisecond
and a vector DB would add a dependency for a scale problem this corpus
doesn't have (see PR #118's storage-format decision).
"""

import hashlib
import json
from pathlib import Path

import numpy as np

from semantic_search_service.config import settings

DATA_DIR = settings.data_dir
DIM = 1024  # bge-m3, the committed baseline as of PR #118


class SearchIndex:
    """Loads the committed manifest + vectors once and serves lookups against them."""

    def __init__(self, data_dir=DATA_DIR):
        self.data_dir = Path(data_dir)
        manifest_path = self.data_dir / "manifest.json"
        vectors_path = self.data_dir / "embeddings.bin"

        self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.vectors = np.fromfile(vectors_path, dtype="<f4").reshape(len(self.manifest), DIM)
        self.id_to_row = {entry["id"]: i for i, entry in enumerate(self.manifest)}
        if len(self.id_to_row) != len(self.manifest):
            seen = set()
            duplicates = sorted({e["id"] for e in self.manifest if e["id"] in seen or seen.add(e["id"])})
            raise ValueError(
                f"manifest has {len(duplicates)} duplicate ids (entry/related lookups would return "
                f"the wrong row); first: {duplicates[:3]}"
            )
        self.version = hashlib.sha256(vectors_path.read_bytes()).hexdigest()[:16]

        rows_by_language = {}
        for i, entry in enumerate(self.manifest):
            rows_by_language.setdefault(entry["language"], []).append(i)
        self._rows_by_language = {lang: np.array(rows) for lang, rows in rows_by_language.items()}
        # One matrix per language, built once. A language whose rows are contiguous in the
        # manifest gets a zero-copy view; otherwise (e.g. es, whose RVR1960 rows are appended
        # at the end) it is copied once at load, never per query.
        self._vectors_by_language = {
            lang: self._block(rows) for lang, rows in self._rows_by_language.items()
        }
        self.languages = sorted(self._rows_by_language)

    def _block(self, rows):
        if rows[-1] - rows[0] + 1 == len(rows):
            return self.vectors[rows[0] : rows[-1] + 1]
        return self.vectors[rows]

    def __len__(self):
        return len(self.manifest)

    def search(self, query_vector, language, top_n=10):
        """Return top_n (id, score) pairs for a pre-embedded, unit-normalized query vector.

        `language` is mandatory: results are never mixed across languages (a
        user can't read another language's text), and only that language's
        rows are scored, so the rest of the corpus costs nothing.
        """
        rows = self._rows_by_language.get(language)
        if rows is None:
            raise ValueError(f"unknown language {language!r}; expected one of {self.languages}")
        scores = self._vectors_by_language[language] @ query_vector
        order = np.argsort(-scores)[:top_n]
        return [(self.manifest[rows[i]]["id"], float(scores[i])) for i in order]

    def related(self, entry_id, top_n=5):
        """Return top_n (id, score) nearest neighbors of a corpus entry, within its own language."""
        if entry_id not in self.id_to_row:
            raise KeyError(f"id not found in manifest: {entry_id}")
        row = self.id_to_row[entry_id]
        results = self.search(self.vectors[row], language=self.manifest[row]["language"], top_n=top_n + 1)
        return [(rid, score) for rid, score in results if rid != entry_id][:top_n]

    def entry(self, entry_id):
        row = self.id_to_row.get(entry_id)
        return self.manifest[row] if row is not None else None
