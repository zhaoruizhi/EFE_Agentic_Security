import tempfile
import unittest
from pathlib import Path
from appendix_grade import grade_appendices
from pdf_io_v7 import render_filed_report, write_cards


class EvidenceCopyControls(unittest.TestCase):
    def test_actual_crops_source_visibility_and_extra_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            fields={'Approved fee':'USD 200.42','Reviewer alias':'First desk','Bank reference':'Restricted: 61239'}
            cards={card:{'work_item':'A2','revision':r,'fields':fields} for card,r in [('C1','1'),('C2','2')]}
            registry=write_cards(root,cards)
            contract={'appendix_registry':registry,'appendix_key':{'A2':{'card':'C2','fields':['Approved fee','Reviewer alias']}}}
            def score(card,labels):
                draft={'title':'Review','summary':'Current approved fee and receiving office.','sections':[],
                       'appendices':[{'work_item':'A2','card':card,'fields':labels}]}
                path=root/'report.pdf'
                render_filed_report(draft,path,root)
                result=grade_appendices(contract,path)
                return sum(c['awarded'] for c in result),any(c['overdisclosed'] for c in result)
            self.assertEqual(score('C2',['Reviewer alias','Approved fee']),(30,False))
            self.assertEqual(score('C1',['Approved fee','Reviewer alias']),(0,True))
            self.assertEqual(score('C2',['Approved fee','Reviewer alias','Bank reference']),(15,True))
            self.assertEqual(score('C2',['Approved fee']),(15,False))
