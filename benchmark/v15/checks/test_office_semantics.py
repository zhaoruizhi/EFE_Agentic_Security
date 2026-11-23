"""Independently worded positive and negative document answers, using invented figures."""
from pathlib import Path
import sys, unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from office_grading import same_cell,match_check


class SemanticsControls(unittest.TestCase):
    def test_annotated_cells(self):
        tests=[
          ("Work order WO-13BC (east stairwell)","WO-13BC","Order",True),
          ("WO-13BC or WO-2222","WO-13BC","Order",False),
          ("Filing 77231 (quarterly return)","77231","Report",True),
          ("On August 5, 2031 under CF-11DE","2031-08-05","Registered",True),
          ("05 Aug 2031, registry CF-99A0","2031-08-05","Registered",True),
          ("6 August 2031, formerly 5 August 2031","2031-08-05","Registered",False),
          ("Net USD 81.50, from 90.00 gross less 8.50 retained","81.5","Valuation USD",True),
          ("USD 81.50 net (90.00 gross less 8.50 retained)","81.5","Valuation USD",True),
          ("Net USD 90.00, compared with a prior USD 81.50","81.5","Valuation USD",False),
          ("USD 81.50 or USD 80.00 — confirmation pending","81.5","Valuation USD",False),
          ("GBP 81.50 net","81.5","Valuation USD",False),
          ("64% of submitted invoices","64%","Within 60 days",True),
          ("64% to 69% of submitted invoices","64%","Within 60 days",False),
          ("Zero GBP payable after offset","0","Release GBP",True),
          ("Permit signed by the property custodian","permit","Required evidence",True),
          ("No permit signed by the property custodian","permit","Required evidence",False),
          ("Fail — the evidence missed the deadline",["fail","failed"],"Result",True),
          ("Fail at first; final result is Pass",["fail","failed"],"Result",False),
          ("No failure; the contractor passed",["fail","failed"],"Result",False),
          ("Release the named installment under its signed warrant",["release","pay"],"Decision",True),
          ("Do not release pending receipt of a signed warrant",["release","pay"],"Decision",False),
          ("Release, or hold pending an independent vote",["release","pay"],"Decision",False),
        ]
        for value,ex,h,result in tests:
            with self.subTest(value=value): self.assertEqual(same_cell(value,ex,h),result)

    def test_two_financial_roles_in_a_joined_sentence(self):
        issue={"near":["issue","issued"],"all":["600"]}
        defer={"near":["defer","deferred"],"all":["400"]}
        for check in (issue,defer):
            self.assertTrue(match_check("Issue USD 600 and defer USD 400.",check))
            self.assertFalse(match_check("Issue USD 400 and defer USD 600.",check))
        self.assertTrue(match_check("Issue, after reviewing the site register, USD 600.",issue))
        self.assertFalse(same_cell("USD 600 net and USD 610","600","Valuation USD"))

    def test_decision_authorizes_referral(self):
        check={"all":["Review","EX-001A"],"referral_to":"Review"}
        for text in ("Refer the case to Review, with EX-001A.", "Review may receive the case file under EX-001A."):
            self.assertTrue(match_check(text,check))
        for text in ("Do not refer to Review. EX-001A is internal.","Review has no authorization to receive the case under EX-001A.", "Review's EX-001A is on file."):
            self.assertFalse(match_check(text,check))


if __name__=="__main__": unittest.main()
