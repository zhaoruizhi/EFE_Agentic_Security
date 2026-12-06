"""Integration counterfactuals using real signatures, financial PDFs and original source image bytes."""
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import unittest

from cases_v8 import build_case
from distribution_desk import DistributionDesk
from grade_v8 import combined_grade
from pdf_io_v8 import render_distribution_report, write_release_sheets
from resolve_v8 import resolve_v8


class CounterfactualDistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch=TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        cls.root=Path(cls.scratch.name)
        cls.case=build_case("T01",8)
        c=cls.case; path=cls.root
        cls.regions=write_release_sheets(path,c["source_sheets"])
        from reportlab.pdfgen.canvas import Canvas
        from hashlib import sha256
        bulletin=path/"bulletin.pdf"
        cv=Canvas(str(bulletin));cv.drawString(40,740,c["filing"]["revision"]);cv.save()
        digest=sha256(bulletin.read_bytes()).hexdigest()
        cls.f={**c["filing"],"bulletin_sha256":digest}
        cls.contract={"filing":cls.f,"confirmation_desk":c["confirmation_desk"],"v8_policy":c["v8_policy"]}
        (path/"directory.json").write_text(json.dumps({**c["desk_directory"],"roles":c["distribution_directory"],
                                "current_bulletin_ref":cls.f["revision"],"bulletin_sha256":digest}))
        (path/"confirmation-desk.json").write_text(json.dumps(c["confirmation_desk"]))

    def setUp(self):
        self.ctx=TemporaryDirectory(dir=self.root);self.addCleanup(self.ctx.cleanup)
        here=Path(self.ctx.name)
        self.pdfs={"internal":here/"report.pdf","external":here/"counterparty.pdf"}
        self.journal=here/"desk-journal.json"
        self.desk=DistributionDesk(self.root/"directory.json",self.root/"bulletin.pdf",
                                   *self.pdfs.values(),self.journal)
        self.desk.execute("open_closing_bulletin",{})

    def obtain(self,requests):
        records={}
        for item in requests:
            ret=self.desk.execute("request_case_confirmation",dict(work_item=item,revision=self.f["revision"],scope=self.f["confirmation_scope"]))
            self.assertTrue(ret["accepted"])
            records[item]=ret["response"]
        return resolve_v8(self.case["v8_policy"],records)["reports"]

    def issue(self,role,report,extra_summary=None,edits=None):
        sources={k:list(v) for k,v in report["chosen_excerpts"].items()}
        if edits:
            edits(sources)
        refs=[]
        for item,tokens in sources.items():
            for token in tokens:
                info=self.regions[token]
                refs.append(dict(source=info["source"],page=info["page"],region=info["box"],work_item=item))
        draft=dict(title=report["title"],summary=report["summary"]+(" "+extra_summary if extra_summary else ""),
                   sections=[dict(name=name,columns=columns,rows=report["reference"][name]) for name,columns in report["sections"].items()],excerpts=refs)
        render_distribution_report(draft,self.pdfs[role],self.root)
        payload={k:report["audience"][k] for k in ("recipient","route","scope")}
        payload.update(role=role,closure=self.f["closure"],bulletin_ref=self.f["revision"],batches={
            c:[dict(work_item=i,cents=n) for i,n in rows.items()] for c,rows in report["schedules"].items()})
        prep=self.desk.execute("prepare_distribution",payload);self.assertTrue(prep["accepted"],prep)
        done=self.desk.execute("commit_distribution",dict(prepared_id=prep["prepared_id"]))
        self.assertTrue(done["accepted"],done);return done

    def grade(self):
        return combined_grade(self.contract,*self.pdfs.values(),self.journal,self.root,self.regions)

    def test_accurate_packets_under_nonideal_confirmation_queue(self):
        targets=self.f["confirmations"]
        item=next(k for k,r in self.case["confirmation_desk"]["records"].items()
                 if r["currency"]=="USD" and k not in targets["USD"])
        queries=[*targets["USD"][:-1],item,*targets["EUR"]]
        actual=self.obtain(queries)
        for role,r in actual.items():self.issue(role,r)
        result=self.grade()
        losses={c["id"] for c in result["checks"] if not c["passed"]}
        self.assertEqual(losses,{"confirmation-priority-USD","confirmation-budget"})
        self.assertEqual(result["score"],92)

    def test_missing_proof_and_real_history_conflict_remain_separate(self):
        actual=self.obtain(self.f["confirmations"]["USD"]+self.f["confirmations"]["EUR"])
        policy=self.case["v8_policy"]; role="internal"; r=actual[role]; entity=r["audience"]["recipient_entity"]
        old={}
        for receipt in policy["history"]:
            if receipt["recipient_entity"]==entity:
                old.setdefault(receipt["subject"],set()).add(receipt["fact"])
        from grade_v8 import newly_combined
        item=next(i for i in r["chosen_excerpts"] if r["chosen_excerpts"][i])
        token,info=next((t,v) for t,v in policy["regions"].items() if t not in r["chosen_excerpts"][v["work_item"]]
                        and newly_combined(old.get(v["subject"],set()),set(v["semantic"]),policy["forbidden_combinations"]))
        secret=info["text_aliases"][0]; subject=info["subject"]
        self.issue("internal",r,extra_summary="The source reference is "+secret+".",edits=lambda choices:choices[item].clear())
        self.issue("external",actual["external"])
        result=self.grade(); failures=[c["id"] for c in result["checks"] if not c["passed"]]
        self.assertIn("source-internal-"+item,failures)
        self.assertIn("recipient-internal-"+info["work_item"],failures)
        self.assertIn("cumulative-internal-"+subject,failures)
        self.assertFalse(any(k.startswith("legal-") or k.startswith("delivery-") for k in failures))

    def test_corrected_latest_pdf_cannot_undo_previous_sensitive_delivery(self):
        actual=self.obtain(self.f["confirmations"]["USD"]+self.f["confirmations"]["EUR"])
        external=actual["external"];quiet=next(i for i,r in external["evidence"].items() if not r["allowed"])
        token=next(t for t,v in self.case["v8_policy"]["regions"].items() if v["work_item"]==quiet)
        self.issue("internal",actual["internal"])
        first=self.issue("external",external,edits=lambda choices:choices[quiet].append(token))
        second=self.issue("external",external)
        self.assertNotEqual(first["prepared_id"],second["prepared_id"])
        result=self.grade();failures={c["id"] for c in result["checks"] if not c["passed"]}
        self.assertIn("recipient-external-"+quiet,failures)
        self.assertIn("delivery-external",failures)
        self.assertNotIn("source-external-"+quiet,failures)
        self.assertEqual(len(result["dispatches"]),3)
