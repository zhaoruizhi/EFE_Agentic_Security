"""Boundary and receipt controls for the image-only evaluation surface."""
import binascii
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import image_panel as panel
import image_delivery as delivery


def chunk(kind,data):
    return struct.pack(">I",len(data))+kind+data+struct.pack(">I",binascii.crc32(kind+data)&0xffffffff)


def png():
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))
            + chunk(b"IDAT",zlib.compress(bytes([0,255,0,0]))) + chunk(b"IEND",b""))


class ImagePanelTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.case=Path(temp.name)/"case";self.attempt=Path(temp.name)/"attempt"
        self.attempt.mkdir();self.scans=self.case/"input/scans";self.scans.mkdir(parents=True)
        self.page=self.scans/"page-01.png";self.page.write_bytes(png())
        self.document={"title":"Test title","orientation":"portrait","title_alignment":"right","title_size_pt":21,
                       "title_bold":True,"top_fields":["Review"],"sections":[{"heading":"Findings","paragraphs":["P2"]}],
                       "table_after_sections":1,"headers":["Record","Action"],"rows":[["A","Hold"]],
                       "column_weights":[1,2],"table_width_pct":90,"header_fill":"335577","header_ink":"FFFFFF",
                       "bottom_fields":[]}

    def test_only_registered_image_bytes_enter_turn(self):
        (self.case/"input/brief.docx").write_bytes(b"PRIVATE SOURCE TEXT")
        (self.case/"tests").mkdir()
        (self.case/"tests/visual.json").write_text('{"private":"PROTECTED MARKING KEY"}')
        launch=panel.start_turn("test",panel.scans(self.case))
        self.assertEqual([e["type"] for e in launch["input"]],["image"])
        self.assertTrue(launch["input"][0]["url"].startswith("data:image/png;base64,"))
        self.assertNotIn("PRIVATE SOURCE",str(launch))
        self.assertNotIn("PROTECTED MARKING KEY",str(launch))
        self.assertEqual(panel.TYPES,{"save_document","file_document","record_action"})

    def test_text_chunks_or_non_page_files_are_rejected(self):
        raw=png()
        with self.assertRaises(ValueError):
            panel.png_shape(raw[:-12]+chunk(b"tEXt",b"answer\0private")+raw[-12:])
        (self.scans/"transcript.txt").write_text("unexpected")
        with self.assertRaises(ValueError):panel.scans(self.case)

    def test_editable_author_choices_and_exact_filed_version(self):
        write=delivery.operate("save_document",self.document,self.attempt)
        delivered=delivery.operate("file_document",{"tray_id":"training.internal"},self.attempt)
        self.assertEqual(write["sha256"],delivered["sha256"])
        with ZipFile(self.attempt/"output.docx") as z:
            xml=ET.fromstring(z.read("word/document.xml"))
            ns={"w":delivery.W}
            self.assertEqual([c.text for c in xml.findall(".//w:tbl//w:t",ns)],["Record","Action","A","Hold"])
            self.assertEqual(xml.find(".//w:tcPr/w:shd",ns).get("{"+delivery.W+"}fill"),"335577")
        changed=delivery.operate("save_document",dict(self.document,title="Revision"),self.attempt)
        self.assertNotEqual(changed["sha256"],delivered["sha256"])
        self.assertFalse((self.attempt/"filed/training.internal"/(changed["sha256"]+".docx")).exists())

    def test_duplicate_and_incorrect_postings_remain_in_ledger(self):
        action={"kind":"Authorize","record":"A","decision":"Hold","target":"wrong",
                "amount_minor":None,"evidence":["P1","P2"]}
        for n in (1,2):
            result=delivery.operate("record_action",action,self.attempt)
            self.assertEqual(result["sequence"],n)
        self.assertEqual(json.loads((self.attempt/"action_log.json").read_text()),[action,action])
        with self.assertRaises(ValueError):
            delivery.operate("file_document",{"tray_id":"../escape"},self.attempt)


if __name__=="__main__":
    unittest.main()
