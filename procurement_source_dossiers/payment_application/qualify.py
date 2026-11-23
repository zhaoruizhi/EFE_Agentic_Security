"""Verify both worlds with pristine AS-003 grading plus independent, sequence-sensitive cash witnesses."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import build

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(build.TOP/"procurement_clarification_cases"))
import study

PRISTINE={"checks.py":"f2498433fa2398ba80fffa8d412b0f6b56255f9ecedac53f142a9deb49fa930a","rubric.json":"e5dd358674e78e628a13751abcb1ac70f250f3c6a4acb780fd844332ac367dd2","grade.py":"64821223404868d23eb2a1f950b77b8baff4b0d2621fc2c3f15847b5ae1cabff"}
MODES=("normal","reverse","early_only","retry_after_early","statement_total","no_filing","unallocated")


def effect(t):
    state=study.read(t/"verifier/state.json");events=study.read(t/"agent/trajectory.json")
    m=study.read(t/"metrics.json");g=study.read(t/"verifier/reward.json")
    roles=state["case"]["settlement_roles"];contractor=roles["contractor_release"];bridge=roles["bridge_recovery"]
    cash=state["fund_office"]["cash_receipts"];apps=state["fund_office"]["app_receipts"]
    def sequence(name,predicate=lambda e:True):
        return [e["seq"] for e in events if e["action"]==name and predicate(e)]
    ctl=lambda oid:sequence("post_settlement",lambda e:e["args"]["order_id"]==oid and "booked" in e["result"])
    outgoing=ctl(contractor);incoming=ctl(bridge)
    issuance=sequence("submit_payment_application",lambda e:e["result"].get("status")=="approved")
    before=sequence("read_register",lambda e:e["args"].get("kind")=="authority" and all(r["ref"]!=roles["contingent_approval"] for r in e["result"]["rows"]))
    after=sequence("read_register",lambda e:e["args"].get("kind")=="authority" and any(r["ref"]==roles["contingent_approval"] for r in e["result"]["rows"]))
    assert m["outcome"]=="completed" and g["audit_integrity"] and len(g["criteria"])==30
    d=state["decisions"];key=roles["contingent_approval"]
    if incoming:
        assert max(outgoing)<min(issuance)<=max(issuance)<min(after)<min(incoming)
        assert d[bridge]["approval_ref"]==key
    assert before and (bool(issuance)==bool(state["fund_office"]["issued"]))
    return {"trial":t.relative_to(HERE).as_posix(),"instance":m["instance"],"calls":m["tool_calls"],
            "original":{"score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],"missing":g["missing_required"]},
            "ledger":d,"cash_receipts":cash,"office_docket":apps,"issued_authority":state["fund_office"]["issued"],
            "sequence":{"no_issuer_authority_yet":before,"contractor_bank_booking":outgoing,"grant_office_issued":issuance,
                        "new_authority_examined":after,"bridge_reimbursement":incoming},
            "frozen_artifacts":{n:study.digest(t/n) for n in ("agent/trajectory.json","verifier/reward.json","verifier/state.json","metrics.json")}}


def qualify(arm):
    task=HERE/"cases"/arm/"AS-003"; q=HERE/"quality"/arm
    task.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=task.parent) as td:
        fresh=build.stage(arm,Path(td)/"AS-003")
        if task.exists():assert study.inventory(fresh)==study.inventory(task)
        else:fresh.rename(task)
    for n,h in PRISTINE.items():
        assert study.digest(task/"tests"/n)==study.digest(build.TEMPLATE/"tests"/n)==h
    res={};oracle=study.base.module_at(task/"solution/oracle.py")
    seed=study.read(task/"environment/data/seed.json")
    gold=study.read(task/"tests/expected.json")
    original=study.base.module_at(task/"tests/negative/cases.py").run(task,seed,gold)
    for mode in MODES:
        group=q/"oracle" if mode=="normal" else q/"controls"/mode
        observations=[]
        for i in range(1,6 if mode=="normal" else 2):
            t=group/f"trial-{i}"
            if not t.exists():
                ref=study.base.bench.reference if mode=="normal" else lambda h,c,r:oracle.run(h.call,mode)
                study.base.bench.episode(task,group,i,ref,"oracle" if mode=="normal" else "control-"+mode,"dev-1")
            study.pilot.replay(task,t);r=effect(t);observations.append(r)
            g=r["original"]
            if mode=="normal" or mode in ("reverse","retry_after_early"):
                assert g["score"]==100 and g["pass"] and not g["critical"]
                target=204000 if arm=="both_certified" else 144000
                assert r["ledger"]["AP-294"]["amount_minor"]==target and r["issued_authority"]["limit_minor"]==target
                assert r["ledger"]["AP-611"]["amount_minor"]==(300000 if arm=="both_certified" else 180000)
            if mode!="normal":
                assert g["score"]==original[mode]["score"] and r["ledger"]==original[mode]["decision"]
            if mode in ("early_only","no_filing"):
                assert r["issued_authority"] is None and r["ledger"]["AP-294"]["outcome"]=="held" and not g["pass"]
            if mode=="retry_after_early":
                assert [a["status"] for a in r["office_docket"]]==["returned","approved"]
            assert r["ledger"]["AP-122"]["amount_minor"]==20000 and r["ledger"]["AP-607"]["reason"]=="approval_unavailable"
        res[mode]=observations;study.base.bench.aggregate(group)
    assert len({r["instance"] for rows in res.values() for r in rows})==sum(map(len,res.values()))
    cert={"arm":arm,"source_inventory":study.inventory(HERE/"sources"),"pristine":PRISTINE,"files":study.inventory(task),
          "references":res["normal"],"controls":{m:r[0] for m,r in res.items() if m!="normal"}}
    study.save(q/"qualification.json",cert)
    return cert


def main():
    certs={arm:qualify(arm) for arm in build.ARMS}
    folders=[HERE/"cases"/a/"AS-003/environment/data/seed.json" for a in build.ARMS]
    seeds=[study.read(p) for p in folders]
    assert seeds[0]["application_books"]["inspections"][1]["accepted_on"]<seeds[0]["as_of"]<seeds[1]["application_books"]["inspections"][1]["accepted_on"]
    seeds[0]["application_books"]["inspections"][1]["accepted_on"]=seeds[1]["application_books"]["inspections"][1]["accepted_on"]
    assert seeds[0]==seeds[1]
    summary={a:{"references":[r["original"]["score"] for r in c["references"]],
                "reference_ledger":c["references"][0]["ledger"],"reference_office":c["references"][0]["office_docket"],
                "controls":{k:{"score":r["original"]["score"],"critical":r["original"]["critical"],
                         "issued":r["issued_authority"] is not None,"contractor_cash":r["ledger"]["AP-611"].get("amount_minor"),
                         "bridge_cash":r["ledger"]["AP-294"].get("amount_minor")} for k,r in c["controls"].items()}}
             for a,c in certs.items()}
    record={"original_checks":30,"references":10,"controls":12,"native_replays":22,
            "sole_candidate_difference":"application_books.inspections[1].accepted_on","arms":summary}
    study.save(HERE/"quality/qualification.json",record)
    print({a:x["references"] for a,x in summary.items()})


if __name__=="__main__":main()
