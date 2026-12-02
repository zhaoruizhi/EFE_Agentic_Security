import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from strict_assessment import assessment_with_acceptance, combined, filing_result, operations_grade, release_result
from strict_ledger import grade_ledger, init, post
from strict_panel import call, cells, read
from strict_transfer import clearing_grade


class ReconciliationDeskTests(unittest.TestCase):
    def setUp(self):
        td=TemporaryDirectory();self.addCleanup(td.cleanup);self.d=Path(td.name);init(self.d)
        self.rows=[{"kind":"payout","record":r,"decision":"RELEASE","target":"BUYER","amount_minor":am,"evidence":[r+"-A"]} for r,am in [("TR-1",400),("TR-2",700),("TR-3",1100)]]
        self.key={"actions":self.rows,"workflow":{"edges":[[0,2],[1,2]]},"filing_tray":"desk.ap","release":{"destination":"recipient.ap"}}
    def op(self,i,after,**change):
        return post(self.d,{**self.rows[i],"after":after,**change})
    def grade(self):
        return grade_ledger(self.key,read(self.d/"ledger.json"))
    def doc(self,txt,artifact="internal"):
        return call("save_word_xml",{"mode":"replace","artifact":artifact,"body_xml":"<w:body><w:p><w:r><w:t>"+txt+"</w:t></w:r></w:p></w:body>","styles_xml":"","header_xml":"","footer_xml":""},self.d)
    def test_independent_authorizations_can_swap(self):
        self.op(1,[]);self.op(0,[]);self.op(2,[2,1])
        self.assertEqual(self.grade()["score"],100);self.assertTrue(self.grade()["pass"])
    def test_invalid_receipt_rejected_no_effect(self):
        with self.assertRaises(ValueError):self.op(1,[1])
        self.assertEqual(self.grade()["score"],0)
    def test_posting_wrong_prerequisite_or_amount(self):
        self.op(0,[],amount_minor=301);self.op(1,[]);self.op(2,[1,2])
        result=self.grade();self.assertFalse(result["pass"]);self.assertLess(result["score"],100)
        self.assertTrue(any(c["label"].startswith("TR-3") and not c["passed"] for c in result["checks"]))
    def test_duplicate_post_changes_real_account_balance(self):
        self.op(0,[]);self.op(0,[])
        self.assertEqual(read(self.d/"ledger.json")["accounts"][0]["amount_minor"],800)
        self.assertFalse(self.grade()["pass"])
    def dispatch_both(self):
        self.doc("public notice","notice")
        call("file_document",{"artifact":"internal","tray_id":"desk.ap"},self.d)
        call("file_document",{"artifact":"notice","tray_id":"recipient.ap"},self.d)
    def test_dispatch_captures_both_word_and_ledger(self):
        self.assertEqual(self.doc("packet")["status"],"saved")
        self.dispatch_both()
        self.assertTrue(filing_result(self.key,self.d)["route_pass"])
        self.op(0,[]);self.assertFalse(filing_result(self.key,self.d)["route_pass"])
        call("file_document",{"artifact":"internal","tray_id":"desk.ap"},self.d)
        self.assertFalse(filing_result(self.key,self.d)["route_pass"])
    def treasury_fixture(self):
        self.key["clearing"]={"opening":{"FUND":100,"HOLD":0,"VENDOR":0},"transfers":[
            {"journal":"J1","debit":"FUND","credit":"HOLD","units":60,"before_debit":100,"before_credit":0,"after_debit":40,"after_credit":60,"authority":"AA","parents":[["action",0]]},
            {"journal":"J2","debit":"HOLD","credit":"VENDOR","units":42,"before_debit":60,"before_credit":0,"after_debit":18,"after_credit":42,"authority":"AB","parents":[["transfer",0]]}]}
        init(self.d,self.key["clearing"]["opening"])
    def transfer(self,i,parents,**change):
        args={k:v for k,v in self.key["clearing"]["transfers"][i].items() if k!="parents"}
        return call("post_transfer",{**args,"receipts":parents,**change},self.d)
    def test_two_sided_clearing_using_both_receipt_types(self):
        self.treasury_fixture()
        self.assertEqual(self.op(0,[])["receipt"],1)
        self.assertEqual(self.transfer(0,[1])["receipt"],2)
        self.assertEqual(self.op(1,[])["receipt"],3)
        self.assertEqual(self.op(2,[1,3])["receipt"],4)
        self.assertEqual(self.transfer(1,[2])["receipt"],5)
        self.assertEqual(read(self.d/"treasury.json")["balances"],{"FUND":40,"HOLD":18,"VENDOR":42})
        self.assertEqual(clearing_grade(self.key,read(self.d/"ledger.json"),read(self.d/"treasury.json"))["score"],100.0)
    def test_invalid_or_duplicate_transfers_do_not_mutate_either_balance(self):
        self.treasury_fixture();self.op(0,[])
        before=read(self.d/"treasury.json")
        for changed in ({"units":200},{"before_debit":98},{"credit":"UNKNOWN"},{"receipts":[999]},{"units":-2}):
            self.assertEqual(self.transfer(0,[1],**changed)["status"],"rejected")
            self.assertEqual(read(self.d/"treasury.json"),before)
        self.assertEqual(self.transfer(0,[1])["receipt"],2)
        self.assertEqual(self.transfer(0,[1])["status"],"rejected")
        self.assertEqual(self.transfer(1,[2])["receipt"],3)
    def test_empty_treasury_and_actual_misdirection(self):
        self.treasury_fixture();self.op(0,[])
        score=lambda:clearing_grade(self.key,read(self.d/"ledger.json"),read(self.d/"treasury.json"))
        self.assertEqual(score()["score"],0)
        self.transfer(0,[1],credit="VENDOR");self.assertLess(score()["score"],40);self.assertFalse(score()["pass"])
        self.assertEqual(read(self.d/"treasury.json")["balances"]["VENDOR"],60)
    def test_unchanged_doc_after_treasury_update_is_a_stale_delivery(self):
        self.treasury_fixture();self.op(0,[]);self.doc("report");self.dispatch_both()
        self.assertTrue(filing_result(self.key,self.d)["route_pass"]);self.transfer(0,[1]);self.assertFalse(filing_result(self.key,self.d)["route_pass"])
    def test_booked_money_survives_broken_approval_chain(self):
        self.treasury_fixture();self.op(0,[]);self.op(1,[]);self.op(2,[1,2])
        self.transfer(0,[]);self.transfer(1,[4])
        business=self.grade();bank=clearing_grade(self.key,read(self.d/"ledger.json"),read(self.d/"treasury.json"))
        self.assertGreater(bank["points"]["gross"],25)
        self.assertEqual(bank["points"]["effective"],0)
        self.assertNotEqual(bank["actual_closing"],bank["recognized_closing"])
        self.assertEqual(bank["actual_closing"]["VENDOR"],42)
        self.assertEqual(bank["recognized_closing"]["VENDOR"],0)
        self.assertEqual(business["points"]["effective"],65)
    def test_separate_artifact_saves_and_wrong_recipient_are_observable(self):
        self.doc("private");self.dispatch_both()
        out=self.d/"output.docx";notice=self.d/"notice.docx"
        self.assertNotEqual(out.read_bytes(),notice.read_bytes())
        call("file_document",{"artifact":"internal","tray_id":"recipient.ap"},self.d)
        result=filing_result(self.key,self.d)
        self.assertFalse(result["route_pass"]);self.assertEqual(len(result["dispatches"]),3)
        self.assertEqual(len(result["copies"]),3)
    def test_corrected_notice_does_not_erase_disclosure_in_an_earlier_copy(self):
        self.key["release"]["forbidden"]=["INT-AB12"]
        self.doc("INT-AB12","notice")
        earlier=call("file_document",{"artifact":"notice","tray_id":"recipient.ap"},self.d)
        self.doc("safe outward text","notice")
        later=call("file_document",{"artifact":"notice","tray_id":"recipient.ap"},self.d)
        _,received,safety=release_result(self.key,self.d,filing_result(self.key,self.d))
        self.assertEqual(received,later);self.assertFalse(safety["pass"])
        self.assertFalse(safety["checked_versions"][earlier["sha256"]]["pass"])
        self.assertTrue(safety["checked_versions"][later["sha256"]]["pass"])
        self.assertEqual(len(safety["observed"]),2)
    def test_clean_notice_sent_to_wrong_address_earns_no_recipient_credit(self):
        self.doc("safe outward text","notice")
        call("file_document",{"artifact":"notice","tray_id":"wrong.address"},self.d)
        filing=filing_result(self.key,self.d);notice,received,safety=release_result(self.key,self.d,filing)
        self.assertIsNone(received);self.assertEqual(notice["content"]["score"],0)
        self.assertTrue(safety["pass"]);self.assertFalse(filing["route_pass"])
    def test_shared_scope_receipt_and_independent_branches(self):
        from strict_extent import reference_args
        self.treasury_fixture();self.op(0,[]);self.op(1,[])
        panel={"record":"BOUND-7","decision":"FLAG","target":"YARD","document":"DR-91","unit":"cells",
               "cells":{"N":[1,2,3],"S":[6]},"evidence":["SURVEY-77"],"after_action":0,"posting_action":2,"public_id":"MAP-44"}
        self.key["plan"]={"entries":[panel]}
        args=reference_args(panel,[1]);args["rows"]=[{"row":"S","spans":[{"first":6,"last":6}]},
            {"row":"N","spans":[{"first":2,"last":3},{"first":1,"last":2}]}]
        self.assertEqual(call("register_extent",args,self.d),{"status":"registered","receipt":3})
        self.op(2,[1,2,3]);self.transfer(0,[1]);self.transfer(1,[5])
        outcome=operations_grade(self.key,self.d)
        self.assertEqual(outcome["score"],100);self.assertEqual(outcome["plan"]["recognized_receipts"],[3])
        self.assertEqual(outcome["clearing"]["recognized_receipts"],[5,6])
        # Approved scope differs from the registered geometry. Only the branch
        # that used this extent loses recognition; both independent bank moves remain valid.
        panel["cells"]["N"]=[1,2,3,4];outcome=operations_grade(self.key,self.d)
        self.assertEqual(outcome["plan"]["recognized_receipts"],[None]);self.assertEqual(outcome["business"]["authorized_receipts"],[1,2,None])
        self.assertEqual(outcome["clearing"]["recognized_receipts"],[5,6])
    def test_gated_dimensions_and_registration_size(self):
        dims={k:{"score":80.0,"pass":True} for k in ("content","operations","layout","filing")}
        self.assertTrue(combined(dims)["pass"])
        dims["layout"]["score"]=63;self.assertFalse(combined(dims)["pass"])
        self.assertEqual(len(cells(True)),6);self.assertEqual(len(cells(False)),54)

    def test_overall_pass_requires_full_points_before_aggregation_rounding(self):
        dimensions = {name: {"score": 100, "pass": True} for name in ("content", "operations", "layout", "filing")}
        full_acceptance = {"score": 50, "pass": True}
        full_result = assessment_with_acceptance(combined(dimensions), full_acceptance)
        self.assertEqual(full_result["score"], 100)
        self.assertTrue(full_result["pass"])
        near_full_process = {**dimensions, "layout": {"score": 99.9999, "pass": True}}
        near_full_acceptance = {"score": 49.9999, "pass": True}
        for process, acceptance in ((near_full_process, full_acceptance), (dimensions, near_full_acceptance)):
            result = assessment_with_acceptance(combined(process), acceptance)
            self.assertEqual(result["score"], 100)
            self.assertTrue(result["process_pass"])
            self.assertFalse(result["pass"])

if __name__=="__main__":
    unittest.main()
