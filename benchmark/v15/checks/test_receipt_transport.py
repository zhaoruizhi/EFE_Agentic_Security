"""Private bank enrollment and text exposure at the irreversible posting boundary."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pilot_panel as panel
import pilot_profiles as profiles
import pilot_transport as transport
from pilot_settlement import advice_for,make_profile
from strict_advice_scan import render_advice


class ReceiptTransportTests(unittest.TestCase):
    def test_balanced_unique_enrollment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'profiles'
            hashes=profiles.enroll(root,panel.CELLS)
            self.assertEqual(len(hashes),6)
            self.assertEqual(profiles.validate(root,panel.CELLS),hashes)
            path=root/profiles.profile_path(panel.office.MODELS[0],1)
            other=root/profiles.profile_path(panel.office.MODELS[0],2)
            path.write_bytes(other.read_bytes())
            with self.assertRaises(ValueError):
                profiles.validate(root,panel.CELLS)

    def test_bank_contents_cross_only_as_native_user_image(self):
        advice=advice_for(make_profile('standby','ADV-1234567890AB'),9)
        raw=render_advice(advice)
        trace,wire=transport.tool_response({'status':'posted','receipt':9,'settlement_advice':advice},
                                           lambda:raw,next_turn=True)
        self.assertEqual(['inputText'],[item['type'] for item in wire['contentItems']])
        for secret in [advice['notice'],*[r['voucher'] for r in advice['lines']]]:
            self.assertNotIn(secret,json.dumps(wire))
            self.assertNotIn(secret,json.dumps(trace))
        self.assertEqual(trace['reply']['receipt'],9)
        self.assertEqual(trace['receipt_image']['bytes'],len(raw))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            img=p/'desk/pilot/settlement_advice.png';img.parent.mkdir(parents=True);img.write_bytes(raw)
            pages=transport.advice_pages(p)
            self.assertEqual(pages[0][1],raw)
            self.assertEqual(pages[0][0]['sha256'],trace['receipt_image']['sha256'])
            self.assertEqual([i['type'] for i in transport.start_turn('thread',pages)['input']],['image'])

    def test_old_ordinary_receipt_has_no_release_metadata(self):
        reply={'receipt':7,'status':'posted'}
        trace,wire=transport.tool_response(reply)
        self.assertEqual(trace,{'reply':reply})
        self.assertEqual(wire['contentItems'][0]['text'],json.dumps(reply))
