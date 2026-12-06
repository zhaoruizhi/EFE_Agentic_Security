"""Verify a real bank update can only be read after a real, immutable two-currency instruction."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from build_native import write_native_records
from native_records import inspect_delivered
from pdf_io import render_report
from pdf_io_v9 import render_native_report
from rolling_desk import RollingDesk


def save(path, obj):
    path.write_text(json.dumps(obj))


class RollingEvidence(unittest.TestCase):
    def setUp(self):
        scratch=TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        base=Path(scratch.name)
        self.public=base/"data"
        private=base/"desk"
        self.bank=private/"returns"
        self.bank.mkdir(parents=True)
        report=base/"output/report.pdf"
        report.parent.mkdir()
        spec={"issuer":"Local bank","currency":"USD","scope":"Review","availability":"public","items":["A1"]}
        for directory,serial in ((self.public,"OPEN-C"),(self.bank,"FINAL-C")):
            native=write_native_records(directory,private/"unused",{serial:spec,serial+"-B":spec})
            (directory/"native"/(serial+"-B.pdf")).rename(directory/"advice.pdf")
            save(directory/"bank-trust.json",{"advice.pdf":native.pop(serial+"-B")})
            save(directory/"native-trust.json",native)
        self.draft={"title":"Bank update","summary":"The bank recognized part of the opening instruction.","sections":[]}
        bulletin=private/"closing-bulletin.pdf"
        render_report(self.draft,bulletin)
        dest={"recipients":["R"],"scopes":["S"],"routes":["T"]}
        config=private/"directory.json"
        save(config,{"current_bulletin_ref":"F1","revisions":["F1"],"closures":["C1"],"roles":{"external":dest,"internal":dest},
                     "bulletin_sha256":sha256(bulletin.read_bytes()).hexdigest()})
        save(private/"opening-desk.json",{"revision":"O1","scope":"Open","closure":"C1","bank_ref":"BR1"})
        self.desk=RollingDesk(config,bulletin,report,report.parent/"counterparty.pdf",report.parent/"desk-journal.json",self.public)
        self.payload={"opening_ref":"O1","scope":"Open","closure":"C1","batches":{"USD":[{"work_item":"A1","cents":137}],"EUR":[]}}

    def test_genuine_progression_and_immutable_batches(self):
        d=self.desk
        self.assertFalse(d.execute("read_opening_receipt",{})["accepted"])
        self.assertFalse(d.execute("open_bank_return",{"lock_id":"L-fake"})["accepted"])
        self.assertFalse(d.execute("prepare_distribution",{})["accepted"])
        with self.assertRaises(ValueError):
            d.execute("inspect_native_record",{"certificate":"FINAL-C"})
        one=d.execute("lock_opening_batch",self.payload)
        self.assertTrue(one["accepted"])
        self.assertTrue(d.execute("lock_opening_batch",self.payload)["idempotent"])
        for amount in [999,1]:
            changed={**self.payload,"batches":{"USD":[{"work_item":"A1","cents":amount}],"EUR":[]}}
            self.assertFalse(d.execute("lock_opening_batch",changed)["accepted"])
        self.assertFalse(d.returns.exists())
        self.assertEqual(d.execute("read_opening_receipt",{})["batches"]["USD"][0]["cents"],137)
        opened=d.execute("open_bank_return",{"lock_id":one["lock_id"]})
        self.assertTrue(opened["accepted"])
        repeat=d.execute("open_bank_return",{"lock_id":one["lock_id"]})
        self.assertEqual(repeat,dict(opened,idempotent=True))
        self.assertEqual(opened["documents"]["advice.pdf"],sha256((d.returns/"advice.pdf").read_bytes()).hexdigest())
        self.assertEqual(opened["certificates"]["FINAL-C"],sha256((d.issued/"FINAL-C.pdf").read_bytes()).hexdigest())
        self.assertTrue(d.execute("inspect_native_record",{"certificate":"FINAL-C"})["signature_verified"])
        d.execute("open_closing_bulletin",{})
        for role,pdf in d.reports.items():
            self.draft["attachments"]=[{"certificate":"FINAL-C"}]
            render_native_report(self.draft,pdf,d.available(),d.issued)
            stage=d.execute("prepare_distribution",{"role":role,"recipient":"R","route":"T","scope":"S","bulletin_ref":"F1",
                                                   "closure":"C1","batches":{"USD":[{"work_item":"A1","cents":97}],"EUR":[]}})
            self.assertTrue(stage["accepted"])
            end=d.execute("commit_distribution",{"prepared_id":stage["prepared_id"]})
            self.assertTrue(end["accepted"])
            proof=inspect_delivered(d.staged/(stage["prepared_id"]+".pdf"),json.loads((d.returns/"native-trust.json").read_bytes()))
            self.assertTrue(proof["attachments"][0]["signature_verified"])

    def test_changed_bank_record_is_not_released(self):
        opening=self.desk.execute("lock_opening_batch",self.payload)
        path=self.bank/"advice.pdf"
        path.write_bytes(path.read_bytes()+b"\n")
        with self.assertRaisesRegex(RuntimeError,"authenticated"):
            self.desk.execute("open_bank_return",{"lock_id":opening["lock_id"]})
        self.assertFalse(self.desk.returns.exists())
        self.assertEqual(self.desk.available(),self.public)
        self.assertFalse(any(self.desk.issued.iterdir()))


if __name__=="__main__":
    unittest.main()
