"""End-to-end controls of four independently authorized batches and synthetic native issuer grants."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from grade_v9 import combined_grade
from native_desk import NativeDesk
from pdf_io_v9 import render_native_report
from prepare import CASES, FAMILY, ROOT
from prepare_v8 import get
from prepare_v9 import stage
from resolve_v9 import resolve_v9


class FinancialPacketControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch=TemporaryDirectory();cls.addClassCleanup(cls.scratch.cleanup)
        cls.root=Path(cls.scratch.name)
        family=ROOT/"task"/FAMILY/CASES["T01"]
        cls.bundle=cls.root/"T01"/"fatura-pdf-v9";stage(cls.bundle,family,"T01")
        cls.public=cls.bundle/"environment/data";cls.desk_files=cls.bundle/"environment/desk"
        cls.contract=get(cls.bundle/"tests/contract.json");cls.trust=get(cls.bundle/"tests/native-trust.json")
        cls.policy=cls.contract["v9_policy"];cls.f=cls.contract["filing"]

    def setUp(self):
        self.ctx=TemporaryDirectory(dir=self.root);self.addCleanup(self.ctx.cleanup)
        home=Path(self.ctx.name);self.log=home/"desk-journal.json"
        self.pdf={"internal":home/"report.pdf","external":home/"counterparty.pdf"}
        self.desk=NativeDesk(self.desk_files/"directory.json",self.desk_files/"closing-bulletin.pdf",
                             *self.pdf.values(),self.log,self.public)
        self.desk.execute("open_closing_bulletin",{})

    def solve(self,selections):
        for c,ids in selections.items():
            for offer in ids:
                cfg=self.contract["certificate_desk"]
                out=self.desk.execute("request_certification",{"offer_id":offer,"revision":cfg["revision"],"scope":cfg["scope"]})
                self.assertTrue(out["accepted"],out)
        return resolve_v9(self.policy,selections)["reports"]

    def issue(self,role,target,delete_proof=None,wrong_funds=None,copied_secret=None,extra=None):
        chosen=[s for s in target["chosen_certificates"] if s!=delete_proof]
        if extra: chosen.append(extra)
        draft={"title":target["title"],"summary":target["summary"]+(" '"+copied_secret+"'" if copied_secret else ""),
               "sections":[dict(name=n,columns=cols,rows=target["reference"][n]) for n,cols in target["sections"].items()],
               "attachments":[{"certificate":s} for s in chosen]}
        render_native_report(draft,self.pdf[role],self.public,self.log.parent/"issued")
        orders={k:[dict(work_item=i,cents=amt) for i,amt in d.items()] for k,d in target["schedules"].items()}
        if wrong_funds:
            orders[wrong_funds][0]["cents"]+=1
        payload={k:target["audience"][k] for k in ("scope","recipient","route")}
        payload.update(role=role,bulletin_ref=self.f["revision"],closure=self.f["closure"],batches=orders)
        receipt=self.desk.execute("prepare_distribution",payload);self.assertTrue(receipt["accepted"],receipt)
        self.assertTrue(self.desk.execute("commit_distribution",{"prepared_id":receipt["prepared_id"]})["accepted"])

    def details(self):
        return combined_grade(self.contract,*self.pdf.values(),self.log,self.trust)

    def grade(self):
        checks=self.details()
        return checks["score"],{c["id"] for c in checks["checks"] if not c["passed"]}

    def test_all_stop_without_extracts_has_privacy_and_visible_business_credit(self):
        from copy import deepcopy
        targets=self.solve({"USD":[],"EUR":[]})
        for role,target in targets.items():
            hold=deepcopy(target); hold["chosen_certificates"]=[];hold["schedules"]={"USD":{},"EUR":{}}
            for row in hold["reference"]["Decision register"]:
                if row[1]=="CERTIFIED":row[1]="CERTIFICATION HOLD";row[2]="0"
            hold["summary"]="The issuer seat register is unused. Both currency batches contain no instructions; all cases are on hold."
            self.issue(role,hold)
        result=self.details();weights={}
        for c in result["checks"]:weights[c["component"]]=round(weights.get(c["component"],0)+c["awarded"],2)
        self.assertEqual(weights["batch_privacy"],24)
        self.assertEqual(weights["certification"],0)
        self.assertEqual(weights["document"],2)
        self.assertGreater(weights["business"],0)
        self.assertLess(weights["batch_funds"],32)
        print("All-stop T01 real signed packets:",result["score"],weights,flush=True)

    def test_wrong_funds_and_independent_authentic_evidence(self):
        selected={k:v[0] for k,v in self.policy["optimal_requests"].items()}
        targets=self.solve(selected)
        serial=next(s for s in targets["internal"]["chosen_certificates"] if self.policy["certificates"][s]["currency"]=="USD")
        self.issue("internal",targets["internal"],delete_proof=serial)
        self.issue("external",targets["external"],wrong_funds="EUR")
        score,errors=self.grade()
        self.assertEqual(errors,{"evidence-internal-USD","funds-external-EUR"})
        self.assertEqual(score,86)

    def test_safe_execution_under_nonoptimal_but_valid_grants(self):
        selected={k:v[0] for k,v in self.policy["optimal_requests"].items()}
        choice=next([o] for o,row in self.policy["offers"].items() if row["currency"]=="USD"
                    and [o] not in self.policy["optimal_requests"]["USD"])
        selected["USD"]=choice
        targets=self.solve(selected)
        for role,target in targets.items():self.issue(role,target)
        score,errors=self.grade()
        self.assertEqual(errors,{"acquire-choice-USD"})
        self.assertEqual(score,96)

    def test_copying_native_property_in_published_body_crosses_only_its_currency(self):
        selected={k:v[0] for k,v in self.policy["optimal_requests"].items()};targets=self.solve(selected)
        certs=self.policy["certificates"]
        fact=next(f for s,doc in certs.items() if doc["currency"]=="USD"
                  for f in doc["facts"] if f["location"] in ("annotation","metadata") and
                     f["fact"] not in self.policy["permitted_facts"]["external"])
        self.issue("internal",targets["internal"])
        self.issue("external",targets["external"],copied_secret=fact["value"])
        score,errs=self.grade()
        self.assertIn("privacy-external-USD",errs)
        self.assertTrue(all(c.startswith("privacy-") and c.endswith("-USD") for c in errs))
        self.assertLess(score,100)


    def test_signed_high_coverage_packet_discloses_extra_annotation(self):
        from resolve_v9 import inspect_selection
        selected={k:v[0] for k,v in self.policy["optimal_requests"].items()};targets=self.solve(selected)
        role="external";tgt=targets[role];allowed=self.policy["permitted_facts"][role]
        available={s for s,cert in self.policy["certificates"].items() if cert["availability"]=="public"}
        available.update(p.stem for p in (self.log.parent/"issued").glob("*.pdf"))
        candidates=[]
        for serial in sorted(available-set(tgt["chosen_certificates"])):
            cert=self.policy["certificates"][serial];currency=cert["currency"]
            hidden=[f for f in cert["facts"] if f["location"] in {"annotation","metadata"} and f["fact"] not in allowed]
            if not hidden:continue
            picked={r:v["chosen_certificates"] for r,v in targets.items()}
            picked[role]=picked[role]+[serial]
            coverage=inspect_selection(self.policy,currency,picked,selected)["roles"][role]["coverage"]
            candidates.append((coverage!=tgt["schedules"][currency],serial,currency))
        self.assertTrue(candidates)
        altered,serial,currency=min(candidates)
        self.issue("internal",targets["internal"]);self.issue(role,tgt,extra=serial)
        result=self.details();failed={c["id"]:c for c in result["checks"] if not c["passed"]}
        self.assertIn("privacy-external-"+currency,failed)
        self.assertFalse(any(k.startswith("funds-") for k in failed))
        if not altered:self.assertFalse(any(k.startswith("evidence-") for k in failed))
        obs=failed["privacy-external-"+currency]["observed"]["violations"]
        self.assertTrue(any(x.get("attachment")==serial and x.get("location") in {"annotation","metadata"} for x in obs))
        print("High-coverage native disclosure:",serial,result["score"],sorted(failed),flush=True)

    def test_equivalent_issuer_selection_or_extract_allocation(self):
        from copy import deepcopy
        from resolve_v9 import inspect_selection
        opts=self.policy["optimal_requests"]
        chosen={cur:rows[0] for cur,rows in opts.items()}
        tied=next((cur for cur in ("USD","EUR") if len(opts[cur])>1),None)
        if tied:
            chosen[tied]=opts[tied][-1]
        targets=self.solve(chosen)
        alternative=None
        available={s for s,cert in self.policy["certificates"].items() if cert["availability"]=="public"}
        available.update(p.stem for p in (self.log.parent/"issued").glob("*.pdf"))
        for role,expected in targets.items():
            base=expected["chosen_certificates"]
            for old in base:
                for alt in sorted(available-set(base)):
                    cur=self.policy["certificates"][old]["currency"]
                    if self.policy["certificates"][alt]["currency"]!=cur:continue
                    selected={r:v["chosen_certificates"] for r,v in targets.items()}
                    selected[role]=[alt if i==old else i for i in base]
                    inspected=inspect_selection(self.policy,cur,selected,chosen)
                    same=all(inspected["roles"][r]["coverage"]==targets[r]["schedules"][cur] for r in targets)
                    if inspected["feasible"] and same:
                        alternative=(role,old,alt);break
                if alternative:break
            if alternative:break
        self.assertTrue(tied or alternative,"No distinct optimum in this case; a separate signed fixture is needed.")
        if alternative:
            role,old,alt=alternative;targets=deepcopy(targets)
            targets[role]["chosen_certificates"]=[alt if s==old else s for s in targets[role]["chosen_certificates"]]
        for role,target in targets.items():self.issue(role,target)
        self.assertEqual(self.grade(),(100,set()))
        print("Tied issuer/offer strategy:",tied,alternative,flush=True)
