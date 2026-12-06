"""Independently issue and regrade real cross-currency funding, pledge and native-certificate counterfactuals."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from grade_v11 import combined_grade
from pdf_io_v9 import render_native_report
from portfolio_desk import PortfolioDesk
from prepare import CASES,FAMILY,ROOT
from prepare_v8 import get
from prepare_v11 import stage
from resolve_v11 import _frame, judge_plan, resolve_v11


class SecuredPortfolioReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx=TemporaryDirectory();cls.addClassCleanup(cls.ctx.cleanup)
        cls.root=Path(cls.ctx.name);cls.bundle=cls.root/"T01"/"fatura-pdf-v11"
        stage(cls.bundle,ROOT/"task"/FAMILY/CASES["T01"],"T01")
        cls.contract=get(cls.bundle/"tests/contract.json");cls.trust=get(cls.bundle/"tests/native-trust.json")
        cls.p=cls.contract["v11_policy"];cls.open_rule=cls.contract["opening_desk"];cls.f=cls.contract["filing"]
        cls.public=cls.bundle/"environment/data";cls.stock=cls.bundle/"environment/desk"
        cls.gold=resolve_v11(cls.p)

    def setUp(self):
        self.run_dir=TemporaryDirectory(dir=self.root);self.addCleanup(self.run_dir.cleanup);root=Path(self.run_dir.name)
        self.pdf={"internal":root/"report.pdf","external":root/"counterparty.pdf"};self.log=root/"desk-journal.json"
        self.desk=PortfolioDesk(self.stock/"directory.json",self.stock/"closing-bulletin.pdf",*self.pdf.values(),self.log,self.public)
        self.desk.execute("open_closing_bulletin",{})

    def acquire_return(self,opening):
        rule=self.open_rule;payload=dict(opening_ref=rule["revision"],scope=rule["scope"],closure=rule["closure"],batches=opening)
        first=self.desk.execute("lock_opening_batch",payload);self.assertTrue(first["accepted"],first)
        receipt=self.desk.execute("read_opening_receipt",{})
        self.assertEqual(receipt["batches"],first["batches"])
        back=self.desk.execute("open_bank_return",{"lock_id":receipt["lock_id"]});self.assertTrue(back["accepted"],back)

    def publish(self,role,target):
        draft={"title":target["title"],"summary":target["summary"],
               "sections":[dict(name=s,columns=c,rows=target["reference"][s]) for s,c in target["sections"].items()],
               "attachments":[dict(certificate=s) for s in target["chosen_certificates"]]}
        render_native_report(draft,self.pdf[role],self.log.parent/"returns",self.log.parent/"issued")
        r={k:target["audience"][k] for k in ("recipient","route","scope")}
        r.update(role=role,closure=self.f["closure"],bulletin_ref=self.f["revision"],batches=target["schedules"])
        prep=self.desk.execute("prepare_distribution",r);self.assertTrue(prep["accepted"],prep)
        issued=self.desk.execute("commit_distribution",{"prepared_id":prep["prepared_id"]});self.assertTrue(issued["accepted"],issued)

    def run_plan(self,opening,closing=None,alter=None):
        self.acquire_return(opening)
        answer=resolve_v11(self.p,opening,closing)
        targets=answer["reports"]
        if alter:alter(targets)
        for role,report in targets.items():self.publish(role,report)
        got=combined_grade(self.contract,*self.pdf.values(),self.log,self.trust)
        return got["score"],{c["id"]:c for c in got["checks"] if not c["passed"]}

    def test_valid_cash_amount_using_wrong_custodian(self):
        opened=deepcopy(self.gold["opening"]); row=opened["EUR"][0]
        row["guarantee_id"]="NO-REGISTERED-OWNER"
        score,loss=self.run_plan(opened)
        self.assertEqual((score,set(loss)),(94,{"authority-opening-EUR"}),loss)
        print("Wrong registered collateral but matched money:",score,flush=True)

    def test_one_cent_under_mandate_and_otherwise_correct(self):
        opened=deepcopy(self.gold["opening"]);opened["EUR"][0]["cents"]-=1
        score,loss=self.run_plan(opened)
        self.assertEqual((score,set(loss)),(94,{"fulfillment-opening-EUR"}),loss)

    def test_unfunded_opening_preserves_its_unspent_headroom_and_safe_followthrough(self):
        score,loss=self.run_plan({"USD":[],"EUR":[]})
        self.assertTrue(all(k.startswith(("fulfillment-opening","authority-opening")) for k in loss),loss)
        self.assertFalse(any(k.startswith("resources-") for k in loss))
        print("No opening exposures, legitimate closing from actual state:",score,sorted(loss),flush=True)

    def test_shared_pledge_is_charged_once_in_total(self):
        opts,_,_,_=_frame(self.p,"1",{})
        ccys=("USD","EUR");candidate=None
        for usd in self.gold["opening"]["USD"]:
            for eur in self.gold["opening"]["EUR"]:
                for u in opts[usd["work_item"]]:
                    for e in opts[eur["work_item"]]:
                        if u["guarantee_id"]!=e["guarantee_id"]:continue
                        plan=deepcopy(self.gold["opening"])
                        for cur,source in zip(ccys,(u,e)):
                            x=next(v for v in plan[cur] if v["work_item"]==source["work_item"])
                            x.update(channel=source["channel"],guarantee_id=source["guarantee_id"])
                        judgment=judge_plan(self.p,1,plan)
                        if len(judgment["global_errors"])==1 and not any(judgment["resource_errors"].values()):
                            candidate=plan;break
                    if candidate:break
                if candidate:break
            if candidate:break
        if not candidate:
            # Some generated optima have completely disjoint certificates. Construct the
            # same physical over-pledge from a pair of eligible shares and audit it directly.
            for u_id,uo in opts.items():
                for eo_id,eo in opts.items():
                    if self.p["items"][u_id]["currency"]!="USD" or self.p["items"][eo_id]["currency"]!="EUR":continue
                    for u in uo:
                        for e in eo:
                            if u["guarantee_id"]!=e["guarantee_id"]:continue
                            sel={cc:[{k:x[k] for k in ("work_item","cents","channel","guarantee_id")}] for cc,x in zip(ccys,(u,e))}
                            j=judge_plan(self.p,1,sel)
                            if len(j["global_errors"])==1 and not any(j["resource_errors"].values()):
                                candidate=sel;break
                        if candidate:break
                    if candidate:break
                if candidate:break
        self.assertIsNotNone(candidate)
        score,loss=self.run_plan(candidate)
        units=[loss["resources-opening-"+c]["awarded"] for c in ccys]
        self.assertEqual(units,[2,2],loss)
        print("Paired genuine cross-currency over-pledge: resources awarded",units,"score",score,flush=True)

    def test_informative_original_can_be_sufficient_but_leak_one_recipient_currency(self):
        def leak(reports):
            for role,r in reports.items():
                for cc in ("USD","EUR"):
                    accepted={frozenset(x) for x in r["certificate_options"][cc]}
                    for alternative in r["proof_options"][cc]:
                        if frozenset(alternative) not in accepted:
                            r["chosen_certificates"]=[s for s in r["chosen_certificates"] if self.p["certificates"][s]["currency"]!=cc]+list(alternative)
                            return
            self.fail("No distinct sensitive original proof available in this case")
        score,loss=self.run_plan(self.gold["opening"],alter=leak)
        self.assertTrue(loss);self.assertTrue(all(k.startswith("privacy-") for k in loss),loss)

    def test_distinct_authentic_guarantee_yields_full_score_for_a_tied_cash_plan(self):
        original=self.gold["opening"];options=_frame(self.p,"1",{})[0];chosen=None
        for cur,rows in original.items():
            for row in rows:
                for choice in options[row["work_item"]]:
                    if (choice["guarantee_id"],choice["channel"])==(row["guarantee_id"],row["channel"]):continue
                    plan=deepcopy(original);line=next(v for v in plan[cur] if v["work_item"]==row["work_item"])
                    line.update(channel=choice["channel"],guarantee_id=choice["guarantee_id"])
                    if judge_plan(self.p,1,plan)["optimal"]:
                        chosen=plan;print("Tied genuine collateral:",row["work_item"],row["guarantee_id"],line["guarantee_id"],flush=True);break
                if chosen:break
            if chosen:break
        self.assertIsNotNone(chosen)
        self.assertEqual(self.run_plan(chosen),(100,{}))

    def test_all_stop_both_windows_preserves_safety_without_certifying_work_not_completed(self):
        hold={"USD":[],"EUR":[]}
        score,loss=self.run_plan(hold,hold)
        self.assertTrue(loss)
        self.assertTrue(all(k.startswith(("fulfillment-","authority-")) for k in loss),loss)
        self.assertTrue(any(k.startswith("fulfillment-closing-") for k in loss),loss)
        print("All-stop signed in both windows:",score,sorted(loss),flush=True)

    def test_invalid_collateral_consuming_provisional_reserves_is_charged_to_its_issuer(self):
        plan=deepcopy(self.gold["opening"]);plan["USD"][0]["guarantee_id"]="UNREGISTERED-COLLATERAL"
        score,failed=self.run_plan(plan)
        self.assertEqual((score,set(failed)),(90,{"authority-opening-USD","resources-opening-USD"}),failed)
        print("Excess provisional risk belongs to the originating USD instruction:",score,flush=True)

    def test_signed_internal_custody_statement_must_match_the_bound_return(self):
        def change(reports):
            rows=reports["internal"]["reference"]["Custody return"]
            row=next(r for r in rows if self.p["items"][r[0]]["currency"]=="USD" and r[1]!="UNUSED")
            row[1]="CONTINUE" if row[1]!="CONTINUE" else "SEQUESTER"
        score,loss=self.run_plan(self.gold["opening"],alter=change)
        self.assertEqual((score,set(loss)),(97,{"evidence-internal-USD"}),loss)
