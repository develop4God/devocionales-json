"""Tests for semantic_search_service/ — the shared search core (search.py),
query embedding (embed.py), and the FastAPI wrapper (api.py) that a web page
or the Flutter app calls into, instead of each client re-implementing
brute-force cosine search or shipping its own copy of the bge-m3 model.

Structural/index tests (no model download) run always. Tests that embed a
real query or hit the live /search and /related endpoints require
RUN_SEMANTIC_MODEL_TESTS=1, matching tests/test_semantic_embeddings.py's gate.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from semantic_search_service.search import DATA_DIR, DIM, SearchIndex

RUN_MODEL_TESTS = os.environ.get("RUN_SEMANTIC_MODEL_TESTS") == "1"


class DataDirOverrideTests(unittest.TestCase):
    def test_semantic_search_data_dir_env_var_overrides_default(self):
        # A fresh interpreter is required: search.py resolves DATA_DIR at
        # import time, and this test's own process already imported it
        # with the real path above.
        result = subprocess.run(
            [sys.executable, "-c", "from semantic_search_service.search import DATA_DIR; print(DATA_DIR)"],
            cwd=ROOT,
            env={**os.environ, "SEMANTIC_SEARCH_DATA_DIR": "/tmp/some-other-dir"},
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(result.stdout.strip(), "/tmp/some-other-dir")


@unittest.skipUnless(DATA_DIR.exists(), f"committed embeddings not found at {DATA_DIR}")
class SearchChatCliTests(unittest.TestCase):
    def _run(self, *args):
        return subprocess.run(
            [sys.executable, "devocionales_scripts/search_chat.py", *args],
            cwd=ROOT,
            input="",
            capture_output=True,
            text=True,
            check=False,
        )

    def test_unknown_language_exits_with_usage_error_not_a_traceback(self):
        result = self._run("--language", "xx")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown language", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_language_is_required(self):
        result = self._run()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--language", result.stderr)


@unittest.skipUnless(DATA_DIR.exists(), f"committed embeddings not found at {DATA_DIR}")
class ApiStartupTests(unittest.TestCase):
    """The index and content store are built at startup, so a corrupt corpus fails
    the deploy instead of the first user request."""

    def setUp(self):
        from semantic_search_service import api as api_module

        self.api = api_module
        self.addCleanup(setattr, api_module, "_store", None)
        api_module._store = None

    def test_startup_builds_the_content_store(self):
        from fastapi.testclient import TestClient

        with TestClient(self.api.app):
            self.assertIsNotNone(self.api._store)

    def test_startup_fails_loudly_when_the_corpus_is_corrupt(self):
        from fastapi.testclient import TestClient

        with (
            patch.object(self.api, "ContentStore", side_effect=ValueError("duplicate id")),
            self.assertRaises(ValueError),
            TestClient(self.api.app),
        ):
            pass


class PerLanguageMatrixTests(unittest.TestCase):
    def _index(self, tmp, languages):
        manifest = [{"id": f"id{i}", "language": lang, "version": "V", "date": "2026-01-01"} for i, lang in enumerate(languages)]
        (Path(tmp) / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        np.eye(len(manifest), DIM, dtype="<f4").tofile(Path(tmp) / "embeddings.bin")
        return SearchIndex(tmp)

    def test_contiguous_language_block_is_a_view_not_a_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            index = self._index(tmp, ["es", "es", "pt", "pt"])
            self.assertTrue(np.shares_memory(index._vectors_by_language["pt"], index.vectors))

    def test_non_contiguous_language_still_ranks_correctly(self):
        # Mirrors the real manifest, where es/RVR1960 is appended after the other languages.
        with tempfile.TemporaryDirectory() as tmp:
            index = self._index(tmp, ["es", "pt", "es"])
            query = index.vectors[2]
            results = index.search(query, language="es", top_n=5)
            self.assertEqual([rid for rid, _ in results], ["id2", "id0"])
            self.assertEqual([rid for rid, _ in index.search(query, language="pt", top_n=5)], ["id1"])


class DuplicateIdGuardTests(unittest.TestCase):
    """id_to_row is keyed by id alone, so a duplicate id would silently map to the
    last row (possibly another language's text). Loading must fail loudly instead."""

    def _write_index(self, tmp, ids_and_languages):
        manifest = [{"id": i, "language": lang, "version": "NVI", "date": "2027-08-03"} for i, lang in ids_and_languages]
        (Path(tmp) / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        np.zeros((len(manifest), DIM), dtype="<f4").tofile(Path(tmp) / "embeddings.bin")

    def test_duplicate_id_across_languages_raises_on_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._write_index(tmp, [("1Pedro167NVI20270803", "es"), ("1Pedro167NVI20270803", "pt")])
            with self.assertRaisesRegex(ValueError, "1Pedro167NVI20270803"):
                SearchIndex(tmp)

    def test_unique_ids_load_normally(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._write_index(tmp, [("a", "es"), ("b", "pt")])
            self.assertEqual(len(SearchIndex(tmp)), 2)


@unittest.skipUnless(DATA_DIR.exists(), f"committed embeddings not found at {DATA_DIR}")
class SearchIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = SearchIndex()

    def test_loads_manifest_and_vectors_with_matching_row_count(self):
        self.assertEqual(len(self.index.manifest), self.index.vectors.shape[0])
        self.assertEqual(self.index.vectors.shape[1], DIM)

    def test_vectors_are_unit_normalized(self):
        norms = np.linalg.norm(self.index.vectors[:50], axis=1)
        np.testing.assert_allclose(norms, 1.0, atol=1e-3)

    def test_version_is_stable_across_instances(self):
        other = SearchIndex()
        self.assertEqual(self.index.version, other.version)
        self.assertEqual(len(self.index.version), 16)

    def test_related_excludes_the_source_entry_itself(self):
        sample_id = self.index.manifest[0]["id"]
        results = self.index.related(sample_id, top_n=5)
        result_ids = [rid for rid, _score in results]
        self.assertNotIn(sample_id, result_ids)
        self.assertEqual(len(results), 5)

    def test_related_is_always_restricted_to_the_source_language(self):
        # Mixing languages shows users text they can't read; there is no opt-out.
        for sample in (self.index.manifest[0], self.index.manifest[-1]):
            results = self.index.related(sample["id"], top_n=5)
            self.assertEqual(len(results), 5)
            for rid, _score in results:
                self.assertEqual(self.index.entry(rid)["language"], sample["language"])

    def test_related_no_longer_accepts_a_cross_language_switch(self):
        with self.assertRaises(TypeError):
            self.index.related(self.index.manifest[0]["id"], top_n=5, same_language=False)

    def test_related_unknown_id_raises_key_error(self):
        with self.assertRaises(KeyError):
            self.index.related("not-a-real-id", top_n=5)

    def test_search_with_self_vector_ranks_self_first(self):
        sample = self.index.manifest[0]
        query_vector = self.index.vectors[0]
        results = self.index.search(query_vector, language=sample["language"], top_n=3)
        self.assertEqual(results[0][0], sample["id"])
        self.assertAlmostEqual(results[0][1], 1.0, places=3)

    def test_search_language_filter_restricts_results(self):
        sample = self.index.manifest[0]
        query_vector = self.index.vectors[0]
        results = self.index.search(query_vector, language=sample["language"], top_n=10)
        for rid, _score in results:
            self.assertEqual(self.index.entry(rid)["language"], sample["language"])

    def test_search_requires_a_language(self):
        query_vector = self.index.vectors[0]
        with self.assertRaises(TypeError):
            self.index.search(query_vector, top_n=3)

    def test_search_rejects_empty_or_unknown_language(self):
        query_vector = self.index.vectors[0]
        for bad in (None, "", "xx", "ES"):
            with self.subTest(language=bad), self.assertRaises(ValueError):
                self.index.search(query_vector, language=bad, top_n=3)

    def test_languages_lists_every_language_in_the_manifest(self):
        self.assertEqual(set(self.index.languages), {e["language"] for e in self.index.manifest})
        self.assertGreaterEqual(len(self.index.languages), 10)

    def test_search_returns_only_requested_language_for_every_language(self):
        query_vector = self.index.vectors[0]
        for language in self.index.languages:
            with self.subTest(language=language):
                results = self.index.search(query_vector, language=language, top_n=10)
                self.assertEqual(len(results), 10)
                for rid, _score in results:
                    self.assertEqual(self.index.entry(rid)["language"], language)

    def test_search_top_n_larger_than_language_rows_returns_all_of_them(self):
        language = self.index.manifest[0]["language"]
        rows = sum(1 for e in self.index.manifest if e["language"] == language)
        results = self.index.search(self.index.vectors[0], language=language, top_n=rows + 500)
        self.assertEqual(len(results), rows)

    def test_entry_returns_none_for_unknown_id(self):
        self.assertIsNone(self.index.entry("not-a-real-id"))


@unittest.skipUnless(DATA_DIR.exists(), f"committed embeddings not found at {DATA_DIR}")
class SearchContentApiTests(unittest.TestCase):
    """/search returns each hit's full text. Query embedding is stubbed with a corpus
    vector, so these run without the bge-m3 model."""

    CONTENT_FIELDS = ("id", "score", "language", "version", "date", "versiculo", "reflexion", "para_meditar", "oracion", "tags")

    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient

        from semantic_search_service import api as api_module

        cls.api = api_module
        cls.client = TestClient(api_module.app)
        cls.index = api_module.get_index()
        cls.sample = next(e for e in cls.index.manifest if e["language"] == "es")

    def _post(self, **body):
        vector = self.index.vectors[self.index.id_to_row[self.sample["id"]]]
        with patch.object(self.api, "embed", return_value=vector):
            return self.client.post("/search", json={"query": "ansiedad", "language": "es", **body})

    def test_each_hit_carries_full_content_in_the_requested_language(self):
        response = self._post(top_n=5)
        self.assertEqual(response.status_code, 200)
        results = response.json()
        self.assertEqual(len(results), 5)
        for item in results:
            for field in self.CONTENT_FIELDS:
                self.assertIn(field, item)
            self.assertEqual(item["language"], "es")
            self.assertTrue(item["versiculo"])

    def test_top_hit_content_matches_the_content_store(self):
        top = self._post(top_n=1).json()[0]
        self.assertEqual(top["id"], self.sample["id"])
        self.assertAlmostEqual(top["score"], 1.0, places=3)
        record = self.api.get_store().get(self.sample["id"], "es")
        self.assertEqual(top["versiculo"], record["versiculo"])
        self.assertEqual(top["reflexion"], record["reflexion"])

    def test_hit_without_content_is_dropped_not_returned_empty(self):
        store = self.api.get_store()
        real_get = store.get
        with patch.object(store, "get", side_effect=lambda i, lang: None if i == self.sample["id"] else real_get(i, lang)):
            results = self._post(top_n=5).json()
        self.assertNotIn(self.sample["id"], [r["id"] for r in results])
        self.assertTrue(all(r["versiculo"] for r in results))
        # Dropped hits are backfilled from lower ranks, so the client still gets top_n rows.
        self.assertEqual(len(results), 5)

    def test_top_n_out_of_range_is_rejected(self):
        for bad in (0, -1, 1000):
            with self.subTest(top_n=bad):
                self.assertEqual(self._post(top_n=bad).status_code, 422)

    def test_related_top_n_out_of_range_is_rejected(self):
        for bad in (0, -1, 1000):
            with self.subTest(top_n=bad):
                response = self.client.get(f"/related/{self.sample['id']}", params={"top_n": bad})
                self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.get(f"/related/{self.sample['id']}", params={"top_n": 5}).status_code, 200)

    def test_blank_query_is_rejected(self):
        for bad in ("", "   "):
            with self.subTest(query=repr(bad)):
                self.assertEqual(self._post(query=bad).status_code, 422)


@unittest.skipUnless(
    RUN_MODEL_TESTS,
    "requires RUN_SEMANTIC_MODEL_TESTS=1 — downloads BAAI/bge-m3 (~2GB) and runs live queries",
)
@unittest.skipUnless(DATA_DIR.exists(), f"committed embeddings not found at {DATA_DIR}")
class EmbedAndApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient

        import semantic_search_service.api as api_module

        cls.client = TestClient(api_module.app)

    def test_embed_returns_unit_normalized_vector(self):
        from semantic_search_service.embed import embed

        vector = embed("Dios es amor")
        self.assertEqual(vector.shape, (DIM,))
        self.assertAlmostEqual(float(np.linalg.norm(vector)), 1.0, places=3)

    def test_manifest_version_endpoint(self):
        response = self.client.get("/manifest/version")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("version", body)
        self.assertGreater(body["count"], 0)

    def test_search_endpoint_returns_relevant_spanish_result(self):
        response = self.client.post("/search", json={"query": "tengo miedo y ansiedad", "language": "es", "top_n": 5})
        self.assertEqual(response.status_code, 200)
        results = response.json()
        self.assertEqual(len(results), 5)
        for item in results:
            self.assertIn("id", item)
            self.assertIn("score", item)

    def test_related_endpoint_matches_search_core(self):
        from semantic_search_service.search import SearchIndex

        index = SearchIndex()
        sample_id = index.manifest[0]["id"]
        response = self.client.get(f"/related/{sample_id}", params={"top_n": 3})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body), 3)
        expected = index.related(sample_id, top_n=3)
        self.assertEqual([item["id"] for item in body], [rid for rid, _score in expected])

    def test_search_endpoint_requires_language(self):
        response = self.client.post("/search", json={"query": "ansiedad", "top_n": 5})
        self.assertEqual(response.status_code, 422)
        response = self.client.post("/search", json={"query": "ansiedad", "language": None})
        self.assertEqual(response.status_code, 422)

    def test_search_endpoint_rejects_unknown_language(self):
        response = self.client.post("/search", json={"query": "ansiedad", "language": "xx"})
        self.assertEqual(response.status_code, 422)

    def test_related_endpoint_stays_in_source_language(self):
        from semantic_search_service.search import SearchIndex

        index = SearchIndex()
        sample = index.manifest[0]
        response = self.client.get(f"/related/{sample['id']}", params={"top_n": 5})
        for item in response.json():
            self.assertEqual(index.entry(item["id"])["language"], sample["language"])

    def test_related_endpoint_404s_on_unknown_id(self):
        response = self.client.get("/related/not-a-real-id")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
