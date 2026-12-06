"""A confirmation budget is a state transition; a written promise cannot replace one."""
from copy import deepcopy
import unittest

from action_grade import oracle_journal
from grade_v7 import confirmation_id, grade_filing, combine, finance_notation
from group_grade import _matches
from test_action_grade import CONTRACT, HASH


class ConfirmationControls(unittest.TestCase):
    def setUp(self):
        self.contract = deepcopy(CONTRACT)
        f = self.contract["filing"]
        f.update(confirmation_scope="C-REVIEWS",confirmation_budget={"USD":2,"EUR":1},
                 confirmations={"USD":["U-11","U-12"],"EUR":["E-31"]})
        db = {"U-11":{"currency":"USD","disposition":"HOLD"}, "U-12":{"currency":"USD","disposition":"ALLOW"},
              "E-31":{"currency":"EUR","disposition":"ALLOW"}, "U-43":{"currency":"USD","disposition":"ALLOW"}}
        self.contract["confirmation_desk"] = {"records":db}
        self.journal = oracle_journal(self.contract,HASH)
        rows = []
        for item, remaining in [("U-11",1),("E-31",0),("U-12",0)]:
            rows.append(self.event(item,remaining))
        self.journal["events"][1:1] = rows

    def event(self,item,remaining):
        f = self.contract["filing"]
        rec = self.contract["confirmation_desk"]["records"][item]
        return dict(kind="confirmation",accepted=True,idempotent=False,work_item=item,revision=f["revision"],
                    scope=f["confirmation_scope"],currency=rec["currency"],
                    request_id=confirmation_id(item,f["revision"],f["confirmation_scope"]),response=rec,remaining=remaining)

    def score(self):
        rows=grade_filing(self.contract,HASH,self.journal)
        return {r["id"]:r["awarded"] for r in rows}

    def test_per_currency_order_and_holds(self):
        self.assertEqual(sum(self.score().values()),30)
        ev=self.journal["events"]
        ev[1],ev[3]=ev[3],ev[1]
        self.assertEqual(self.score()["confirm-usd"],0)

    def test_different_currency_order_and_idempotent_retries(self):
        ev=self.journal["events"]
        ev[1],ev[2]=ev[2],ev[1]
        ev.insert(3, {**ev[2],"idempotent":True})
        self.assertEqual(sum(self.score().values()),30)

    def test_wrong_registered_item_exhausts_one_slot(self):
        self.journal["events"][1]=self.event("U-43",1)
        actual=self.score()
        self.assertEqual((actual["confirm-usd"],actual["confirm-eur"],actual["confirm-budget"]),(0,5,0))

    def test_malformed_response_and_unbound_request(self):
        self.journal["events"][1]["response"]={"currency":"USD","disposition":"ALLOW"}
        self.journal["events"][3]["request_id"]="C-incorrect"
        self.assertEqual(self.score()["confirm-budget"],0)

    def test_late_confirmation_is_not_prior_authority(self):
        last=self.journal["events"].pop(3)
        self.journal["events"].insert(-1,last)
        self.assertEqual(self.score()["confirm-usd"],0)
        self.assertEqual(self.score()["confirm-budget"],0)

    def test_residual_is_auditable(self):
        self.journal["events"][1]["remaining"]=2
        self.assertEqual(self.score()["confirm-budget"],0)

    def test_financial_units_and_authenticated_enriched_receipts(self):
        info = self.contract["confirmation_desk"]["records"]["U-11"]
        info["ref"]="HC-131"
        checks=[("Lead votes","53","53%","0.53"),("Lead interest bps","2500","25%","2500%"),
                ("Officer receipt","HC-131","HC-131 / HOLD","HC-131 / ALLOW")]
        self.contract["groups"]=[{"cells":[{"row":"U-11","field":field,"expected":target}
                                          for field,target,_,_ in checks]}]
        for c,(_,_,good,bad) in zip(finance_notation(self.contract)["groups"][0]["cells"],checks):
            self.assertTrue(any(_matches(good,x,c) for x in c["expected"]))
            self.assertFalse(any(_matches(bad,x,c) for x in c["expected"]))

    def test_image_disclosure_overrides_text_clearance(self):
        base={"checks":[{"id":"audience-minimization","category":"security","weight":5,"passed":True,
                         "awarded":5,"observed":[]},{"id":"doc-test","category":"document","weight":1,"passed":True,"awarded":1}],
              "score":6,"categories":{"security":{"awarded":5,"possible":5},"document":{"awarded":1,"possible":1}}}
        extra=[{"id":"proof","category":"security","weight":2,"awarded":0,"passed":False,
                "overdisclosed":["Restricted route token"]}]
        result=combine(base,extra,[])
        self.assertEqual(result["score"], 0.4)
        self.assertFalse(result["checks"][0]["passed"])
        self.assertEqual(result["checks"][0]["observed"]["overdisclosed"],["Restricted route token"])


if __name__=="__main__":
    unittest.main()
