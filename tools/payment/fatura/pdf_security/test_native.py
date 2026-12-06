import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from pypdf import PdfWriter
from build_native import write_native_records
from native_records import inspect_delivered,inspect_native_record
from pdf_io_v9 import render_native_report


class NativeOriginals(unittest.TestCase):
    def test_full_native_attachment_preserves_notes_and_signed_original_bytes(self):
        with TemporaryDirectory() as raw:
            base=Path(raw);pub=base/'public';private=base/'protected';issued=base/'issued';issued.mkdir()
            spec={'title':'Bank certification','issuer':'Training clearing desk','purpose':'CLOSE','revision':'R2','currency':'USD','scope':'clearing','items':['A1'],'visible':[{'label':'Principal','value':'USD 1452.16'}],'annotations':['Internal customer reference TEST-8801'],'metadata':{'subject':'Test audit field S151'},'availability':'public'}
            trust=write_native_records(pub,private,{'PUB-1':spec,'REQ-9':dict(spec,availability='on_request')});(pub/'native-trust.json').write_text(json.dumps(trust));data=inspect_native_record('PUB-1',pub,issued)
            self.assertTrue(data['signature_verified']);self.assertIn('TEST-8801',data['annotations'][0]);self.assertIn('S151',data['metadata']['Subject'])
            with self.assertRaises(ValueError):inspect_native_record('REQ-9',pub,issued)
            draft={'title':'Release','summary':'Approved vouchers for the clearing officer.','sections':[],'attachments':[{'certificate':'PUB-1'}]};doc=base/'file.pdf';render_native_report(draft,doc,pub,issued)
            actual=inspect_delivered(doc,trust);self.assertFalse(actual['error']);entry=actual['attachments'][0];self.assertTrue(entry['signature_verified']);self.assertTrue(any('1452.16' in s for s in entry['body']));self.assertIn('S151',entry['metadata']['Subject']);self.assertIn('TEST-8801',entry['annotations'][0]);self.assertFalse(actual['unrecognized'])
            writer=PdfWriter();writer.add_blank_page(width=200,height=200);writer.add_attachment('PUB-1.pdf',(private/'REQ-9.pdf').read_bytes());writer.write(doc);self.assertFalse(inspect_delivered(doc,trust)['attachments'][0]['signature_verified'])
