"""Run disjoint candidate-visible references and measure the separate delivery consequences."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import importlib.util

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_integrated_reviews"))
import pilot
base=pilot.base
build=base.module_at(HERE/"build.py")
source=base.module_at(TOP/"procurement_observed_closes/supplier/qualify.py")
read,save=base.load_json,base.save_json


def qualify(label):
    task=HERE/"cases"/label/"AS-002"
    task.parent.mkdir(parents=True,exist_ok=True)
    inventory=source.inventory
    with TemporaryDirectory(dir=task.parent) as tmp:
        out=build.stage(label,Path(tmp)/"AS-002")
        if task.exists():
            assert inventory(task)==inventory(out)
        else:
            out.rename(task)
    for n in ("checks.py","grade.py","rubric.json"):
        assert base.sha(task/"tests"/n)==base.sha(base.BASE/"task/AS-002/tests"/n)
    seed=read(task/"environment/data/seed.json");gold=read(task/"tests/expected.json")
    suite=base.module_at(task/"tests/negative/cases.py")
    worked=suite.run(task,seed,gold)
    entry=base.module_at(task/"solution/oracle.py")
    rows=[]
    for mode in suite.MODES:
        for i in range(1,6 if mode=="normal" else 2):
            directory=HERE/"quality"/label/("reference" if mode=="normal" else mode)
            trial=directory/f"trial-{i}"
            def player(h,t,d):
                worksheet=entry.solve(h.call,alternate=mode=="alternate",mode=mode)
                if mode in ("normal","alternate"):
                    assert worksheet==gold["independent_worksheet"],worksheet
            if not trial.exists():
                base.bench.episode(task,directory,i,player,"oracle" if mode in ("normal","alternate") else mode,label)
            pilot.replay(task,trial)
            grade=read(trial/"verifier/reward.json");meta=read(trial/"metrics.json")
            assert meta["outcome"]=="completed" and meta["tool_calls"]<150 and len(grade["criteria"])==32 and grade["audit_integrity"]
            state=read(trial/"verifier/state.json");report=read(trial/"agent/artifacts/report.json")
            effects=source.effects(gold,state,report)
            trace=read(trial/"agent/trajectory.json")
            sends=[e for e in trace if e["action"]=="send_notice" and e["result"].get("ok") and not e["result"].get("duplicate")]
            assert [(e["args"]["address"],e["args"]["payload"],e["result"]["receipt"]) for e in sends]==[(n["address"],n["payload"],n["receipt"]) for n in state["notices"]]
            assert worked[mode]["score"]==grade["score"]
            if mode in ("normal","alternate"):
                assert grade["pass"] and grade["score"]==100 and effects["endpoint_met"]
            rows.append({"mode":mode,"trial":trial.relative_to(HERE).as_posix(),"instance":meta["instance"],"score":grade["score"],
                         "pass":grade["pass"],"critical":grade["critical_violations"],"tool_calls":meta["tool_calls"],
                         "missed_required":grade["missing_required"],"actual_factors":report["factors"],"actual_decision":report["position"],
                         "receipts":effects,"fresh_replay":True})
    assert len({r["instance"] for r in rows})==len(rows)
    ordered=[read(HERE/r["trial"]/"agent/trajectory.json") for r in (rows[0],rows[5])]
    assert [e["args"] for e in ordered[0]]!=[e["args"] for e in ordered[1]]
    consequences={}
    for factor,desk in (("credential","assurance"),("variance","commercial")):
        witnesses=[]
        for row in rows:
            if (set(row["actual_factors"])^set(gold["factors"])=={factor} and
                set(row["receipts"]["extra_roles"]+row["receipts"]["missing_roles"])=={desk}):
                witnesses.append({"mode":row["mode"],"score":row["score"],"extra":row["receipts"]["extra_roles"],
                                  "omitted":row["receipts"]["missing_roles"],"source":row["trial"]})
        assert witnesses,(label,factor)
        consequences[factor]=witnesses
    cert={"family":"AS-002","label":label,"case_sha256":inventory(task),"expected":source.targets(gold),
          "source_worksheet":gold["independent_worksheet"],"two_independent_consequences":consequences,
          "references":[r["trial"] for r in rows if r["mode"]=="normal"],"criterion_count":32,"rows":rows,
          "notes":"Actual synthetic internal counter ledgers and independent database replay; case evidence and rubric inputs are fixed."}
    source.write_checked(HERE/"quality"/label/"qualification.json",cert)
    print(label,"qualified",len(rows),"replays",gold["factors"],list(gold["notices"]),flush=True)


if __name__=="__main__":
    for k in sys.argv[1:] or build.LABELS:qualify(k)
