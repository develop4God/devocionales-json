"""Tests for semantic_search_service/content_store.py — the id -> devotional
text lookup that turns search hits (ids) into content a client or an LLM
prompt can use. Retrieval alone returns ids; this is the missing text layer
for RAG.

Fixture tests build a tiny corpus in a temp dir (fast, no model). The parity
tests run against the real repo corpus and the committed manifest.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from semantic_search_service.config import settings
from semantic_search_service.content_store import ContentStore
from semantic_search_service.corpus import iter_devotionals

MANIFEST_PATH = settings.data_dir / "manifest.json"


def _entry(entry_id, language="en", version="NIV", **overrides):
    entry = {
        "id": entry_id,
        "language": language,
        "version": version,
        "versiculo": f"verse of {entry_id}",
        "reflexion": f"reflexion of {entry_id}",
        "para_meditar": [{"cita": "Romans 8:1", "texto": f"meditate on {entry_id}"}],
        "oracion": f"prayer of {entry_id}",
        "tags": ["Hope"],
    }
    entry.update(overrides)
    return entry


def _write_year_file(root, name, language, days):
    """days: {date: [entry, ...]} -> Devocional_year_*.json under root."""
    payload = {"data": {language: days}}
    (root / name).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


class FixtureCorpusTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_get_returns_full_content_and_metadata(self):
        _write_year_file(
            self.root, "Devocional_year_2026_en_NIV.json", "en", {"2026-01-01": [_entry("a1")]}
        )
        record = ContentStore(self.root).get("a1", "en")
        self.assertEqual(record["id"], "a1")
        self.assertEqual(record["language"], "en")
        self.assertEqual(record["version"], "NIV")
        self.assertEqual(record["date"], "2026-01-01")
        self.assertEqual(record["versiculo"], "verse of a1")
        self.assertEqual(record["reflexion"], "reflexion of a1")
        self.assertEqual(record["para_meditar"][0]["texto"], "meditate on a1")

    def test_get_unknown_id_returns_none(self):
        _write_year_file(
            self.root, "Devocional_year_2026_en_NIV.json", "en", {"2026-01-01": [_entry("a1")]}
        )
        self.assertIsNone(ContentStore(self.root).get("does-not-exist", "en"))

    def test_bare_legacy_filename_is_loaded(self):
        _write_year_file(self.root, "Devocional_year_2026.json", "es", {"2026-01-01": [_entry("r1", "es", "RVR1960")]})
        self.assertEqual(ContentStore(self.root).get("r1", "es")["version"], "RVR1960")

    def test_non_devotional_json_files_are_ignored(self):
        _write_year_file(
            self.root, "Devocional_year_2026_en_NIV.json", "en", {"2026-01-01": [_entry("a1")]}
        )
        (self.root / "index.json").write_text("{not even valid for this loader", encoding="utf-8")
        (self.root / "Devocional_year_2026_es_NVI.preview.html").write_text("<html>", encoding="utf-8")
        self.assertEqual(len(ContentStore(self.root)), 1)

    def test_missing_optional_fields_do_not_crash(self):
        bare = _entry("a1")
        del bare["reflexion"]
        bare["para_meditar"] = None
        _write_year_file(self.root, "Devocional_year_2026_en_NIV.json", "en", {"2026-01-01": [bare]})
        record = ContentStore(self.root).get("a1", "en")
        self.assertEqual(record["reflexion"], "")
        self.assertEqual(record["para_meditar"], [])

    def test_duplicate_id_within_a_language_raises(self):
        _write_year_file(self.root, "Devocional_year_2026_en_NIV.json", "en", {"2026-01-01": [_entry("dup")]})
        _write_year_file(self.root, "Devocional_year_2027_en_NIV.json", "en", {"2027-01-01": [_entry("dup")]})
        with self.assertRaisesRegex(ValueError, "dup"):
            ContentStore(self.root)

    def test_same_id_in_two_languages_resolves_per_language(self):
        # Real corpus case: es/NVI and pt/NVI 2027 share 116 ids (e.g. "1Pedro167NVI20270803")
        # because ids carry reference+version+date but no language. Returning the wrong
        # language's text to a user must be impossible.
        _write_year_file(
            self.root, "Devocional_year_2027_es_NVI.json", "es", {"2027-08-03": [_entry("1Pedro167NVI20270803", "es", "NVI", versiculo="es text")]}
        )
        _write_year_file(
            self.root, "Devocional_year_2027_pt_NVI.json", "pt", {"2027-08-03": [_entry("1Pedro167NVI20270803", "pt", "NVI", versiculo="pt text")]}
        )
        store = ContentStore(self.root)
        self.assertEqual(len(store), 2)
        self.assertEqual(store.get("1Pedro167NVI20270803", "es")["versiculo"], "es text")
        self.assertEqual(store.get("1Pedro167NVI20270803", "pt")["versiculo"], "pt text")
        self.assertIsNone(store.get("1Pedro167NVI20270803", "en"))

    def test_get_requires_a_language(self):
        _write_year_file(
            self.root, "Devocional_year_2026_en_NIV.json", "en", {"2026-01-01": [_entry("a1")]}
        )
        with self.assertRaises(TypeError):
            ContentStore(self.root).get("a1")

    def test_empty_directory_gives_empty_store(self):
        store = ContentStore(self.root)
        self.assertEqual(len(store), 0)
        self.assertIsNone(store.get("anything", "en"))

    def test_iter_devotionals_yields_date_and_raw_entry(self):
        _write_year_file(self.root, "Devocional_year_2026_en_NIV.json", "en", {"2026-02-02": [_entry("a1"), _entry("a2")]})
        rows = list(iter_devotionals(self.root))
        self.assertEqual([(date, e["id"]) for date, e in rows], [("2026-02-02", "a1"), ("2026-02-02", "a2")])

    def test_attach_returns_records_with_scores_in_hit_order(self):
        _write_year_file(
            self.root, "Devocional_year_2026_en_NIV.json", "en", {"2026-01-01": [_entry("a1"), _entry("a2")]}
        )
        hits = [("a2", 0.9), ("a1", 0.5)]
        results = ContentStore(self.root).attach(hits, "en")
        self.assertEqual([(r["id"], r["score"]) for r in results], [("a2", 0.9), ("a1", 0.5)])
        self.assertEqual(results[0]["versiculo"], "verse of a2")

    def test_attach_drops_hits_without_content_instead_of_returning_empty_text(self):
        _write_year_file(self.root, "Devocional_year_2026_en_NIV.json", "en", {"2026-01-01": [_entry("a1")]})
        with self.assertLogs("semantic_search_service.content_store", level="WARNING"):
            results = ContentStore(self.root).attach([("ghost", 0.9), ("a1", 0.5)], "en")
        self.assertEqual([r["id"] for r in results], ["a1"])

    def test_attach_limit_stops_after_enough_records_and_skips_dropped_hits(self):
        _write_year_file(
            self.root, "Devocional_year_2026_en_NIV.json", "en",
            {"2026-01-01": [_entry("a1"), _entry("a2"), _entry("a3")]},
        )
        hits = [("ghost", 0.9), ("a1", 0.8), ("a2", 0.7), ("a3", 0.6)]
        results = ContentStore(self.root).attach(hits, "en", limit=2)
        self.assertEqual([r["id"] for r in results], ["a1", "a2"])

    def test_attach_does_not_cross_languages(self):
        _write_year_file(self.root, "Devocional_year_2027_es_NVI.json", "es", {"2027-08-03": [_entry("x", "es", "NVI", versiculo="es")]})
        _write_year_file(self.root, "Devocional_year_2027_pt_NVI.json", "pt", {"2027-08-03": [_entry("x", "pt", "NVI", versiculo="pt")]})
        results = ContentStore(self.root).attach([("x", 1.0)], "pt")
        self.assertEqual(results[0]["versiculo"], "pt")

    def test_attach_does_not_mutate_the_stored_record(self):
        _write_year_file(self.root, "Devocional_year_2026_en_NIV.json", "en", {"2026-01-01": [_entry("a1")]})
        store = ContentStore(self.root)
        store.attach([("a1", 0.7)], "en")
        self.assertNotIn("score", store.get("a1", "en"))

    def test_unicode_ids_are_not_normalized_away(self):
        # ids are matched byte-for-byte as the manifest stores them; the store
        # must not silently NFC/NFD-rewrite them (Arabic combining-mark order).
        raw_id = "بَّ"  # shadda + fatha, one of two canonically-equivalent orders
        _write_year_file(
            self.root, "Devocional_year_2026_ar_NAV.json", "ar", {"2026-01-01": [_entry(raw_id, "ar", "NAV")]}
        )
        store = ContentStore(self.root)
        self.assertIsNotNone(store.get(raw_id, "ar"))
        self.assertIsNone(store.get("بَّ", "ar"))


@unittest.skipUnless(MANIFEST_PATH.exists(), f"committed manifest not found at {MANIFEST_PATH}")
class ManifestParityTests(unittest.TestCase):
    """The text layer must cover exactly what was embedded."""

    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        cls.store = ContentStore()

    def test_every_manifest_id_resolves_to_content(self):
        missing = [m["id"] for m in self.manifest if self.store.get(m["id"], m["language"]) is None]
        self.assertEqual(missing, [], f"{len(missing)} manifest ids have no content; first: {missing[:3]}")

    def test_metadata_matches_manifest(self):
        mismatches = []
        for m in self.manifest:
            record = self.store.get(m["id"], m["language"])
            if record is None:
                continue
            for field in ("language", "version", "date"):
                if record[field] != m[field]:
                    mismatches.append((m["id"], field, record[field], m[field]))
        self.assertEqual(mismatches, [], f"{len(mismatches)} metadata mismatches; first: {mismatches[:3]}")

    def test_every_resolved_record_has_verse_text(self):
        empty = [m["id"] for m in self.manifest if not (self.store.get(m["id"], m["language"]) or {}).get("versiculo")]
        self.assertEqual(empty, [])

    # Known gap, not a store bug: the corpus (18,144 devotionals) is ahead of the committed
    # manifest (14,600 embedded), e.g. 2027 es/pt NVI. This is the stale-manifest guard; it
    # flips to "unexpected success" once the corpus is re-embedded, at which point remove
    # this decorator so any future drift fails loudly.
    @unittest.expectedFailure
    def test_store_has_no_keys_absent_from_manifest(self):
        manifest_keys = {(m["language"], m["id"]) for m in self.manifest}
        orphans = [k for k in self.store.entry_keys() if k not in manifest_keys]
        self.assertEqual(orphans, [], f"{len(orphans)} devotionals not embedded; first: {orphans[:3]}")


if __name__ == "__main__":
    unittest.main()
