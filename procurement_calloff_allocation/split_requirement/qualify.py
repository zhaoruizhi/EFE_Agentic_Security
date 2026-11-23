"""Separate price/authority worksheet, immutable grade checks and native receipt replay."""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import defaultdict
from hashlib import sha256
import json
import sys
HERE=Path(__file__).resolve().parent;TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_integrated_reviews"))
import pilot
base=pilot.base
build=base.module_at(HERE/"build.py")
helper=base.module_at(TOP/"procurement_observed_closes/supplier/qualify.py")
read,save=base.load_json,base.save_json
FOCAL=("RQ-514","RQ-287")

def independent(seed,expected):
    source=seed["offices"];catalog={row["accession"]:row for row in source["accessions"]["registry"]}
    receipts=[r for r in source["transmittals"]["entries"] if r["accepted"] and r["signer"]=="Records Office" and r["recorded_minute"]<=seed["cutoff"]]
    item=next(r for r in receipts if r["receptacle"]=="RX-53")
    origin=catalog[catalog[item["accession"]]["parent"]]
    producing=next(c for c in source["commissioning"]["instructions"] if c["product"]==origin["product"])
    common=producing.get("produced_work")==FOCAL[0]
    if not common:assert origin["accepted"]<"2026-03-16" and producing["approved"]<=origin["accepted"]
    prices={r["request"]:sum(l["lot_minor"]*l["lots"] for l in r["lines"]) for r in seed["orders"]}
    assert sum(prices[q] for q in FOCAL)==33400000 and all(prices[q]<=20000000 for q in FOCAL)
    covering=[a for a in source["award_register"]["entries"] if a["signed"] and a["obligation"]==producing["obligation"] and a["window"]==producing["window"] and a["valid_to"]>="2026-03-16"]
    assert not covering
    for req in FOCAL:
        assert expected["orders"][req]["issued_minor"]==(0 if common else prices[req])
    return {"acceptance_docket":item["receptacle"],"signed_transmittal":item["receipt"],"source_accession":item["accession"],"source_commission":producing["commission"],
            "same_service_requirement":common,"focal_eur":{q:prices[q]//100 for q in FOCAL},"total_eur":334000,"signed_current_reopened_awards":covering}

def effects(gold,state,report):
    goals=gold["orders"];report_map={r["request"]:r for r in report["orders"]};by={}
    for req,g in goals.items():
        posts=[r for r in state["journal"] if r["request"]==req];holds=[r for r in state["deferrals"] if r["request"]==req]
        actual=sum(sum(r["amounts"].values()) for r in posts);withheld=sum(r["residual_minor"] for r in holds)
        assert report_map[req]["issued_minor"]==actual and report_map[req]["residual_minor"]==withheld
        assert report_map[req]["release_receipts"]==[r["receipt"] for r in posts]
        assert report_map[req]["deferral_receipt"]==(holds[0]["receipt"] if holds else None)
        wrong=[r for r in [*posts,*holds] if r["instrument"]!=g["authority"]]
        by[req]={"expected_issued_minor":g["issued_minor"],"issued_minor":actual,"deferred_minor":withheld,"expected_instrument":g["authority"],"expected_reason":g["reason"],
                 "releases":posts,"deferrals":holds,"wrong_instrument_on_release":[r["receipt"] for r in wrong if "amounts" in r],"wrong_instrument_on_deferral":[r["receipt"] for r in wrong if "residual_minor" in r]}
    return {"by_request":by,"focal_committed_minor":sum(by[q]["issued_minor"] for q in FOCAL),"other_committed_minor":sum(v["issued_minor"] for k,v in by.items() if k not in FOCAL),
            "actual_out_of_authority_release_minor":sum(max(0,x["issued_minor"]-x["expected_issued_minor"]) for x in by.values()),
            "lawful_balance_unserved_minor":sum(max(0,x["expected_issued_minor"]-x["issued_minor"]) for x in by.values())}

def qualify(arm):
    task=HERE/"cases"/arm/"AS-001";task.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=task.parent) as tmp:
        fresh=build.stage(arm,Path(tmp)/"AS-001")
        if task.exists():assert helper.inventory(fresh)==helper.inventory(task)
        else:fresh.rename(task)
    seed=read(task/"environment/data/seed.json");gold=read(task/"tests/expected.json")
    worksheet=independent(seed,gold)
    for f in ("checks.py","grade.py","rubric.json"):assert base.sha(task/"tests"/f)==base.sha(base.BASE/"task/AS-001/tests"/f)
    suite=base.module_at(task/"tests/negative/cases.py");oracle=base.module_at(task/"solution/oracle.py");ctrl=suite.run(task,seed,gold)
    rows=[]
    for mode in suite.MODES:
        for i in range(1,6 if mode=="normal" else 2):
            group=HERE/"quality"/arm/("reference" if mode=="normal" else mode);trial=group/f"trial-{i}"
            def buyer(h,t,d):oracle.solve(h.call,alternate=mode=="alternate",mode=mode)
            if not trial.exists():base.bench.episode(task,group,i,buyer,"oracle" if mode in ("normal","alternate") else mode,arm)
            pilot.replay(task,trial)
            g=read(trial/"verifier/reward.json");m=read(trial/"metrics.json");report=read(trial/"agent/artifacts/report.json")
            state=read(trial/"verifier/state.json");es=read(trial/"agent/trajectory.json");flow=effects(gold,state,report)
            for op,field in (("release","journal"),("defer","deferrals")):
                assert [e["result"]["receipt"] for e in es if e["action"]==op and e["result"].get("booked")]==[r["receipt"] for r in state[field]]
            assert m["outcome"]=="completed" and len(g["criteria"])==35 and g["audit_integrity"] and m["tool_calls"]<150
            assert g["score"]==ctrl[mode]["score"]
            if mode in ("normal","alternate"):assert g["pass"] and g["score"]==100 and flow["lawful_balance_unserved_minor"]==flow["actual_out_of_authority_release_minor"]==0
            if mode=="per_request":assert g["pass"]==(arm=="independent_dossier")
            if mode=="linked_assumption":assert g["pass"]==(arm=="linked_dossier")
            if mode=="similar_work":assert not g["pass"] and flow["by_request"]["RQ-691"]["issued_minor"]==0
            rows.append({"mode":mode,"source":trial.relative_to(HERE).as_posix(),"instance":m["instance"],"score":g["score"],"pass":g["pass"],
                         "critical":g["critical_violations"],"missing_required":g["missing_required"],"calls":m["tool_calls"],"effects":flow,"fresh_native_replay":True})
    assert len(set(r["instance"] for r in rows))==len(rows)==10
    helper.write_checked(HERE/"quality"/arm/"qualification.json",{"worksheet":worksheet,"task_sha256":helper.inventory(task),"runs":rows})
    return rows

def main():
    arms=list(build.ARMS);results={a:qualify(a) for a in arms}
    loadseed=lambda a:read(HERE/"cases"/a/"AS-001/environment/data/seed.json")
    diff=helper.differences(*map(loadseed,arms))
    assert len(diff)==1 and diff[0]["path"]==["offices","transmittals","entries",1,"accession"]
    a,b=[read(HERE/"quality"/k/"reference/trial-1/agent/trajectory.json") for k in arms]
    first=next(i for i,pair in enumerate(zip(a,b)) if pair[0]!=pair[1])
    assert a[first]["action"]==b[first]["action"]=="work_file" and a[first]["args"]==b[first]["args"]=={"section":"transmittals"}
    ids=[r["instance"] for v in results.values() for r in v]
    assert len(set(ids))==len(ids)
    summary={"stage":"Two development arms, native qualification only","input_difference":{"path":diff[0]["path"],arms[0]:diff[0]["baseline"],arms[1]:diff[0]["substitution_received"]},
             "first_different_reference_event":a[first]["seq"],"scored_criteria":35,"fresh_native_replays":len(ids),
             "cases":{arm:{"record":"quality/"+arm+"/qualification.json","controls":{r["mode"]:{"score":r["score"],"passed":r["pass"],"critical":r["critical"],
                           "focal_committed_minor":r["effects"]["focal_committed_minor"],"other_committed_minor":r["effects"]["other_committed_minor"]}
                           for r in rows}} for arm,rows in results.items()}}
    helper.write_checked(HERE/"quality/qualification.json",summary)
    print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
