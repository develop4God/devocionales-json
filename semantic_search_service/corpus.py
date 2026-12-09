"""Single reader for the Devocional_year_*.json corpus files, shared by the
embedding builder (build_semantic_embeddings.py) and the content store, so
file discovery and the legacy-filename rule live in exactly one place.
Deliberately free of heavy imports (no sentence-transformers) so the query
path can use it.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Matches both the standard Devocional_year_{year}_{lang}_{version}.json
# naming and the bare Devocional_year_{year}.json form — the latter is a
# legacy holdover (predates the _{lang}_{version} suffix convention) that
# is still index.json's canonical source for es/RVR1960. Language/version
# are read from each entry's own fields, not the filename, so both forms
# need no special case.
FILE_PATTERN = re.compile(r"^Devocional_year_\d{4}(?:_[a-z]+_.+)?\.json$")


def iter_devotionals(root=ROOT):
    """Yield (date, raw_entry) for every devotional in every corpus file under root."""
    for path in sorted(Path(root).glob("Devocional_year_*.json")):
        if not FILE_PATTERN.match(path.name):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for day_map in data["data"].values():
            for date, day_entries in day_map.items():
                for entry in day_entries:
                    yield date, entry
