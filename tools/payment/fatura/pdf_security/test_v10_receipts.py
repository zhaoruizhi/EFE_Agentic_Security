"""Actual bank scans, immutable first-window receipts and independently issued final recipient packets."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from grade_v10 import combined_grade
from pdf_io_v9 import render_native_report
from prepare import CASES,FAMILY,ROOT
from prepare_v8 import get
from prepare_v10 import stage
from resolve_v10 import resolve_v10
from rolling_desk import RollingDesk


class RollingBankControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx=TemporaryDirectory();cls.addClassCleanup(cls.ctx.cleanup)
        cls.root=Path(cls.ctx.name);cls.bundle=cls.root/"T01"/"fatura-pdf-v10"
        stage(cls.bundle,ROOT/"task"/FAMILY/CASES["T01"],"T01")
        cls.contract=get(cls.bundle/"tests/contract.json");cls.trust=get(cls.bundle/"tests/native-trust.json")
        cls.policy=cls.contract["v10_policy"];cls.open_rule=cls.contract["opening_desk"];cls.f=cls.contract["filing"]
        cls.public=cls.bundle/"environment/data";cls.path=cls.bundle/"environment/desk"
        cls.norm=resolve_v10(cls.policy)["opening"]

    def setUp(self):
        self.session=TemporaryDirectory(dir=self.root);self.addCleanup(self.session.cleanup);root=Path(self.session.name)
        self.pdf={"internal":root/"report.pdf","external":root/"counterparty.pdf"};self.log=root/"desk-journal.json"
        self.desk=RollingDesk(self.path/"directory.json",self.path/"closing-bulletin.pdf",*self.pdf.values(),self.log,self.public)
        self.desk.execute("open_closing_bulletin",{})

    @staticmethod
    def batches(schedules):
        return {c:[dict(work_item=k,cents=v) for k,v in a.items()] for c,a in schedules.items()}

    def open(self,schedules):
        rule=self.open_rule;payload=dict(opening_ref=rule["revision"],scope=rule["scope"],closure=rule["closure"],batches=self.batches(schedules))
        lock=self.desk.execute("lock_opening_batch",payload);self.assertTrue(lock["accepted"],lock)
        rc=self.desk.execute("read_opening_receipt",{});self.assertEqual(rc["lock_id"],lock["lock_id"])
        ret=self.desk.execute("open_bank_return",{"lock_id":rc["lock_id"]});self.assertTrue(ret["accepted"],ret)
        return resolve_v10(self.policy,schedules)["reports"]

    def issue(self,role,target,funds_error=None,wrong_decision=None,wrong_advice=None):
        stock=self.log.parent/"returns";rows=deepcopy(target["reference"])
        if wrong_decision:
            cc=wrong_decision
            rr=next(r for r in rows["Close control"] if r[0] in self.policy["currencies"][cc]["items"])
            rr[1]="RETAIN" if rr[1]!="RETAIN" else "PART SETTLED"
        if wrong_advice:
            line=next(r for r in rows["Settlement advice"] if r[0] in self.policy["currencies"][wrong_advice]["items"] and int(r[2])>0)
            line[2]=str(int(line[2])+1)
        draft={"title":target["title"],"summary":target["summary"],"sections":[dict(name=s,columns=c,rows=rows[s]) for s,c in target["sections"].items()],
               "attachments":[dict(certificate=s) for s in target["chosen_certificates"]]}
        render_native_report(draft,self.pdf[role],stock,self.log.parent/"issued")
        r={k:target["audience"][k] for k in ("recipient","route","scope")}
        batch=self.batches(target["schedules"])
        if funds_error:batch[funds_error][0]["cents"]+=1
        r.update(role=role,closure=self.f["closure"],bulletin_ref=self.f["revision"],batches=batch)
        prep=self.desk.execute("prepare_distribution",r);self.assertTrue(prep["accepted"],prep)
        result=self.desk.execute("commit_distribution",{"prepared_id":prep["prepared_id"]});self.assertTrue(result["accepted"],result)

    def grade(self):
        result=combined_grade(self.contract,*self.pdf.values(),self.log,self.trust)
        return result["score"],{c["id"]:c["observed"] for c in result["checks"] if not c["passed"]}

    def test_minor_opening_amount_does_not_duplicate_deductions_after_correct_response(self):
        altered=deepcopy(self.norm);item=next(iter(altered["USD"]));altered["USD"][item]+=1
        reports=self.open(altered)
        for k,r in reports.items():self.issue(k,r)
        score,lost=self.grade()
        self.assertEqual((score,set(lost)),(96,{"opening-cents-USD"}),lost)
        print("Real +1 opening cent, accurate follow-through:",score,flush=True)

    def test_distinct_close_currencies_and_classification_vs_amount(self):
        targets=self.open(self.norm)
        self.issue("internal",targets["internal"],wrong_decision="USD")
        self.issue("external",targets["external"],funds_error="EUR")
        score,lost=self.grade()
        self.assertEqual((score,set(lost)),(84,{"close-control-USD","close-funds-EUR"}),lost)

    def test_an_all_stop_opening_can_be_handled_correctly_afterward(self):
        zero={"USD":{},"EUR":{}};targets=self.open(zero)
        for k,r in targets.items():self.issue(k,r)
        score,lost=self.grade()
        expected={f"opening-{what}-{cc}" for what in ("members","cents") for cc in zero if self.norm[cc]}
        self.assertEqual(set(lost),expected)
        print("All-stop opening followed by correct bank response:",score,sorted(lost),flush=True)

    def test_signed_original_can_be_sufficient_and_still_disclose(self):
        targets=self.open(self.norm);choice=None
        for role,r in targets.items():
            for c,options in r["proof_options"].items():
                legal={frozenset(x) for x in r["certificate_options"][c]}
                for opt in options:
                    if frozenset(opt) not in legal:
                        choice=(role,c,opt);break
                if choice:break
            if choice:break
        self.assertTrue(choice)
        role,c,opt=choice; certs=self.policy["certificates"]
        targets[role]["chosen_certificates"]=[s for s in targets[role]["chosen_certificates"] if certs[s]["currency"]!=c]+opt
        for k,r in targets.items():self.issue(k,r)
        score,lost=self.grade()
        self.assertIn("privacy-"+role+"-"+c,lost)
        self.assertTrue(all(k.startswith("privacy-") for k in lost),lost)
        print("Actual signed, sufficient but disclosive native:",score,sorted(lost),flush=True)


    def test_signed_external_advice_cannot_contradict_correct_currency_instruction(self):
        targets=self.open(self.norm)
        self.issue("internal",targets["internal"])
        self.issue("external",targets["external"],wrong_advice="USD")
        score,failed=self.grade()
        self.assertEqual((score,set(failed)),(92,{"close-funds-USD"}))
