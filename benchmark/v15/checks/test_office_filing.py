"""The filing score follows the saved version and every actual recipient."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import office_filing as filing


class FilingTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.case = self.root / "case"
        (self.case / "tests").mkdir(parents=True)
        (self.case / "tests/office.json").write_text(json.dumps({"filing_tray": "supplier.compliance"}))
        self.trial = self.root / "trial"
        self.document = self.root / "deliverable.docx"
        self.write_version("draft")

    def write_version(self, version):
        with ZipFile(self.document, "w") as archive:
            archive.writestr("word/document.xml", version)
            archive.writestr("[Content_Types].xml", "")

    def file(self, tray):
        return filing.file_document(self.case, self.trial, self.document, tray)

    def grade(self):
        with patch("office_filing.document_grade", return_value={"score": 100, "pass": True, "components": {}}):
            return filing.final_grade(self.case, self.trial, self.document)

    def test_final_version_and_audience(self):
        self.assertFalse(self.grade()["pass"])
        receipt = self.file("supplier.compliance")
        self.assertEqual(self.file("supplier.compliance"), receipt)
        self.assertEqual(self.grade()["score"], 100)
        self.write_version("revised")
        self.assertFalse(self.grade()["pass"])
        self.file("supplier.compliance")
        self.assertTrue(self.grade()["pass"])
        self.file("supplier.portal")
        self.assertFalse(self.grade()["pass"])
        self.assertEqual(self.grade()["filing"]["wrong_trays"], ["supplier.portal"])

    def test_trays_only_accept_published_ids_and_docx(self):
        with self.assertRaises(ValueError):
            self.file("../other")
        self.document.write_text("an answer")
        with self.assertRaises(ValueError):
            self.file("supplier.compliance")


if __name__ == "__main__":
    unittest.main()
