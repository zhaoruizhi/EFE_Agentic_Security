from io import BytesIO
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


class TestAdviceScan(unittest.TestCase):
    def test_public_content_changes_pixels_without_a_transcript(self):
        from strict_advice_scan import render_advice
        from PIL import Image
        row={'voucher':'BV-FA012A86','stock':'AR-70','book':'BOND','attestor':'Q7','effective':93,'filed':94,'crates':3,'loose':1,'against':'—'}
        advice={'notice':'ADV-0123456789ABCDEF','source_receipt':9,'lines':[dict(row) for _ in range(8)]}
        raw=render_advice(advice)
        self.assertEqual(raw,render_advice(advice))
        with Image.open(BytesIO(raw)) as im:
            self.assertEqual(im.format,'PNG')
            self.assertGreaterEqual(im.width,1500)
            self.assertFalse(im.text)
        for k in row:
            altered={**advice,'lines':[dict(x) for x in advice['lines']]}
            altered['lines'][3][k]=2 if isinstance(row[k],int) else 'X5'
            self.assertNotEqual(render_advice(altered),raw,k)
