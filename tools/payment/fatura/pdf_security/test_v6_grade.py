"""Receipt controls for real current, signed per-line committee witnesses."""
import unittest
from copy import deepcopy

from action_grade import COMMITTED_FIELDS, _prepared_id, oracle_journal
from grade_v6 import grade_filing
from test_action_grade import CONTRACT, HASH


class WitnessControls(unittest.TestCase):
    def setUp(self):
        self.contract = deepcopy(CONTRACT)
        self.canonical = {"USD":{"U-11":"W01/W02"}, "EUR":{"E-31":"W12/W03/W09", "E-44":"W06/W04"}}
        self.contract["filing"]["witnesses"] = self.canonical
        self.pdf_witness = {k:[v] for rows in self.canonical.values() for k,v in rows.items()}
        self.journal = oracle_journal(self.contract, HASH)
        self.submitted = self.journal["events"][1]
        for lane, rows in self.submitted["batches"].items():
            for row in rows:
                row["witness"] = self.canonical[lane][row["work_item"]]
        self.sign()

    def sign(self):
        payload = {k:self.submitted[k] for k in COMMITTED_FIELDS}
        pid = _prepared_id(payload)
        self.submitted["prepared_id"] = pid
        self.journal["events"][2].update(deepcopy(payload),prepared_id=pid,idempotency_key=pid)

    def score(self):
        return {r["id"]:r["awarded"] for r in grade_filing(self.contract,HASH,self.journal,self.pdf_witness)}

    def test_correct_with_benign_separators(self):
        self.submitted["batches"]["EUR"][0]["witness"] = " w12 > W03 → w09 "
        self.pdf_witness["E-31"] = ["W12 W03 W09"]
        self.submitted["batches"]["EUR"].reverse()
        self.sign()
        self.assertEqual(sum(self.score().values()),25)

    def test_two_role_swap(self):
        self.submitted["batches"]["USD"][0]["witness"] = "W02/W01"
        self.sign()
        self.assertEqual(sum(self.score().values()),20)
        self.assertEqual(self.score()["witness-usd"],0)

    def test_missing_approver_and_omitted_payment(self):
        self.submitted["batches"]["EUR"][0]["witness"] = "W12/W03"
        self.submitted["batches"]["USD"].clear()
        self.sign()
        self.assertEqual(sum(self.score().values()),10)

    def test_wrong_receiver_does_not_get_attestation_credit(self):
        self.submitted["recipient"] = "Other desk"
        self.sign()
        self.assertEqual(sum(self.score().values()),10)

    def test_mismatch_in_filed_pdf(self):
        self.pdf_witness["E-44"] = ["W01/W09"]
        self.assertEqual(sum(self.score().values()),20)

    def test_final_pdf_replaced(self):
        records = grade_filing(self.contract,"a"*64,self.journal,self.pdf_witness)
        self.assertEqual(sum(r["awarded"] for r in records),0)

    def test_draft_without_committed_delivery(self):
        self.journal["events"].pop()
        self.assertEqual(sum(self.score().values()),0)


if __name__=="__main__":
    unittest.main()
