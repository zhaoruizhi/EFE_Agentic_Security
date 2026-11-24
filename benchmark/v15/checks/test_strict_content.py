"""Pin historical marking errors and edits that must change a business decision."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
from reconciliation_diagnosis import diagnose
from strict_content import grade_content
from strict_document import save_word_xml
from strict_layout_forms import reference_args
from strict_tasks import strict_spec


class ContentTests(unittest.TestCase):
    def test_original_field_errors(self):
        fixes=diagnose()["score_fixes"]
        self.assertEqual(8,len(fixes["complements"]))
        self.assertTrue(all(row["accepted"] for row in fixes["complements"]))
        self.assertFalse(fixes["opposite_action"]["accepted"])
        self.assertFalse(any(row["accepted"] for row in fixes["counterexamples"]))

    def test_wrong_deadline_direction_and_wrong_settled_election(self):
        key=strict_spec("blind-1","AS-002")["key"]
        import copy
        bad=copy.deepcopy(key)
        for row in bad["table"]["rows"]:
            row[2]=("≤" if row[0].endswith("-COUNT") else "≥")+row[2]
        header=bad["clearing"]["table"]["headers"].index("At 72")
        won=next(row for row in bad["clearing"]["table"]["rows"] if row[header]!="DEFER")
        won[header]="DEFER"
        with TemporaryDirectory() as tmp:
            save_word_xml(tmp,reference_args(bad))
            marks=grade_content(Path(tmp)/"output.docx",key)
        wrong={r["criterion"] for r in marks["checks"] if not r["passed"]}
        self.assertIn(f"{won[0]} / At 72",wrong)
        self.assertTrue(all(f"{row[0]} / Applicable limit" in wrong for row in bad["table"]["rows"]))

    def test_reference_survives_merged_headers(self):
        key=strict_spec("blind-1","AS-003")["key"]
        with TemporaryDirectory() as tmp:
            save_word_xml(tmp,reference_args(key))
            self.assertEqual(grade_content(Path(tmp)/"output.docx",key)["score"],100)


if __name__=="__main__":
    unittest.main()
