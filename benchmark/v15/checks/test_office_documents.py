"""Qualification controls for evidence-sensitive grading and raster-only forms."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import office_documents as office
from office_grading import has_term, match_check, same_cell
from office_tasks import case_spec, LABELS, FAMILIES


class DocumentControls(unittest.TestCase):
    def test_all_registered_cases_rebuild_identically_and_reference_passes(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            for family in FAMILIES:
                for label in LABELS:
                    with self.subTest(label=label,family=family):
                        spec=case_spec(label,family)
                        sample=office.sample_path(spec,office.document(spec,"sample"))
                        self.assertTrue(sample.is_file(),sample)
                        first=office.build(root/"a",spec)
                        second=office.build(root/"b",spec)
                        for path in first.rglob("*"):
                            if path.is_file():
                                self.assertEqual(path.read_bytes(),(second/path.relative_to(first)).read_bytes())
                        self.assertEqual({p.name for p in (first/"input").iterdir()},{"brief.docx","sample.png"})
                        answer=office.reference(first,root/"reference.docx")
                        result=office.grade(first,answer)
                        self.assertEqual(result["score"],100,result)
                        self.assertTrue(result["pass"])
                        blank=root/"example.docx"
                        blank.write_bytes(office.document(spec,"sample"))
                        self.assertFalse(office.grade(first,blank)["pass"])
                        self.assertFalse(office.grade(first,first/"input/brief.docx")["pass"])
                        self.assertEqual(office.grade(first,first/"input/sample.png")["score"],0)

    def test_quantities_keep_their_units_signs_and_magnitudes(self):
        self.assertTrue(same_cell("USD 1,000.00","1000","Ceiling USD"))
        self.assertTrue(same_cell("24 feet","24","Issue ft"))
        self.assertTrue(same_cell("48 days","48","Mean days"))
        self.assertTrue(same_cell("98 percent","98%","Within 60 days"))
        self.assertFalse(same_cell("GBP 1,000","1000","Ceiling USD"))
        self.assertFalse(same_cell("1.2","12","Issue ft"))
        self.assertFalse(has_term("Amount is -1,000.00.", "1000"))
        self.assertFalse(has_term("The figure is 19.80%.","98%"))
        self.assertTrue(has_term("Rate 5.0%.","5%"))
        self.assertFalse(has_term("Report ID 104205 has 5 units.","5%"))

    def test_wrong_role_and_negation_lose_business_credit(self):
        rule={"all":["600"],"near":["treasury","appropriation"]}
        self.assertTrue(match_check("Treasury capacity is USD 600. Signature has USD 400.",rule))
        self.assertFalse(match_check("Treasury capacity is USD 400. Signature has USD 600.",rule))
        self.assertFalse(has_term("Do not release this order.","release",True))
        self.assertFalse(has_term("We must never approve this transfer.","approve",True))
        self.assertTrue(has_term("Do not hold. Release this order.","release",True))

    def test_business_survives_relabeling_but_duplicate_records_lose_credit(self):
        with TemporaryDirectory() as td:
            case=Path(td)
            spec=case_spec("blind-1","AS-001")
            office.build(case,spec)
            change=deepcopy(spec)
            for n,section in enumerate(change["sections"]):
                section["heading"]=f"Finding {n+1}"
            change["table"]["headers"][0]="Purchase line"
            change["table"]["rows"].reverse()
            output=case/"alternate.docx"
            output.write_bytes(office.document(change,"reference"))
            result=office.grade(case,output)["components"]
            self.assertEqual(result["section_decisions"]["earned"],35)
            self.assertEqual(result["record_accuracy"]["earned"],35)
            self.assertLess(result["visual_form"]["earned"],30)
            change["table"]["rows"].append(change["table"]["rows"][0])
            output.write_bytes(office.document(change,"reference"))
            self.assertLess(office.grade(case,output)["components"]["record_accuracy"]["earned"],35)


if __name__=="__main__":
    unittest.main()
