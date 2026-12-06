from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from pypdf import PdfReader

from bank_sheets import write_bank_sheets
from native_records import trust_entry


class SignedScans(unittest.TestCase):
    def test_amendment_is_visible_in_the_pixels_and_bound_to_signed_bytes(self):
        from PIL import ImageChops
        import pypdfium2 as pdf
        with TemporaryDirectory() as scratch:
            root=Path(scratch);material={'stage':2,'issuer':'Clearing records desk','currency':'USD','title':'Bank return','pages':[{'title':'Conditional reserve','columns':['Source','Limit cents'],'rows':[['F-12',74295]],'marks':[{'row':1,'column':2,'kind':'void'}]}]}
            registry=write_bank_sheets(root,{'notice':material});p=root/'notice.pdf';data=p.read_bytes();entry=registry['notice.pdf'];self.assertTrue(trust_entry('notice.pdf',data,entry,dict(certificate='notice.pdf',**entry)))
            self.assertNotIn('74295',PdfReader(p).pages[0].extract_text());self.assertTrue(PdfReader(p).pages[0].images)
            with pdf.PdfDocument(data) as doc:
                page=doc[0];bmp=page.render(scale=1.4);marked=bmp.to_pil().convert('RGB');bmp.close();page.close()
            material['pages'][0]['marks']=[];write_bank_sheets(root,{'notice':material})
            self.assertFalse(trust_entry('notice.pdf',p.read_bytes(),entry,dict(certificate='notice.pdf',**entry)))
            with pdf.PdfDocument(p) as doc:
                page=doc[0];bmp=page.render(scale=1.4);clean=bmp.to_pil().convert('RGB');bmp.close();page.close()
            self.assertIsNotNone(ImageChops.difference(marked,clean).getbbox())
