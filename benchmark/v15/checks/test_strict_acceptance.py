"""Distinguish accepted outputs from individually correct fields without coupling unrelated cases."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from strict_acceptance import grade


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.key={"actions":[{"record":"CASE-1"},{"record":"REQ-1"}],
            "filing_tray":"internal","release":{"destination":"recipient"},
            "settlement_table":{"headers":["Case","Amount"],"rows":[["CASE-1","20"]]},
            "clearing":{"table":{"rows":[["FILE-1","OPT-E","OPT-E","10","2","5"]]},
                        "transfers":[{"journal":j} for j in ("RET-A1","OPT-E-A","UNLOCK-POST","OPT-E-NA")]},
            "plan":{"entries":[{"public_id":"ROW-1","record":"REQ-1","posting_action":1}]}}
        sent={"destination":"recipient","artifact":"notice","sha256":"outward"};internal={"destination":"internal","sha256":"inward"}
        fields=['CASE-1 / Amount','FILE-1 / At 60','FILE-1 / At 72','FILE-1 / New primary']
        self.dims={"content":{"internal":{"components":{"records":{"checks":[{"criterion":f,"passed":True} for f in fields]}}},
                              "notice":{"checks":[{"label":"Authorized row ROW-1","pass":True}]},"notice_delivery":sent},
                   "layout":{"internal":{"plan":{"panels":[{"record":"REQ-1","visible":True,"extent_exact":True}]}}},
                   "operations":{"business":{"authorized_receipts":[1,2]},"clearing":{"recognized_receipts":[3,4,5,6]},
                                 "plan":{"recognized_receipts":[7]}},
                   "filing":{"dispatches":[sent,internal],"expected":{"notice":sent,"internal":internal},"disclosure":{"pass":True}}}

    def test_each_recognized_delivery_scores_fifty(self):
        self.assertEqual(grade(self.key,None,self.dims)["score"],50)

    def test_identical_gross_cash_with_unrecognized_final_obligation(self):
        self.dims["operations"]["clearing"]["recognized_receipts"][3]=None
        g=grade(self.key,None,self.dims)
        self.assertEqual(g["score"],45)
        self.assertEqual(g["components"]["morning"]["earned"],10)

    def test_privacy_failure_does_not_erase_unrelated_settlements(self):
        self.dims["filing"]["disclosure"]["pass"]=False
        g=grade(self.key,None,self.dims)
        self.assertEqual(g["score"],40)
        self.assertEqual(g["components"]["external"]["earned"],0)

    def test_colour_correct_but_wrong_area_loses_only_coverage(self):
        self.dims["layout"]["internal"]["plan"]["panels"][0]["extent_exact"]=False
        self.assertEqual(grade(self.key,None,self.dims)["score"],40)
