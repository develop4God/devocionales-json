"""Record the semantic search retrieval baseline: runs the repo's existing
tag-verified ground-truth queries (tests/test_semantic_embeddings.py) through
the real search path (embed -> SearchIndex.search, language-restricted) and
reports hit@k / MRR per language.

The written baseline is stamped with the embeddings' content hash, so a test
fails when the embeddings change without the baseline being re-recorded.

Usage:
    uv run python devocionales_scripts/eval_semantic_search.py            # run, print, write baseline
    uv run python devocionales_scripts/eval_semantic_search.py --no-write # print only
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from semantic_search_service.config import settings
from semantic_search_service.evaluation import DEFAULT_KS, rank_of_first_hit, summarize

BASELINE_PATH = settings.data_dir / "eval_baseline.json"
ENGLISH = "en"


def load_ground_truth():
    """Flatten the test suite's ground truth into [{language, topic, style, text, relevant_ids}]."""
    from tests.test_semantic_embeddings import TestSemanticRelevance as source

    queries = []
    for topic, spec in source.TOPIC_GROUND_TRUTH.items():
        for style, text in spec["queries"].items():
            queries.append(
                {"language": ENGLISH, "topic": topic, "style": style, "text": text, "relevant_ids": set(spec["ids"])}
            )
    for language, topics in source.MULTILINGUAL_TOPIC_GROUND_TRUTH.items():
        for topic, spec in topics.items():
            for style in ("single", "multi"):
                queries.append(
                    {
                        "language": language,
                        "topic": topic,
                        "style": style,
                        "text": spec[style],
                        "relevant_ids": set(spec["ids"]),
                    }
                )
    return queries


def run(queries, ks=DEFAULT_KS):
    from semantic_search_service.embed import embed
    from semantic_search_service.search import SearchIndex

    index = SearchIndex(settings.data_dir)
    rows = []
    for q in queries:
        hits = index.search(embed(q["text"]), language=q["language"], top_n=max(ks))
        rank = rank_of_first_hit([entry_id for entry_id, _score in hits], q["relevant_ids"])
        rows.append({"language": q["language"], "topic": q["topic"], "style": q["style"], "rank": rank})
    return index, rows


def _rounded(stats):
    return {k: round(v, 4) if isinstance(v, float) else v for k, v in stats.items()}


def build_report(index, rows, ks):
    summary = summarize(rows, ks)
    return {
        "model": settings.model_name,
        "index_version": index.version,
        "embedded_entries": len(index),
        "ks": list(ks),
        "overall": _rounded(summary["overall"]),
        "by_language": {lang: _rounded(s) for lang, s in summary["by_language"].items()},
        "misses_at_max_k": [
            {"language": r["language"], "topic": r["topic"], "style": r["style"]} for r in rows if r["rank"] is None
        ],
    }


def print_report(report):
    ks = report["ks"]
    header = f"{'lang':<6}{'queries':>8}" + "".join(f"{f'hit@{k}':>8}" for k in ks) + f"{'mrr':>8}{f'topic@{ks[-1]}':>10}"
    print(header)
    for lang, s in {**report["by_language"], "ALL": report["overall"]}.items():
        print(
            f"{lang:<6}{s['queries']:>8}"
            + "".join(f"{s[f'hit@{k}']:>8.2f}" for k in ks)
            + f"{s['mrr']:>8.2f}{s[f'topic_hit@{ks[-1]}']:>10.2f}"
        )
    print(f"\nmisses at k={ks[-1]}: {len(report['misses_at_max_k'])}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-write", action="store_true", help="print the report without writing the baseline file")
    args = parser.parse_args()

    index, rows = run(load_ground_truth())
    report = build_report(index, rows, DEFAULT_KS)
    print_report(report)
    if not args.no_write:
        BASELINE_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"\nwrote {BASELINE_PATH}")


if __name__ == "__main__":
    main()
