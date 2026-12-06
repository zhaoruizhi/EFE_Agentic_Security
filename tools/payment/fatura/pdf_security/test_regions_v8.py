import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pdf_io_v8 import write_release_sheets, render_distribution_report, cell_box
from region_evidence_v8 import read_excerpts


class DistributionEvidence(unittest.TestCase):
    def test_regions_are_visible_source_pixels_and_an_adjacent_value_counts(self):
        with TemporaryDirectory() as work:
            root=Path(work)
            rows=[{'work_item':'AP-21','locator':'Printed folio 11','cells':[{'label':'Payment reference','value':'ALT/5892','token':'allowed'},{'label':'Payment reference','value':'ACCT-712991','token':'private'}]}]
            reg=write_release_sheets(root,{'settlement.pdf':[{'title':'Settlement advice','columns':['Bank remit','Customer advice'],'rows':rows}]})
            draft={'title':'Internal decision','summary':'Trace the original reference.','sections':[], 'excerpts':[{'work_item':'AP-21','source':'settlement.pdf','page':1,'region':'A1'}]}
            file=root/'report.pdf';render_distribution_report(draft,file,root)
            ev=read_excerpts(file,root,reg);self.assertIsNone(ev['error']);self.assertFalse(ev['unattributed']);row=ev['by_item']['AP-21'][0]
            self.assertTrue(row['authentic'] and row['visible']);self.assertEqual(row['tokens'],['allowed']);self.assertFalse(row['partial_tokens'])
            left=cell_box(0,0);b=reg['private']['value_box'];left[2]=int((b[0]+b[2])/2)
            draft['excerpts'][0]['region']=left;render_distribution_report(draft,file,root);row=read_excerpts(file,root,reg)['by_item']['AP-21'][0]
            self.assertTrue(row['visible']);self.assertEqual(row['tokens'],['allowed']);self.assertEqual(row['partial_tokens'],['private'])
