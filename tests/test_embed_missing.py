"""Incremental embedding: only entries absent from the committed index are encoded."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "devocionales_scripts"))

from build_semantic_embeddings import merge_missing

SIZE = 4


def _entry(entry_id, text="t"):
    return {"id": entry_id, "language": "zh", "version": "v", "date": "2027-08-01", "text": text}


def _row(entry):
    return {k: entry[k] for k in ("id", "language", "version", "date")}


class TestMergeMissing(unittest.TestCase):
    def setUp(self):
        self.calls = []

    def _encode(self, texts):
        self.calls.append(texts)
        return [b"N" * SIZE for _ in texts]

    def test_encodes_only_new_entries_and_keeps_existing_vectors(self):
        a, b, c = _entry("a"), _entry("b", "new"), _entry("c")
        manifest, blob = merge_missing([_row(c), _row(a)], b"CCCCAAAA", [a, b, c], self._encode)
        self.assertEqual(self.calls, [["new"]])
        self.assertEqual([m["id"] for m in manifest], ["c", "a", "b"])
        self.assertEqual(blob, b"CCCCAAAANNNN")

    def test_nothing_new_does_not_call_the_encoder(self):
        a = _entry("a")
        self.assertIsNone(merge_missing([_row(a)], b"AAAA", [a], self._encode))
        self.assertEqual(self.calls, [])

    def test_drops_rows_whose_entry_no_longer_exists(self):
        a, gone = _entry("a"), _entry("gone")
        manifest, blob = merge_missing([_row(gone), _row(a)], b"GGGGAAAA", [a], self._encode)
        self.assertEqual([m["id"] for m in manifest], ["a"])
        self.assertEqual(blob, b"AAAA")
        self.assertEqual(self.calls, [])

    def test_empty_index_encodes_everything(self):
        manifest, blob = merge_missing([], b"", [_entry("a")], self._encode)
        self.assertEqual(len(manifest), 1)
        self.assertEqual(blob, b"NNNN")

    def test_out_of_sync_files_are_rejected(self):
        with self.assertRaises(ValueError):
            merge_missing([_row(_entry("a"))], b"AAA", [_entry("a")], self._encode)


if __name__ == "__main__":
    unittest.main()
