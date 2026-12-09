"""Tests for the retrieval eval baseline (semantic_search_service/evaluation.py and
devocionales_scripts/eval_semantic_search.py): the metric math, the ground-truth
loader, and that the committed baseline file belongs to the committed embeddings.
No model needed.
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "devocionales_scripts"))

from eval_semantic_search import BASELINE_PATH, load_ground_truth

from semantic_search_service.config import settings
from semantic_search_service.evaluation import rank_of_first_hit, summarize


class RankOfFirstHitTests(unittest.TestCase):
    def test_returns_one_based_rank_of_first_relevant_id(self):
        self.assertEqual(rank_of_first_hit(["a", "b", "c"], {"a"}), 1)
        self.assertEqual(rank_of_first_hit(["a", "b", "c"], {"c", "b"}), 2)

    def test_returns_none_when_nothing_relevant_is_retrieved(self):
        self.assertIsNone(rank_of_first_hit(["a", "b"], {"z"}))
        self.assertIsNone(rank_of_first_hit([], {"z"}))

    def test_matches_ids_across_unicode_normalization_forms(self):
        # Arabic combining marks can be stored in either canonical order; same entry.
        retrieved = ["بَّ"]
        relevant = {"بَّ"}
        self.assertEqual(rank_of_first_hit(retrieved, relevant), 1)

    def test_empty_relevant_set_is_an_error_not_a_silent_miss(self):
        with self.assertRaises(ValueError):
            rank_of_first_hit(["a"], set())


def _row(language, topic, style, rank):
    return {"language": language, "topic": topic, "style": style, "rank": rank}


class SummarizeTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            _row("es", "anxiety", "single", 1),
            _row("es", "anxiety", "multi", None),
            _row("es", "rest", "single", None),
            _row("es", "rest", "multi", None),
        ]

    def test_query_level_hit_rate_and_mrr(self):
        stats = summarize(self.rows, ks=(1, 10))["by_language"]["es"]
        self.assertEqual(stats["queries"], 4)
        self.assertEqual(stats["hit@1"], 0.25)
        self.assertEqual(stats["hit@10"], 0.25)
        self.assertEqual(stats["mrr"], 0.25)

    def test_topic_hit_counts_a_topic_when_either_style_hits(self):
        stats = summarize(self.rows, ks=(10,))["by_language"]["es"]
        self.assertEqual(stats["topics"], 2)
        self.assertEqual(stats["topic_hit@10"], 0.5)

    def test_hit_at_k_respects_the_cutoff_and_never_decreases_with_k(self):
        rows = [_row("en", "t", "single", 4), _row("en", "t", "multi", 9)]
        stats = summarize(rows, ks=(1, 3, 5, 10))["by_language"]["en"]
        self.assertEqual([stats["hit@1"], stats["hit@3"], stats["hit@5"], stats["hit@10"]], [0.0, 0.0, 0.5, 1.0])
        self.assertAlmostEqual(stats["mrr"], (1 / 4 + 1 / 9) / 2)

    def test_overall_pools_all_languages_and_languages_are_kept_separate(self):
        rows = self.rows + [_row("pt", "anxiety", "single", 2), _row("pt", "anxiety", "multi", 3)]
        summary = summarize(rows, ks=(10,))
        self.assertEqual(sorted(summary["by_language"]), ["es", "pt"])
        self.assertEqual(summary["by_language"]["pt"]["hit@10"], 1.0)
        self.assertEqual(summary["overall"]["queries"], 6)
        self.assertAlmostEqual(summary["overall"]["hit@10"], 3 / 6)

    def test_empty_input_does_not_divide_by_zero(self):
        summary = summarize([], ks=(10,))
        self.assertEqual(summary["by_language"], {})
        self.assertEqual(summary["overall"]["queries"], 0)
        self.assertEqual(summary["overall"]["hit@10"], 0.0)


class GroundTruthLoaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.queries = load_ground_truth()

    def test_covers_all_ten_languages(self):
        self.assertEqual(
            {q["language"] for q in self.queries}, {"en", "es", "pt", "fr", "de", "ar", "fil", "hi", "ja", "zh"}
        )

    def test_every_query_has_text_and_relevant_ids(self):
        for q in self.queries:
            with self.subTest(language=q["language"], topic=q["topic"], style=q["style"]):
                self.assertTrue(q["text"].strip())
                self.assertTrue(q["relevant_ids"])
                self.assertIn(q["style"], ("single", "multi"))

    def test_each_topic_has_both_styles(self):
        styles = {}
        for q in self.queries:
            styles.setdefault((q["language"], q["topic"]), set()).add(q["style"])
        for key, found in styles.items():
            with self.subTest(key=key):
                self.assertEqual(found, {"single", "multi"})


class SingleSourceGroundTruthTests(unittest.TestCase):
    def test_test_suite_and_eval_share_one_ground_truth(self):
        from semantic_search_service import eval_ground_truth
        from tests.test_semantic_embeddings import TestSemanticRelevance

        self.assertIs(TestSemanticRelevance.TOPIC_GROUND_TRUTH, eval_ground_truth.TOPIC_GROUND_TRUTH)
        self.assertIs(
            TestSemanticRelevance.MULTILINGUAL_TOPIC_GROUND_TRUTH, eval_ground_truth.MULTILINGUAL_TOPIC_GROUND_TRUTH
        )


@unittest.skipUnless(BASELINE_PATH.exists(), "baseline not generated yet")
class CommittedBaselineTests(unittest.TestCase):
    def test_baseline_describes_the_committed_embeddings(self):
        from semantic_search_service.search import SearchIndex

        baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            baseline["index_version"],
            SearchIndex(settings.data_dir).version,
            "baseline is stale: embeddings changed since it was recorded; rerun eval_semantic_search.py",
        )

    def test_baseline_has_every_language(self):
        baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            set(baseline["by_language"]), {"en", "es", "pt", "fr", "de", "ar", "fil", "hi", "ja", "zh"}
        )


if __name__ == "__main__":
    unittest.main()
