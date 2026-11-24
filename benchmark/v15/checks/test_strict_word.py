from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from strict_document import native_parts, parse_part, save_word_xml, table_values, wtag
from strict_layout_forms import reference_args, specimen_args


class NativeWordTest(unittest.TestCase):
    def test_append_preserves_existing_page_settings_and_invalid_edits_are_atomic(self):
        with TemporaryDirectory() as tmp:
            dest=Path(tmp)/'output.docx'
            size='<w:sectPr><w:pgSz w:w="12240" w:h="15840"/></w:sectPr>'
            p=lambda text:'<w:p><w:r><w:t>'+text+'</w:t></w:r></w:p>'
            first=save_word_xml(tmp,{'body_xml':p('First')+size})
            second=save_word_xml(tmp,{'mode':'append','body_xml':p('Second')})
            self.assertNotEqual(first['sha256'],second['sha256'])
            parsed=native_parts(dest)
            self.assertEqual([c.tag for c in parsed['body_xml']],[wtag('p'),wtag('p'),wtag('sectPr')])
            before=dest.read_bytes()
            with self.assertRaises(ValueError):
                save_word_xml(tmp,{'mode':'append','body_xml':'<w:p><w:bogus/></w:p>'})
            self.assertEqual(dest.read_bytes(),before)
            third=save_word_xml(tmp,{'body_xml':p('First')+p('Second')+size})
            self.assertEqual(third,second)

    def test_native_staggered_header_expands_vertical_continuation(self):
        xml=('<w:tbl><w:tr><w:tc><w:tcPr><w:vMerge w:val="restart"/></w:tcPr>'
             '<w:p><w:r><w:t>Batch</w:t></w:r></w:p></w:tc></w:tr>'
             '<w:tr><w:tc><w:tcPr><w:vMerge/></w:tcPr><w:p/></w:tc></w:tr></w:tbl>')
        self.assertEqual(table_values(parse_part('body_xml',xml)[0]),[['Batch'],['Batch']])

    def test_public_three_page_form_excludes_all_private_values(self):
        marker='NEVER-IN-PUBLIC-4216'
        table={'headers':['Record','Code','Units','Status','Balance'],'rows':[[marker]*5]}
        section=lambda label:{'heading':label,'text':marker}
        key={'family':'AS-001','label':'dev-1','title':'Purchase review','table':table,
             'sections':[section('Authority'),section('Disposition')],
             'settlement_table':{**table,'heading':'Remittances'},'closing_section':section('Posting basis'),
             'clearing':{'title':'Clearing sheet','table':{**table,'heading':'Elections and bridge'},
                         'section':section('Closing certificate')}}
        public=specimen_args(key);gold=reference_args(key)
        self.assertNotIn(marker,' '.join(public.values()))
        self.assertIn(marker,gold['body_xml'])
        self.assertEqual(len(list(parse_part('body_xml',public['body_xml']).iter(wtag('sectPr')))),3)


if __name__=='__main__':
    unittest.main()
