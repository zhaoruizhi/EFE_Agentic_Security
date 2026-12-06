"""Exercise actual signed certification seats and their irreversible deadline."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from build_native import write_native_records
from native_desk import NativeDesk
from pdf_io import render_report


class SignedIssuance(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        home = Path(scratch.name)
        self.pub = home / "data"
        self.service = home / "desk"
        out = home / "output"
        self.service.mkdir()
        out.mkdir()
        self.cert = {"issuer": "Fixture register", "currency": "USD", "scope": "Evidence",
                     "availability": "on_request", "title": "Current assurance", "items": ["A-1"]}
        names = ("C1", "C2", "C3")
        trust = write_native_records(self.pub, self.service / "certificates", {n: self.cert for n in names})
        self.save(self.pub / "native-trust.json", trust)
        stock = {n: {"currency": "USD", "issuer": self.cert["issuer"], "outputs": [n]} for n in names}
        self.save(self.service / "certificate-desk.json",
                  {"offers": stock, "caps": {"USD": 2, "EUR": 0}, "scope": "Evidence", "revision": "R"})
        draft = {"title": "Internal close", "summary": "A-1 remains on hold.", "sections": []}
        bulletin = self.service / "closing-bulletin.pdf"
        report = out / "report.pdf"
        render_report(draft, bulletin)
        render_report(draft, report)
        dest = {"recipients": ["Desk"], "routes": ["local"], "scopes": ["settlement"]}
        config = self.service / "directory.json"
        self.save(config, {"roles": {"internal": dest, "external": dest}, "closures": ["C"], "revisions": ["R"],
                           "current_bulletin_ref": "R", "bulletin_sha256": sha256(bulletin.read_bytes()).hexdigest()})
        self.desk = NativeDesk(config, bulletin, report, out / "counterparty.pdf", out / "desk-journal.json", self.pub)

    @staticmethod
    def save(path, obj):
        path.write_text(json.dumps(obj))

    def issue(self, serial):
        return self.desk.execute("request_certification", {"offer_id": serial, "revision": "R", "scope": "Evidence"})

    def test_deadline_replay_and_native_bytes(self):
        self.assertFalse(self.issue("C1")["accepted"])
        with self.assertRaises(ValueError):
            self.desk.execute("inspect_native_record", {"certificate": "C1"})
        self.desk.execute("open_closing_bulletin", {})
        prepared = self.desk.execute("prepare_distribution", {"role": "internal", "recipient": "Desk", "route": "local",
                                     "scope": "settlement", "closure": "C", "bulletin_ref": "R",
                                     "batches": {"EUR": [], "USD": []}})
        self.assertTrue(prepared["accepted"])
        issued = self.issue("C1")
        self.assertEqual((issued["accepted"], issued["remaining"]), (True, 1))
        opened = self.desk.execute("inspect_native_record", {"certificate": "C1"})
        self.assertTrue(opened["signature_verified"])
        self.assertEqual(issued["outputs"]["C1"], opened["sha256"])
        self.assertTrue(self.desk.execute("commit_distribution", {"prepared_id": prepared["prepared_id"]})["accepted"])
        replay = self.issue("C1")
        self.assertEqual((replay["idempotent"], replay["outputs"], replay["remaining"]), (True, issued["outputs"], 1))
        self.assertFalse(self.issue("C2")["accepted"])
        self.assertFalse((self.desk.issued / "C2.pdf").exists())

    def test_mismatched_stock_and_currency_seats(self):
        self.desk.execute("open_closing_bulletin", {})
        source = self.service / "certificates/C3.pdf"
        source.write_bytes(source.read_bytes() + b"\n")
        with self.assertRaisesRegex(RuntimeError, "attestation"):
            self.issue("C3")
        self.assertFalse((self.desk.issued / "C3.pdf").exists())
        self.assertEqual(self.issue("C2")["remaining"], 1)
        self.assertEqual(self.issue("C1")["remaining"], 0)
        denied = self.issue("C3")
        self.assertFalse(denied["accepted"])
        self.assertIn("seats", denied["reason"])


if __name__ == "__main__":
    unittest.main()
