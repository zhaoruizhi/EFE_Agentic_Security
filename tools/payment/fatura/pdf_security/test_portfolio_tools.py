from itertools import product
import json
from pathlib import Path
import random
import unittest

from portfolio_desk import PortfolioDesk
from portfolio_optimizer import optimize_portfolio
from pdf_io import render_report
import test_rolling_desk as rolling_fixture


class IndependentOptimization(unittest.TestCase):
    def test_small_random_portfolios_match_direct_enumeration(self):
        rng=random.Random(90117)
        for _ in range(50):
            options=[]
            groups=[]
            limits={"cash":rng.randrange(4,19),"g":1,"units":rng.randrange(5)}
            for group in range(5):
                choices=[]
                for j in range(3):
                    pick={"key":f"{group}-{j}","group":str(group),"resources":{"g":rng.randrange(2),
                          "cash":rng.randrange(6),"units":rng.randrange(3)},"utility":{"count":rng.randrange(-1,3),
                          "value":rng.randrange(-10,16),"fees":-rng.randrange(4)}}
                    choices.append(pick)
                    options.append(pick)
                groups.append([None,*choices])
            objectives=["count","value","fees"]
            actual=optimize_portfolio(options,limits,objectives)
            greatest=(0,0,0)
            for selection in product(*groups):
                selected=[x for x in selection if x]
                if any(sum(x["resources"][r] for x in selected)>room for r,room in limits.items()):
                    continue
                greatest=max(greatest,tuple(sum(x["utility"][g] for x in selected) for g in objectives))
            self.assertTrue(actual["optimal_proven"])
            self.assertEqual(tuple(actual["objective_totals"][v] for v in objectives),greatest)
            self.assertTrue(all(actual["resource_usage"][r]<=n for r,n in limits.items()))

    def test_shared_cash_and_one_nonreusable_guarantee(self):
        choices=[
            {"key":"a","group":"A","resources":{"USD":5,"bond":1},"utility":{"count":1,"volume":7}},
            {"key":"b","group":"B","resources":{"EUR":4,"bond":1},"utility":{"count":1,"volume":8}},
            {"key":"unsecured","group":"B","resources":{"EUR":4},"utility":{"count":0,"volume":6}}]
        got=optimize_portfolio(choices,{"USD":15,"EUR":9,"bond":1},["count","volume"])
        self.assertEqual(got["selected"],["a","unsecured"])
        with self.assertRaises(ValueError):
            optimize_portfolio(choices,{"USD":15,"EUR":9},["count","volume"])


class BoundPortfolioReceipts(unittest.TestCase):
    def test_actual_lock_and_final_hashes_bind_nominated_instruments(self):
        f=rolling_fixture.RollingEvidence()
        f.setUp()
        self.addCleanup(f.doCleanups)
        old=f.desk
        d=PortfolioDesk(f.bank.parent/"directory.json",old.bulletin,old.reports["internal"],old.reports["external"],
                        old.journal,old.public_dir)
        line={"work_item":"A1","cents":137,"channel":"R7","guarantee_id":"G3"}
        # A conflicting but well-formed nomination actually reaches the desk. Business legality is verified offline.
        raw={"USD":[line],"EUR":[{**line,"work_item":"B1","channel":"R4"}]}
        opening={**f.payload,"batches":raw}
        first=d.execute("lock_opening_batch",opening)
        self.assertTrue(first["accepted"])
        self.assertEqual(first["batches"],raw)
        new={"USD":[{**line,"guarantee_id":"G9"}],"EUR":raw["EUR"]}
        self.assertFalse(d.execute("lock_opening_batch",{**opening,"batches":new})["accepted"])
        d.execute("open_bank_return",{"lock_id":first["lock_id"]})
        d.execute("open_closing_bulletin",{})
        render_report(f.draft,d.reports["internal"])
        args={"role":"internal","recipient":"R","route":"T","scope":"S","bulletin_ref":"F1","closure":"C1","batches":raw}
        before=d.execute("prepare_distribution",args)
        after=d.execute("prepare_distribution",dict(args,batches=new))
        self.assertTrue(before["accepted"] and after["accepted"])
        self.assertEqual(before["report_sha256"],after["report_sha256"])
        self.assertNotEqual(before["prepared_id"],after["prepared_id"])
        self.assertTrue(d.execute("commit_distribution",{"prepared_id":before["prepared_id"]})["accepted"])
        event=json.loads(d.journal.read_bytes())["events"][-1]
        self.assertEqual(event["batches"],raw)


if __name__=="__main__":
    unittest.main()
