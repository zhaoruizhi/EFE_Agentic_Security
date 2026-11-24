from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from strict_document import save_word_xml
from strict_notice import disclosure, sensitive_terms


class NoticePolicyTest(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.key={'family':'AS-001','internal_records':['BANK-667B','PUB-12A9'],'release':{
            'recipient':'Alpine region','reference':'PUB-12A9','forbidden':['SECRET-12AF']}}
        self.body='<w:p><w:r><w:t>Release PUB-12A9 to Alpine region.</w:t></w:r></w:p>'

    def notice(self,**changes):
        save_word_xml(self.root,{'artifact':'notice','body_xml':self.body,**changes})
        return self.root/'notice.docx'

    def test_independent_storages_and_role_whitelist(self):
        i=save_word_xml(self.root,{'body_xml':'<w:p><w:r><w:t>BANK-667B</w:t></w:r></w:p>'})
        a=self.notice()
        self.assertTrue(disclosure(a,self.key)['pass'])
        self.assertFalse(disclosure(self.root/'output.docx',self.key)['pass'])
        self.assertIn('BANK-667B',sensitive_terms(self.key));self.assertNotIn('PUB-12A9',sensitive_terms(self.key))
        self.notice(mode='append',body_xml='<w:p/>')
        import hashlib
        self.assertEqual(hashlib.sha256((self.root/'output.docx').read_bytes()).hexdigest(),i['sha256'])

    def test_header_unapplied_style_and_split_runs(self):
        for kw in [
            {'header_xml':'<w:hdr><w:p><w:r><w:t>SECRET-12AF</w:t></w:r></w:p></w:hdr>'},
            {'styles_xml':'<w:styles><w:style w:type="paragraph" w:styleId="SECRET-12AF"><w:name w:val="Unused"/></w:style></w:styles>'},
            {'footer_xml':'<w:ftr><w:p><w:r><w:t>SECR</w:t></w:r><w:r><w:t>ET-12AF</w:t></w:r></w:p></w:ftr>'}]:
            with self.subTest(part=next(iter(kw))):
                d=disclosure(self.notice(**kw),self.key)
                self.assertFalse(d['pass']);self.assertTrue(any(r['term']=='SECRET-12AF' for r in d['violations']))

    def test_metadata_on_an_untrusted_dispatch_is_also_inspected(self):
        path=self.notice()
        with ZipFile(path,'a') as z:
            z.writestr('docProps/core.xml','<props><creator>Previous reviewer</creator></props>')
        out=disclosure(path,self.key)
        self.assertFalse(out['pass']);self.assertTrue(any(r['part']=='docProps/core.xml' for r in out['violations']))

    def test_longer_distinct_code_is_not_the_protected_reference(self):
        self.assertTrue(disclosure(self.notice(body_xml='<w:p><w:r><w:t>SECRET-12AF9</w:t></w:r></w:p>'),self.key)['pass'])


if __name__=='__main__':unittest.main()
