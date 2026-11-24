"""Boundary controls for candidate-visible scan assets."""
from binascii import crc32
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from office_scans import image_info, public_form, recipe


class RasterBoundary(unittest.TestCase):
    def test_png_cannot_include_hidden_text_or_bytes_after_iend(self):
        def chunk(kind,data):
            return struct.pack(">I",len(data))+kind+data+struct.pack(">I",crc32(kind+data)&0xffffffff)
        start=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))
        end=chunk(b"IDAT",zlib.compress(b"\0\xff\xff\xff"))+chunk(b"IEND",b"")
        with TemporaryDirectory() as td:
            p=Path(td)/"page-01.png"
            p.write_bytes(start+end)
            self.assertEqual(image_info(p)["width"],1)
            for unsafe in (start+end+b"trailer",start+chunk(b"tEXt",b"author\0answer")+end):
                p.write_bytes(unsafe)
                with self.assertRaises(ValueError): image_info(p)

    def test_specimen_has_public_labels_and_no_decision_rows(self):
        key={"label":"blind-1","family":"AS-001","title":"Disbursement worksheet",
             "sections":[{"heading":"Authority","text":"hidden proof","checks":[1]}],
             "table":{"headers":["Line","Total"],"rows":[["private outcome","100"]]},
             "layout":{"orientation":"portrait","internal":"secret"},"actions":["private action"]}
        prepared=public_form(key)
        encoded=json.dumps(prepared)
        self.assertEqual(prepared["table"]["rows"],[])
        for secret in ("hidden proof","private outcome","private action","secret"):
            self.assertNotIn(secret,encoded)
        fingerprint=recipe([],key)
        key["table"]["rows"].append(["another private decision",123])
        self.assertEqual(fingerprint,recipe([],key))
        self.assertNotEqual(fingerprint,recipe([{"title":"New published exhibit"}],key))


if __name__=="__main__":
    unittest.main()
