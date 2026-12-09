"""validate_duplicates must scan every Devocional_year_*.json (incl. 2027+)
and flag ids shared across files, so new years cannot silently escape it."""

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "devocionales_scripts"))
import validate_duplicates as vd


def _write(root: Path, name: str, ids: list[str]) -> None:
    entries = {
        f"2027-01-{i + 1:02d}": [{"id": e, "date": f"2027-01-{i + 1:02d}"}]
        for i, e in enumerate(ids)
    }
    (root / name).write_text(json.dumps({"data": {"xx": entries}}), encoding="utf-8")


def _run(base: Path) -> tuple[int, str]:
    out = io.StringIO()
    with (
        mock.patch.dict(os.environ, {"DEVOTIONAL_PATH": str(base)}),
        redirect_stdout(out),
    ):
        return vd.validate_all_files(), out.getvalue()


class TestValidateDuplicates(unittest.TestCase):
    def test_2027_files_are_scanned_and_shared_id_is_flagged(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            _write(root, "Devocional_year_2027_es_NVI.json", ["Juan316NVI20270101"])
            _write(root, "Devocional_year_2027_pt_NVI.json", ["Juan316NVI20270101"])
            code, out = _run(root)
        self.assertEqual(code, 1)
        self.assertIn("Devocional_year_2027_pt_NVI.json", out)

    def test_unique_ids_across_files_pass(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            _write(root, "Devocional_year_2027_es_NVI.json", ["Juan316NVI20270101es"])
            _write(root, "Devocional_year_2027_pt_NVI.json", ["Juan316NVI20270101pt"])
            code, _ = _run(root)
        self.assertEqual(code, 0)

    def test_empty_directory_is_not_a_pass(self):
        with TemporaryDirectory() as d:
            code, _ = _run(Path(d))
        self.assertEqual(code, 1)

    def test_real_corpus_has_no_duplicate_ids(self):
        code, out = _run(ROOT)
        self.assertEqual(code, 0, out[-800:])


if __name__ == "__main__":
    unittest.main()
