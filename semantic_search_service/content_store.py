"""(language, id) -> devotional content lookup: turns search hits (ids) into the text a
client or an LLM prompt needs. The embeddings manifest carries ids only, so
this is the text layer RAG sits on.
"""

import logging
from pathlib import Path

from semantic_search_service.corpus import ROOT, iter_devotionals

logger = logging.getLogger(__name__)


class ContentStore:
    def __init__(self, root=ROOT):
        self._records = {}
        for date, entry in iter_devotionals(Path(root)):
            entry_id = entry["id"]
            key = (entry["language"], entry_id)
            if key in self._records:
                raise ValueError(f"duplicate devotional id within language {entry['language']}: {entry_id}")
            self._records[key] = {
                "id": entry_id,
                "language": entry["language"],
                "version": entry["version"],
                "date": date,
                "versiculo": entry.get("versiculo") or "",
                "reflexion": entry.get("reflexion") or "",
                "para_meditar": entry.get("para_meditar") or [],
                "oracion": entry.get("oracion") or "",
                "tags": entry.get("tags") or [],
            }

    def __len__(self):
        return len(self._records)

    def entry_keys(self):
        """All (language, id) pairs."""
        return self._records.keys()

    def get(self, entry_id, language):
        """Return the devotional record, or None if unknown.

        Language is mandatory: ids are not language-unique (e.g. es/NVI and
        pt/NVI 2027 share 116 ids), so an id alone could return another
        language's text.
        """
        return self._records.get((language, entry_id))

    def attach(self, hits, language, limit=None):
        """Join search hits [(id, score), ...] with their content, preserving rank order.

        A hit with no content (manifest ahead of the corpus, or a removed
        devotional) is dropped with a warning: a result with no text is
        useless to a reader and misleading to an LLM prompt. `limit` stops
        after that many records, so callers can over-fetch hits to backfill
        dropped ones.
        """
        results = []
        for entry_id, score in hits:
            if limit is not None and len(results) >= limit:
                break
            record = self.get(entry_id, language)
            if record is None:
                logger.warning("search hit %r (%s) has no content in the corpus; dropped", entry_id, language)
                continue
            results.append({**record, "score": score})
        return results
