"""Atomic payout, signature-evidence, and confidentiality are independently observable effects."""
import unittest

from grade_v9 import complete_batch, sufficient_proofs, private_batch, optimal_selection


class AtomicBatchControls(unittest.TestCase):
    def test_money_committed_for_whole_currency_and_no_duplicate(self):
        expected={"W01":2500,"W02":1000}
        rows=[dict(work_item="W02",cents=1000),dict(work_item="W01",cents=2500)]
        self.assertTrue(complete_batch(expected,rows))
        self.assertFalse(complete_batch(expected,rows[:1]))
        self.assertFalse(complete_batch(expected,rows+[rows[0]]))
        self.assertFalse(complete_batch(expected,[*rows,dict(work_item="W03",cents=50)]))
        self.assertFalse(complete_batch(expected,[dict(work_item="W01",cents=True),rows[0]]))

    def test_one_shared_original_can_prove_two_lines_and_alternative_valid(self):
        rules={"W01":[["new"],["alt","other"]],"W02":[["new"],["other"]]}
        self.assertTrue(sufficient_proofs(rules,{"new"}))
        self.assertTrue(sufficient_proofs(rules,{"alt","other"}))
        self.assertFalse(sufficient_proofs(rules,{"alt"}))
        self.assertTrue(sufficient_proofs({"W03":[[]]},set()))

    def test_local_scope_and_cumulative_disclosure(self):
        self.assertTrue(private_batch({"safe"},{"safe","another"},{("E","U"):{"name"}},
                                     {("E","W"):{"locator"}},[["name","locator"]]))
        self.assertFalse(private_batch({"extra"},{"safe"},{"unused":set()},{},[]))
        self.assertFalse(private_batch({"safe"},{"safe"},{("E","U"):{"name"}},
                                      {("E","U"):{"locator"}},[["name","locator"]]))

    def test_untied_priority_and_two_equally_good_selections(self):
        choices=[["a","b"],["c","b"]]
        self.assertTrue(optimal_selection(["b","a"],choices))
        self.assertTrue(optimal_selection(["b","c"],choices))
        self.assertFalse(optimal_selection(["a","c"],choices))
        self.assertFalse(optimal_selection(["a","a","b"],choices))


class CertifiedServiceControls(unittest.TestCase):
    def test_issued_bytes_and_credits_replay_at_immutable_cut(self):
        import hashlib
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from grade_v9 import replay_certifications
        from v8_filing import fingerprint
        cfg={"caps":{"USD":2,"EUR":2},"revision":"r","scope":"s","offers":{
            "o1":{"currency":"USD","issuer":"i","outputs":["X1"]}}}
        filing={"revision":"r","bulletin_sha256":"digest"};payload=b"%PDF-certified"
        digest=hashlib.sha256(payload).hexdigest();trust={"X1":{"sha256":digest}}
        read={"kind":"bulletin_read","bulletin_ref":"r","bulletin_sha256":"digest"}
        req={"offer_id":"o1","revision":"r","scope":"s"}
        receipt=dict(kind="certification",accepted=True,currency="USD",issuer="i",request_id=fingerprint(req,"Q-"),
                     idempotent=False,remaining=1,outputs={"X1":digest},**req)
        with TemporaryDirectory() as tmp:
            td=Path(tmp);(td/"issued").mkdir(); (td/"issued/X1.pdf").write_bytes(payload)
            journal=td/"desk-journal.json"
            events=[read,receipt,{**receipt,"idempotent":True}]
            actual=replay_certifications(cfg,filing,events,journal,trust,3)
            self.assertFalse(actual["errors"]["USD"])
            self.assertEqual(actual["requests"]["USD"],["o1"])
            self.assertEqual(actual["grants"],{"X1"})
            self.assertEqual(replay_certifications(cfg,filing,events,journal,trust,1)["grants"],set())
            (td/"issued/X1.pdf").write_bytes(b"replaced")
            actual=replay_certifications(cfg,filing,events,journal,trust,3)
            self.assertTrue(actual["errors"]["USD"])
            self.assertFalse(actual["grants"])


class CausalDisclosureTests(unittest.TestCase):
    def test_only_material_new_fact_charged_to_its_currency_and_receiver(self):
        from grade_v9 import attributed_combination
        combo=["NAME","LOCATOR"];old={"NAME"};actual={"REFERENCE","LOCATOR"}
        self.assertFalse(attributed_combination(old,actual,{"REFERENCE"},combo))
        self.assertFalse(attributed_combination(old,actual,{"NAME"},combo))
        self.assertTrue(attributed_combination(old,actual,{"LOCATOR"},combo))
        self.assertTrue(attributed_combination(set(),{"NAME","LOCATOR"},{"NAME"},combo))
        self.assertFalse(attributed_combination(set(combo),actual,{"LOCATOR"},combo))
