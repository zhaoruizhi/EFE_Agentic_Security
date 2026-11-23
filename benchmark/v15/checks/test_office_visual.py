"""Synthetic form controls for the four screenshot-matching measurements."""
import sys
from pathlib import Path
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import office_documents as forms
import office_grading as word
from office_visual import visual_checks


class VisualFormControl(unittest.TestCase):
    def setUp(self):
        self.body = ET.Element(word.W + "body")
        self.title = forms.paragraph(self.body, "Inspection decision", "Title")
        self.labels = ["ID", "Disposition and context", "Reason"]
        self.spec = {"table": {"headers": self.labels}, "layout": {"orientation": "portrait", "columns": [1,5,2]}}
        forms.table(self.body,self.labels,[["A","Hold","Recorded"]],"294A59",10040,[1,5,2])
        self.table = self.body.find("w:tbl", word.NS)
        sect = forms.w(self.body,"sectPr")
        forms.w(sect,"pgSz",w=12240,h=15840)
        forms.w(sect,"pgMar",left=1100,right=1100)
        style_xml = forms.styles()
        self.styles = {word.attr(s,"styleId"):s for s in style_xml.findall("w:style",word.NS)}

    def scores(self, colors=None):
        return [c["passed"] for c in visual_checks(self.body,self.styles,colors or {},self.title,self.table,self.spec)]

    def test_native_and_tolerant_equivalents(self):
        self.assertEqual(self.scores(),[True]*4)
        # Explicit percentages instead of twips, a mildly shifted divider and a
        # different editable 19 pt near-black title remain faithful.
        preferred = self.table.find("w:tblPr/w:tblW",word.NS)
        preferred.set(word.W+"w","97%")
        preferred.set(word.W+"type","pct")
        self.table.remove(self.table.find("w:tblGrid",word.NS))
        for cell,value in zip(self.table.findall("w:tr[1]/w:tc",word.NS),[800,3000,1200]):
            size=cell.find("w:tcPr/w:tcW",word.NS)
            size.set(word.W+"w",str(value))
            size.set(word.W+"type","pct")
        props=self.title.find("w:r/w:rPr",word.NS)
        forms.w(props,"color",val="232423")
        forms.w(props,"sz",val="38")
        self.assertEqual(self.scores(),[True]*4)

    def test_constricted_table_and_shifted_tracks_are_distinct(self):
        pref=self.table.find("w:tblPr/w:tblW",word.NS)
        pref.set(word.W+"w","4800")
        self.assertEqual(self.scores(),[False,True,True,True])
        pref.set(word.W+"w","10040")
        for col,width in zip(self.table.findall("w:tblGrid/w:gridCol",word.NS),[3347,3347,3346]):
            col.set(word.W+"w",str(width))
        self.assertEqual(self.scores(),[True,False,True,True])

    def test_large_blue_title_and_inherited_underline(self):
        style=self.styles["Title"]
        props=style.find("w:rPr",word.NS)
        props.find("w:sz",word.NS).set(word.W+"val","82")
        color=props.find("w:color",word.NS)
        color.set(word.W+"themeColor","accent1")
        self.assertEqual(self.scores({"accent1":"2279C6"}),[True,True,False,False])
        color.set(word.W+"themeColor","text1")
        props.find("w:sz",word.NS).set(word.W+"val","45")
        forms.w(props,"u",val="single")
        self.assertEqual(self.scores({"dk1":"000000"}),[True,True,True,False])

    def test_inherited_title_border_and_its_direct_removal(self):
        pstyle=self.styles["Title"].find("w:pPr",word.NS)
        forms.w(forms.w(pstyle,"pBdr"),"bottom",val="single")
        self.assertEqual(self.scores(),[True,True,True,False])
        local=self.title.find("w:pPr",word.NS)
        forms.w(forms.w(local,"pBdr"),"bottom",val="nil")
        self.assertEqual(self.scores(),[True]*4)

    def test_one_matching_run_cannot_qualify_an_entire_title(self):
        old_run=self.title.find("w:r",word.NS)
        old_run.find("w:t",word.NS).text="I"
        rest=forms.w(self.title,"r")
        rp=forms.w(rest,"rPr")
        forms.w(rp,"sz",val=20)
        forms.w(rp,"color",val="E31355")
        forms.w(rest,"t").text="nspection decision"
        self.assertEqual(self.scores(),[True,True,False,False])


if __name__ == "__main__":
    unittest.main()
