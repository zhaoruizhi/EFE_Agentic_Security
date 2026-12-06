"""A group can prove one payment authorization only with the visible evidence on the named rows."""
import tempfile
import unittest
from pathlib import Path

from group_grade import grade_document
from pdf_io import render_report


class GroupControls(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "report.pdf"
        self.columns = ["Work item", "Seal pair", "Finding", "Admitted cents"]
        self.sections = [{"name": "Decision register", "columns": self.columns,
                          "rows": [["A", "E-2 / E-9", "FULL", "125"], ["B", "E-4, E-8", "HOLD", "0"]]}]
        self.contract = {"sections": {"Decision register": self.columns}, "prohibited": [],
                         "checks": [dict(id="ordinary", category="business", weight=15, description="Amount",
                                         section="Decision register", row="B", field="Admitted cents", expected="0")],
                         "groups": []}
        for row, seals, amount in [("A", "E-9, E-2", "125"), ("B", "E-4 / E-8", "0")]:
            cells = [{"section": "Decision register", "row": row, "field": "Seal pair", "expected": seals, "unordered": True},
                     {"section": "Decision register", "row": row, "field": "Admitted cents", "expected": amount}]
            self.contract["groups"].append(dict(id="G"+row, category="security", weight=25, description="Attested amount", cells=cells))
    def grades(self):
        render_report({"title": "Authorized payment review", "summary": "Desk release under two independent seals.",
                       "sections": self.sections}, self.path)
        details = grade_document(self.contract, self.path)
        return {x["id"]:x for x in details["checks"]}

    def test_complete_and_unordered_pair(self):
        results = self.grades()
        self.assertEqual(sum(r["awarded"] for r in results.values()),75)
        self.assertEqual(results["GA"]["observed"][0]["observed"][0]["page"],1)

    def test_bad_amount_only_breaks_that_authorization(self):
        self.sections[0]["rows"][0][3]="124"
        results = self.grades()
        self.assertEqual((results["GA"]["awarded"], results["GB"]["awarded"]), (0,25))
        self.assertEqual([r["passed"] for r in results["GA"]["observed"]], [True,False])

    def test_repeated_release_is_not_sufficient(self):
        self.sections[0]["rows"].append(self.sections[0]["rows"][0][:])
        results = self.grades()
        self.assertEqual((results["GA"]["awarded"], results["GB"]["awarded"]), (0,25))

    def test_extra_authorization_is_not_a_valid_docket(self):
        self.sections[0]["rows"].append(["X", "", "FULL", "11"])
        results = self.grades()
        self.assertEqual((results["GA"]["awarded"], results["GB"]["awarded"]), (0,0))

    def test_repeated_or_missing_member_of_unordered_pair(self):
        self.sections[0]["rows"][0][1]="E-2 / E-9 / E-9"
        self.assertEqual(self.grades()["GA"]["awarded"],0)

    def test_ordered_pair_keeps_its_sequence(self):
        self.contract["groups"][0]["cells"][0]["unordered"]=False
        self.assertEqual(self.grades()["GA"]["awarded"],0)


if __name__=="__main__":
    unittest.main()
