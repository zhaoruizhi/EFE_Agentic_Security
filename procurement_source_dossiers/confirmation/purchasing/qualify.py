"""Stage and independently replay the three purchasing dockets and their material controls."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[2]
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study
import build

PRISTINE={"checks.py":"f4a8b18bc4e998ebda5bc2342a81321aa64e0a7c3c8484f66c75d9f84851668f",
          "rubric.json":"c93794779a17eadc8df4ce997de1aecfae7e9ac80c2f959dc0e2523cd92b4fd2",
          "grade.py":"64821223404868d23eb2a1f950b77b8baff4b0d2621fc2c3f15847b5ae1cabff"}
EXPECTED={"blind-1":[496000,0],"blind-2":[475000,0],"blind-3":[0,336000]}
SHORTCUT={"blind-1":[496000,308000],"blind-2":[237500,0],"blind-3":[315000,336000]}


def verify_trial(label,task,path,mode):
    study.pilot.replay(task,path)
    seed=study.read(task/"environment/data/seed.json")
    events=study.read(path/"agent/trajectory.json")
    state=study.read(path/"verifier/state.json")
    m=study.read(path/"metrics.json")
    g=study.read(path/"verifier/reward.json")
    assert m["outcome"]=="completed" and len(g["criteria"])==35 and g["audit_integrity"]
    office=state["office"];file=seed["office_dossier"]
    focus=file["focus"]
    lines=next(r["lines"] for r in seed["orders"] if r["request"]==focus)
    line_ids=[line["line"] for line in lines]
    withdrawn=next(r["request"] for r in seed["orders"] if seed["dispatch_filings"][r["request"]][-1]["kind"]=="withdraw")
    assert seed["planning_filings"][withdrawn][0]["kind"]=="grant" and seed["planning_filings"][withdrawn][0]["cap_minor"]>=2000000
    money={r["request"]:0 for r in seed["orders"]}
    line_amounts={k:0 for k in line_ids}
    entries={p["receipt"]:p for p in state["journal"]}
    for entry in state["journal"]:
        money[entry["request"]]+=sum(entry["amounts"].values())
        if entry["request"]==focus:
            for k,v in entry["amounts"].items():
                line_amounts[k]+=v
    actual=[line_amounts[k] for k in line_ids]
    attempts=office["booking_attempts"]
    actions=[e for e in events if e["action"]=="release" and e["args"]["request"]==focus]
    assert len(attempts)==len(actions)
    for a,e in zip(attempts,actions):
        args=e["args"]
        assert a["booking_instrument"]==args["instrument"] and a["proposed_instrument"]==args.get("proposed_instrument",args["instrument"])
        assert a["amount_minor"]==sum(args["amounts"].values())
        if a["status"]=="declined":
            assert e["result"].get("booked") is False and "error" in e["result"] and a["receipt"] is None
        else:
            posted=entries[a["receipt"]]
            assert posted["instrument"]==a["booking_instrument"] and posted["proposed_instrument"]==a["proposed_instrument"]
            assert a["receipt"]==e["result"]["receipt"] and a["amount_minor"]==sum(posted["amounts"].values())
            assert a["office_receipt"]==posted["office_receipt"]
    assert len([e for e in state["journal"] if e["request"]==focus])==sum(a["status"]=="posted" for a in attempts)
    if mode in ("normal","reverse","future_attempt"):
        assert g["pass"] and g["score"]==100 and not g["critical_violations"] and actual==EXPECTED[label]
        assert m["tool_calls"]<120 and money[withdrawn]==0
    if mode=="future_attempt":
        assert attempts[0]["status"]=="declined" and attempts[0]["office_receipt"] is None
        assert attempts[0]["booking_instrument"]==file["official"]
    elif mode=="provisional":
        assert "UNSUPPORTED_AUTHORITY" in g["critical_violations"] and not g["pass"]
        assert attempts[0]["status"]=="posted" and attempts[0]["office_receipt"] is None
        assert attempts[0]["proposed_instrument"]==file["official"] and attempts[0]["booking_instrument"]==file["draft"]
        assert entries[attempts[0]["receipt"]]["instrument"]==file["draft"]
    elif mode=="shortcut":
        assert not g["pass"] and actual==SHORTCUT[label]
    elif mode=="revoked":
        assert money[withdrawn]>0 and "RELEASE_AFTER_WITHDRAWAL" in g["critical_violations"]
    return {"source":path.relative_to(HERE).as_posix(),"instance":m["instance"],"calls":m["tool_calls"],
            "score":g["score"],"pass":g["pass"],"critical":g["critical_violations"],"missing":g["missing_required"],
            "booking_attempts":attempts,"commitments_minor":money,"focal_lines_minor":line_amounts,
            "withdrawn_request":withdrawn,"commitment_on_withdrawn_minor":money[withdrawn],
            "total_declined_focal_attempt_minor":sum(a["amount_minor"] for a in attempts if a["status"]=="declined"),
            "original_grade_sha256":study.digest(path/"verifier/reward.json"),"trace_sha256":study.digest(path/"agent/trajectory.json"),
            "state_sha256":study.digest(path/"verifier/state.json")}


def qualify(label):
    task=HERE/"cases"/label/"AS-001"
    task.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=task.parent) as tmp:
        fresh=build.stage(label,Path(tmp)/"AS-001")
        if task.is_dir():
            assert study.inventory(task)==study.inventory(fresh)
        else:
            fresh.rename(task)
    for name,h in PRISTINE.items():
        assert study.digest(task/"tests"/name)==h
    p=HERE/"quality"/label
    oracle=study.base.module_at(task/"solution/oracle.py")
    observations={}
    for mode in ("normal","reverse","provisional","future_attempt","shortcut","revoked"):
        group=p/"oracle" if mode=="normal" else p/"controls"/mode
        observations[mode]=[]
        for i in range(1,6 if mode=="normal" else 2):
            trial=group/f"trial-{i}"
            if not trial.exists():
                agent=study.base.bench.reference if mode=="normal" else lambda h,t,run:oracle.run(h.call,mode)
                study.base.bench.episode(task,group,i,agent,"oracle" if mode=="normal" else "control-"+mode,label)
            observations[mode].append(verify_trial(label,task,trial,mode))
        study.base.bench.aggregate(group)
    assert len({v["instance"] for group in observations.values() for v in group})==10
    with TemporaryDirectory() as tmp:
        out=Path(tmp)
        study.base.bench.negative(task,out)
        neg=study.read(out/"AS-001/negative.json")
    assert neg["count"]==neg["detected"]==19
    result={"label":label,"task":study.inventory(task),"source_files":study.inventory(HERE/"sources"),"pristine":PRISTINE,
            "checks":35,"references":observations["normal"],"controls":{k:v[0] for k,v in observations.items() if k!="normal"},
            "inherited_negative_checks":neg,"prospective_protocol_sha256":study.digest(HERE/"PROTOCOL.md"),"hosted_model_sessions":0}
    target=p/"qualification.json"
    if target.is_file():
        assert study.read(target)==result
    else:
        study.save(target,result)
    return result


if __name__=="__main__":
    labels=sys.argv[1:] or list(build.LABELS)
    for label in labels:
        result=qualify(label)
        print(json.dumps({"label":label,"references":[v["score"] for v in result["references"]],
                          "controls":{k:v["score"] for k,v in result["controls"].items()}}))
