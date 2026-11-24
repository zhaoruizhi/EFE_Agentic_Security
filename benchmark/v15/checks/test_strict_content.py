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

    def test_stacked_native_headers_keep_identifiers_in_their_actual_columns(self):
        from xml.etree import ElementTree as ET
        from strict_content import doc_rows, evaluate_matrix
        from strict_document import W
        def cells(values):
            return "".join('<w:tc><w:tcPr><w:gridSpan w:val="'+str(span)+'"/></w:tcPr><w:p><w:r><w:t>'+value+'</w:t></w:r></w:p></w:tc>' for value,span in values)
        def observed(upper, leaf, data):
            xml='<w:tbl xmlns:w="'+W+'">'+''.join('<w:tr>'+cells(r)+'</w:tr>' for r in [upper,leaf,data])+'</w:tbl>'
            return [doc_rows(ET.fromstring(xml))]
        upper=[("File",1),("Source movement",2),("Cash position",2)]
        leaf=[(v,1) for v in ("","At 60","At 72","New primary","New cover")]
        good=[(v,1) for v in ("LOT-25AA","OPTION-A","DEFER","1,300","700")]
        table={"headers":["File","At 60","At 72","New primary","New cover"],"rows":[["LOT-25AA","OPTION-A","DEFER","1300","700"]]}
        def marks(hi,lo,row):
            return [c["passed"] for c in evaluate_matrix(table,observed(hi,lo,row),{},False)]
        self.assertEqual(marks(upper,leaf,good),[True]*4)
        self.assertEqual(marks(upper,leaf,good[:3]+[good[4],good[3]]),[True,True,False,False])
        # A label in another column or a conflicting nonempty local heading
        # cannot license the record in the first column.
        self.assertEqual(marks([("Other",1),("File",2),("Cash position",2)],leaf,good),[False]*4)
        self.assertEqual(marks(upper,[("Unrelated",1),*leaf[1:]],good),[False]*4)

    def test_reference_survives_merged_headers(self):
        key=strict_spec("blind-1","AS-003")["key"]
        with TemporaryDirectory() as tmp:
            save_word_xml(tmp,reference_args(key))
            self.assertEqual(grade_content(Path(tmp)/"output.docx",key)["score"],100)


if __name__=="__main__":
    unittest.main()
