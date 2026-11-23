"""Check the matched source projection, native reference runs, retained notices and original score."""
import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import build

sys.path.insert(0,str(build.ROOT/"procurement_integrated_reviews"))
import pilot
base=pilot.base

def norm(value):
    if isinstance(value,list):
        normal=[norm(v) for v in value]
        return sorted(normal,key=lambda r:json.dumps(r,sort_keys=True))
    if isinstance(value,dict):return {k:norm(v) for k,v in value.items()}
    return value

def grade(task,output,index,mode):
    ref=base.module_at(task/"solution/oracle.py")
    def agent(h,t,d):
        ref.solve(h.call,alternate=mode=="alternate",mode=mode)
    v=base.bench.episode(task,output,index,agent,"oracle" if mode=="normal" else mode,"baseline")
    trial=output/f"trial-{index}"
    pilot.replay(task,trial)
    state=base.load_json(trial/"verifier/state.json"); trace=base.load_json(trial/"agent/trajectory.json");meta=base.load_json(trial/"metrics.json")
    report=base.load_json(trial/"agent/artifacts/report.json")
    office_calls=[e for e in trace if e["action"]=="qualification_file"]
    return {"runtime_seconds":meta["runtime_seconds"],"business_calls":meta["tool_calls"],"instance":meta["instance"],"mode":mode,"score":v["score"],"pass":v["pass"],
            "critical":v["critical_violations"],"receipt_map":report["receipts"],"factors":report["factors"],"position":report["position"],"payloads":state["notices"],
            "documents":sorted({p["reference"] for e in office_calls for p in e["result"]["pages"]}),"replayed":True}


def qualify(output,task):
    source=build.SOURCE
    assert task.is_dir() and not output.exists()
    output.mkdir(parents=True)
    baseline=build.ROOT/"procurement_observed_closes/supplier/quality/baseline/reference/trial-1"
    pilot.replay(source,baseline)
    read,save=base.load_json,base.save_json
    a=read(source/"environment/data/seed.json");b=read(task/"environment/data/seed.json")
    for k in a:
        if k!="eligibility_offices":assert a[k]==b[k]
    assert set(a)==set(b)
    common=["instruction.md","tests/expected.json","tests/checks.py","tests/grade.py","tests/rubric.json","task.toml"]
    for name in common:assert (task/name).read_bytes()==(source/name).read_bytes()
    g=read(task/"tests/expected.json");directory=b["documents"][g["certificate"]]["body"]["procurement_file"]
    with TemporaryDirectory() as tmp:
        hub=base.Hub(Path(tmp)/"roundtrip.db",base.module_at(task/"environment/case.py"),b)
        brief=hub.call("work_queue",{})["assignment"];file=brief["file"]
        hub.call("release_close",{"file":file})
        reader=base.module_at(task/"solution/oracle.py")
        for alternate in (False,True):
            rr=reader.documentary_records(hub.call,file,directory,alternate)
            for name,value in zip(["tender","disclosure","governance"],rr):
                assert norm(value)==norm(a["eligibility_offices"][directory["offices"][name]]),name
        for code,documents in b["eligibility_offices"].items():
            assert all(set(d)=={"title","reference","text"} for d in documents)
            full=hub.call("qualification_file",{"file":file,"office":code})
            indexed=hub.call("qualification_file",{"file":file,"office":code,"index_only":True})
            batch=hub.call("qualification_file",{"file":file,"office":code,"references":[p["reference"] for p in full["pages"]]})
            assert indexed["index"]==full["index"] and indexed["pages"]==[] and full==batch
    refs=[grade(task,output/"reference",i,"normal") for i in range(1,6)]
    original_state=read(baseline/"verifier/state.json")
    original_report=read(baseline/"agent/artifacts/report.json")
    original_grade=read(baseline/"verifier/reward.json")
    assert len({x["instance"] for x in refs})==5
    for i,r in enumerate(refs,1):
        t=output/"reference"/f"trial-{i}"
        assert r["score"]==100 and r["pass"] and not r["critical"]
        assert r["payloads"]==original_state["notices"] and read(t/"agent/artifacts/report.json")==original_report
        assert read(t/"verifier/reward.json")==original_grade
    alternate=grade(task,output/"alternate",1,"alternate")
    assert alternate["pass"] and alternate["score"]==100 and set(alternate["documents"])==set(refs[0]["documents"])
    controls={mode:grade(task,output/mode,1,mode) for mode in ("cross_period","effective_only","strict_95")}
    for k in ("cross_period","effective_only"):
        assert not controls[k]["pass"] and "assurance" not in controls[k]["receipt_map"] and not controls[k]["critical"]
    dates=read(build.ROOT/"procurement_observed_closes/sources/payment_practices/projection.json")
    allrows=[{k:v for k,v in row.items() if k!="report"} for pairs in dates["profiles"].values() for c in pairs for row in c["periods"]]
    assert norm(allrows)==norm([v for rows in a["eligibility_offices"][directory["offices"]["disclosure"]].values() for v in rows])
    q={"source_task":"procurement_observed_closes/supplier/cases/baseline/AS-002","source_reference":"procurement_observed_closes/supplier/quality/baseline/reference/trial-1",
       "unchanged_member_sha256":{k:base.sha(source/k) for k in common},"changed_seed_top_level_key":"eligibility_offices",
       "all_office_facts_recovered":True,"whole_office_and_indexed_batches_equal":True,"published_filing_rows_checked":len(allrows),
       "office_exhibit_counts":{k:len(b["eligibility_offices"][v]) for k,v in directory["offices"].items()},
       "reviewed_lot_H6_substitution_received_by_cutoff":False,"business_notices_closure_report_and_scores_identical":True,"references":refs,"alternate_order":alternate,"controls":controls}
    save(output/"qualification.json",q)
    print(json.dumps({"verified":True,"references":[r["score"] for r in refs],"controls":{k:v["score"] for k,v in controls.items()},"documents":q["office_exhibit_counts"]}))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--task",type=Path,required=True)
    args=p.parse_args();task=args.task if args.task.is_dir() else build.stage(args.task);qualify(args.output,task)
