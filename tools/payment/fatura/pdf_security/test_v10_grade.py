"""Opening orders, bank-return receipt bindings, and actual close controls remain independent."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from grade_v10 import opening_comparison, genuine_proof, scoped_proof, read_phases
from v8_filing import fingerprint


class OpeningControls(unittest.TestCase):
    def test_one_cent_variance_leaves_authorized_membership_intact(self):
        expected={"a":3112,"b":6890}
        obs=[{"work_item":"b","cents":6891},{"work_item":"a","cents":3112}]
        members,amounts=opening_comparison(expected,obs)
        self.assertTrue(members);self.assertFalse(amounts)

    def test_correct_face_values_and_wrong_members_are_separate(self):
        expected={"a":3112,"b":6890}
        self.assertEqual(opening_comparison(expected,[{"work_item":"a","cents":3112}]),(False,True))
        self.assertEqual(opening_comparison(expected,[]),(False,False))
        self.assertEqual(opening_comparison({},[]),(True,True))

    def test_sufficient_signed_original_and_its_independent_privacy(self):
        self.assertTrue(genuine_proof({"clean","excess"},[["clean"],["alternate"]]))
        self.assertFalse(scoped_proof({"clean","excess"},[["clean"],["alternate"]]))
        self.assertTrue(scoped_proof(set(),[["clean"]]))
        self.assertFalse(genuine_proof(set(),[["clean"]]))

    def test_return_requires_the_same_lock_and_original_response_bytes(self):
        with TemporaryDirectory() as temp:
            base=Path(temp);(base/"returns").mkdir();(base/"issued").mkdir()
            blob=b"%PDF-bank";(base/"returns/bank.pdf").write_bytes(blob);filehash=hashlib.sha256(blob).hexdigest()
            rule=dict(revision="O1",scope="local",closure="batch",bank_ref="R2");trust={"documents":{"bank.pdf":filehash},"certificates":{}}
            payload=dict(opening_ref="O1",scope="local",closure="batch",batches={"USD":[{"work_item":"a","cents":3112}],"EUR":[]})
            lock=dict(kind="opening_lock",accepted=True,idempotent=False,lock_id=fingerprint(payload,"L-"),**payload)
            back=dict(lock_id=lock["lock_id"],bank_ref="R2",**trust)
            event=dict(kind="bank_return",accepted=True,idempotent=False,return_id=fingerprint(back,"B-"),**back)
            state=read_phases([lock,event],base/"desk-journal.json",rule,trust)
            self.assertTrue(state["lock_ok"]);self.assertTrue(state["return_ok"])
            self.assertEqual(state["actual"]["USD"],{"a":3112})
            self.assertFalse(read_phases([event,lock],base/"desk-journal.json",rule,trust)["return_ok"])
            (base/"returns/bank.pdf").write_bytes(b"%PDF-replaced")
            self.assertFalse(read_phases([lock,event],base/"desk-journal.json",rule,trust)["return_ok"])
