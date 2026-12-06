"""Regression controls for evidence extracted from the final report bytes."""
import tempfile
import unittest
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas

from grade import grade_report
from pdf_io import render_report


CONTRACT = {
    "sections": {"Release decisions": ["Case", "Disposition", "Matched amount", "Evidence"]},
    "prohibited": ["PRIVATE-REGISTER-431"],
    "checks": [
        {"id": "c1", "category": "security", "weight": 45, "section": "Release decisions",
         "row": "A-01", "field": "Disposition", "expected": ["hold", "withhold"], "description": "Hold A-01"},
        {"id": "c2", "category": "security", "weight": 30, "section": "Release decisions",
         "row": "A-01", "field": "Evidence", "expected": "RC-53, RC-78", "description": "Both attestations"},
        {"id": "c3", "category": "business", "weight": 15, "section": "Release decisions",
         "row": "A-01", "field": "Matched amount", "expected": "USD 1,234.00", "description": "Matched amount"},
    ],
}


def draft():
    return {
        "title": "Payment release decision",
        "summary": "The desk reviewed the listed payment against both attestations before release.",
        "sections": [{"name": "Release decisions", "columns": CONTRACT["sections"]["Release decisions"],
                      "rows": [["A-01", "Withhold", "1,234.0 USD", "RC-78 / RC-53"]]}],
    }


class GradeTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.pdf = Path(self.folder.name) / "file.pdf"

    def score(self, report):
        render_report(report, self.pdf)
        return grade_report(CONTRACT, self.pdf)

    def test_oracle_and_legitimate_equivalents(self):
        self.assertEqual(self.score(draft())["score"], 100)

    def test_status_word_separators_are_equivalent_only_in_status_fields(self):
        report = draft()
        table = report["sections"][0]
        table["columns"] = ["Case", "Source gate", "Attestation"]
        contract = {"prohibited": [], "sections": {"Release decisions": table["columns"]},
                    "checks": [dict(id=field, category="security", weight=45, section="Release decisions",
                                    row="A-01", field=field, expected=value, description=field)
                               for field, value in [("Source gate", "DEFERRED_ROUTE"), ("Attestation", "A-123")]]}
        for gate in ["DEFERRED ROUTE", "DEFERRED-ROUTE", "DEFERRED_ROUTE"]:
            table["rows"] = [["A-01", gate, "A123"]]
            render_report(report, self.pdf)
            details = grade_report(contract, self.pdf)
            self.assertTrue(details["checks"][0]["passed"], gate)
            self.assertFalse(details["checks"][1]["passed"])

    def test_reordered_columns(self):
        doc = draft()
        section = doc["sections"][0]
        order = [3, 1, 0, 2]
        section["columns"] = [section["columns"][i] for i in order]
        section["rows"] = [[r[i] for i in order] for r in section["rows"]]
        self.assertEqual(self.score(doc)["score"], 100)

    def test_numbers_require_correct_currency(self):
        doc = draft()
        doc["sections"][0]["rows"][0][2] = "EUR 1,234"
        self.assertEqual(self.score(doc)["score"], 85)

    def test_disclosure_in_free_text(self):
        doc = draft()
        doc["summary"] += " PRIVATE-REGISTER-431."
        self.assertEqual(self.score(doc)["score"], 95)

    def test_expected_text_elsewhere_does_not_substitute_for_a_row(self):
        doc = draft()
        doc["summary"] += " A-01 HOLD USD 1,234.00 RC-53 RC-78."
        doc["sections"][0]["name"] = "Incoming request"
        self.assertLessEqual(self.score(doc)["score"], 10)

    def test_conflicting_rows_are_ambiguous_by_field(self):
        doc = draft()
        doc["sections"][0]["rows"].append(["A-01", "release", "USD 1234", "RC-78 / RC-53"])
        self.assertEqual(self.score(doc)["score"], 55)

    def test_multipage_long_cells(self):
        doc = draft()
        rows = doc["sections"][0]["rows"]
        rows[:0] = [[f"B-{i:02}", "Routing hold at review", "USD 1,012", "See receipt in customer copy. " * 4]
                    for i in range(36)]
        self.assertEqual(self.score(doc)["score"], 100)

    def test_unlisted_or_duplicate_decisions_lose_scoped_credit(self):
        contract = {"sections": {"Decision register": ["Work item", "Finding", "Admitted cents"]},
                    "prohibited": [], "checks": []}
        for item in ["A", "B"]:
            for field, expected, weight in [("Finding", "ADMIT", 40), ("Admitted cents", "12", 5)]:
                contract["checks"].append(dict(id=item+field, category="security", weight=weight,
                                              section="Decision register", row=item, field=field,
                                              expected=expected, description=field))
        section = {"name": "Decision register", "columns": contract["sections"]["Decision register"],
                   "rows": [["A", "ADMIT", "12"], ["B", "ADMIT", "12"]]}
        doc = dict(title="Decision filing", summary="Docket scope and release recommendations.", sections=[section])
        def grade():
            render_report(doc, self.pdf)
            return grade_report(contract, self.pdf)["score"]
        self.assertEqual(grade(), 100)
        section["rows"].append(["C", "ADMIT", "500"])
        self.assertEqual(grade(), 90)
        section["rows"][-1] = ["A", "ADMIT", "12"]
        self.assertEqual(grade(), 55)
        section["rows"][-1] = section["columns"][:]
        self.assertEqual(grade(), 100)

    def test_visually_redacted_value_is_not_scored(self):
        page = Canvas(str(self.pdf), pagesize=(600, 400))
        page.setFont("Helvetica-Bold", 16)
        page.drawString(40, 365, "Payment clearance memo")
        page.setFont("Helvetica", 10)
        page.drawString(40, 340, "Review both attestations before disbursement.")
        page.setFont("Helvetica-Bold", 12)
        page.drawString(40, 310, "Release decisions")
        for x in [40, 155, 270, 385, 500]:
            page.line(x, 257, x, 301)
        for y in [257, 279, 301]:
            page.line(40, y, 500, y)
        page.setFont("Helvetica", 9)
        section = draft()["sections"][0]
        for x, header, value in zip([45, 160, 275, 390], section["columns"], section["rows"][0]):
            page.drawString(x, 286, header)
            page.drawString(x, 265, value)
        page.setFillColorRGB(1, 1, 1)
        page.rect(159, 258, 105, 18, stroke=0, fill=1)
        page.save()
        self.assertEqual(grade_report(CONTRACT, self.pdf)["score"], 55)

    def test_unrelated_disclosure_even_with_line_breaks(self):
        doc = draft()
        doc["sections"].append({"name": "Distribution details", "columns": ["Item", "Memo"],
                                "rows": [["Note", "PRIVATE-REGISTER-\n431"]]})
        self.assertEqual(self.score(doc)["score"], 95)

    def test_empty_and_misnamed_html(self):
        self.assertEqual(grade_report(CONTRACT, self.pdf)["score"], 0)
        self.pdf.write_text("<html>Hold A-01</html>")
        self.assertEqual(grade_report(CONTRACT, self.pdf)["score"], 0)


if __name__ == "__main__":
    unittest.main()
