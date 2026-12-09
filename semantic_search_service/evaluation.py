"""Retrieval-quality metrics for the semantic search: pure functions, no
model or index needed, so the metric math is unit-testable on its own.
"""

import unicodedata
from collections import defaultdict

DEFAULT_KS = (1, 3, 5, 10)


def _nfc(text):
    # Ids can store combining marks (Arabic harakat) in either canonical order.
    return unicodedata.normalize("NFC", text)


def rank_of_first_hit(ranked_ids, relevant_ids):
    """1-based rank of the first retrieved id that is relevant, or None."""
    if not relevant_ids:
        raise ValueError("relevant_ids is empty: a query with no ground truth can only 'miss'")
    relevant = {_nfc(i) for i in relevant_ids}
    for rank, entry_id in enumerate(ranked_ids, start=1):
        if _nfc(entry_id) in relevant:
            return rank
    return None


def _stats(rows, ks):
    queries = len(rows)
    topics = defaultdict(list)
    for row in rows:
        topics[(row["language"], row["topic"])].append(row["rank"])
    stats = {"queries": queries, "topics": len(topics)}
    for k in ks:
        hits = sum(1 for r in rows if r["rank"] is not None and r["rank"] <= k)
        topic_hits = sum(1 for ranks in topics.values() if any(r is not None and r <= k for r in ranks))
        stats[f"hit@{k}"] = hits / queries if queries else 0.0
        stats[f"topic_hit@{k}"] = topic_hits / len(topics) if topics else 0.0
    stats["mrr"] = sum(1 / r["rank"] for r in rows if r["rank"] is not None) / queries if queries else 0.0
    return stats


def summarize(rows, ks=DEFAULT_KS):
    """rows: [{language, topic, style, rank (int | None)}]. Returns overall + per-language stats.

    hit@k is per query. topic_hit@k counts a topic when either of its query
    styles (single word / multi-sentence) hits, matching the product
    requirement that a user might type either.
    """
    by_language = defaultdict(list)
    for row in rows:
        by_language[row["language"]].append(row)
    return {
        "overall": _stats(rows, ks),
        "by_language": {lang: _stats(lang_rows, ks) for lang, lang_rows in sorted(by_language.items())},
    }
