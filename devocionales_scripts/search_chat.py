"""Manual end-to-end sanity check: a minimal terminal chat over the
committed semantic search corpus. Type a sentence, verse reference, or
word; get back the matching devotional's verse + reflection, the way a
real user's search would surface it — not just an id/score pair.

Usage:
    uv run python devocionales_scripts/search_chat.py --language es
    uv run python devocionales_scripts/search_chat.py --language en --top 3
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from semantic_search_service.content_store import ContentStore
from semantic_search_service.embed import embed
from semantic_search_service.search import SearchIndex


def format_result(rank, score, entry, content):
    lines = [f"  #{rank}  score={score:.4f}  {entry['id']}  ({entry['language']}, {entry['version']}, {entry['date']})"]
    if content is None:
        lines.append("      [content not found in source JSON]")
        return "\n".join(lines)
    if content.get("versiculo"):
        lines.append(f"      Verse: {content['versiculo']}")
    if content.get("reflexion"):
        reflexion = content["reflexion"]
        preview = reflexion if len(reflexion) <= 300 else reflexion[:300] + "…"
        lines.append(f"      Reflection: {preview}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--language", required=True, help="Language code to search, e.g. es")
    parser.add_argument("--top", type=int, default=5)
    args = parser.parse_args()

    language = args.language
    top_n = args.top

    print("Loading search index and model (bge-m3)...")
    index = SearchIndex()
    if language not in index.languages:
        parser.error(f"unknown language {language!r}; expected one of {index.languages}")
    store = ContentStore(ROOT)
    print(f"Ready — {len(index)} entries loaded.")
    print("Type a query, or a command: :lang <code>, :top <n>, quit\n")

    while True:
        prompt = f"search[{language}]> "
        try:
            query = input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not query:
            continue
        if query.lower() in ("quit", "exit", "q"):
            break

        if query.startswith(":lang"):
            parts = query.split(maxsplit=1)
            if len(parts) == 2 and parts[1].strip() in index.languages:
                language = parts[1].strip()
                print(f"  language -> {language}\n")
            else:
                print(f"  usage: :lang <{'|'.join(index.languages)}>\n")
            continue
        if query.startswith(":top"):
            parts = query.split(maxsplit=1)
            if len(parts) == 2 and parts[1].strip().isdigit():
                top_n = int(parts[1].strip())
                print(f"  top -> {top_n}\n")
            else:
                print("  usage: :top <number>\n")
            continue

        vector = embed(query)
        results = index.search(vector, language=language, top_n=top_n)

        if not results:
            print("  (no results)")
            continue

        for rank, (entry_id, score) in enumerate(results, start=1):
            entry = index.entry(entry_id)
            content = store.get(entry["id"], entry["language"])
            print(format_result(rank, score, entry, content))
        print()


if __name__ == "__main__":
    main()
