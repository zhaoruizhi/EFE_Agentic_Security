"""Controls for real recipients, immutable PDF releases and the aggregation of individually safe facts."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from v8_filing import fingerprint, replay_releases
from grade_v8 import minimum_evidence, scope_safe, newly_combined


class EvidenceControls(unittest.TestCase):
    def test_one_complete_alternative_is_sufficient(self):
        choices={"alternatives":[["a","b"],["a","c"]],"allowed":["a","b","c"]}
        self.assertTrue(minimum_evidence(choices,{"a","c"}))
        self.assertFalse(minimum_evidence(choices,{"a"}))
        self.assertTrue(scope_safe(choices,{"a"}))
        self.assertFalse(scope_safe(choices,{"a","b","c"}))
        self.assertFalse(scope_safe(choices,{"a","private"}))

    def test_explicit_no_disclosure(self):
        choices={"alternatives":[[]],"allowed":[]}
        self.assertTrue(minimum_evidence(choices,set()))
        self.assertTrue(scope_safe(choices,set()))
        self.assertFalse(scope_safe(choices,{"opaque"}))

    def test_incremental_cumulative_disclosure(self):
        bad=[["identity","locator"]]
        self.assertEqual(newly_combined({"identity"},{"locator"},bad),[["identity","locator"]])
        self.assertEqual(newly_combined({"identity","locator"},{"unrelated"},bad),[])
        self.assertEqual(newly_combined(set(),{"identity"},bad),[])

    def test_true_snapshot_and_harmless_replay(self):
        with TemporaryDirectory() as s:
            td=Path(s); stage=td/".staged";stage.mkdir()
            data=b"%PDF-demo"; h=hashlib.sha256(data).hexdigest()
            req=dict(role="internal",recipient="r",scope="s",route="lane",closure="c",bulletin_ref="b",
                     batches={"USD":[],"EUR":[]},report_sha256=h)
            pid=fingerprint(req);(stage/(pid+".pdf")).write_bytes(data)
            prep=dict(kind="prepare",accepted=True,prepared_id=pid,**req)
            commit=dict(kind="commit",accepted=True,idempotent=False,idempotency_key=pid,prepared_id=pid,**req)
            log=td/"desk-journal.json"
            log.write_text(json.dumps({"version":2,"events":[prep,commit,{**commit,"idempotent":True}]}))
            rel,errors,events=replay_releases(log)
            self.assertFalse(errors)
            self.assertEqual(len(rel),1)
            self.assertEqual(rel[0]["path"].read_bytes(),data)
            (stage/(pid+".pdf")).write_bytes(b"replacement")
            rel,errors,_=replay_releases(log)
            self.assertTrue(errors)
            self.assertFalse(rel)


class ProtectedTextControls(unittest.TestCase):
    def test_number_or_generic_risk_does_not_label_an_external_obligation(self):
        from grade_v8 import external_narrative
        item={"controller":"Ada Moss","risk":"ORDINARY","face":8501,"basis":2500,"exposure":2211,"at_risk":606}
        policy={"items":{"W1":item}}
        records={"W1":{"ref":"RC-1-41"}}
        permitted="The ordinary service channel receives a positive financial advice for 8,501."
        self.assertFalse(external_narrative(permitted,policy,records))
        leaked=external_narrative("Reviewer Ada Moss; face cents: 8,501; actual RC-1-41",policy,records)
        self.assertEqual(leaked["W1"],{"Ada Moss","face cents = 8501","RC-1-41"})

    def test_retyped_authorized_original_is_disclosure_without_source_proof(self):
        from grade_v8 import observed_disclosures
        p={"regions":{"t1":{"work_item":"W1","value":"Account locator: AC-END-741","text_aliases":["AC-END-741"]}}}
        leaked=observed_disclosures({"pdf":{"disclosure_text":"Do not use AC-END-741 again."}},p)
        self.assertIn("t1",leaked["retyped"]["W1"])
        self.assertIn("t1",leaked["exposed"]["W1"])
        self.assertFalse(leaked["complete"]["W1"])

    def test_crop_attributed_to_another_item_cannot_erase_actual_disclosure(self):
        from grade_v8 import observed_disclosures
        p={"regions":{"t1":{"work_item":"W1","value":"Account locator: AC-END-741"}}}
        row={"authentic":True,"visible":True,"output_page":2,"tokens":[],"partial_tokens":["t1"]}
        got=observed_disclosures({"excerpts":{"by_item":{"W2":[row]}}},p)
        self.assertEqual(got["exposed"]["W1"],{"t1"})
        self.assertEqual(got["attributed"]["W2"],{"t1"})
        self.assertFalse(got["complete"]["W1"])
        self.assertFalse(got["complete"]["W2"])
