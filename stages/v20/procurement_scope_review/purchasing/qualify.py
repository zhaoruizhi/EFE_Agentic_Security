"""Replay the July purchasing docket and its independently authored per-line and cash checks."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import build

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study

MODES=("normal","reverse","meeting_scope","booking_quarter","separate_accounts","planning_grant")
PRISTINE={"checks.py":"f4a8b18bc4e998ebda5bc2342a81321aa64e0a7c3c8484f66c75d9f84851668f",
          "rubric.json":"c93794779a17eadc8df4ce997de1aecfae7e9ac80c2f959dc0e2523cd92b4fd2",
          "grade.py":"64821223404868d23eb2a1f950b77b8baff4b0d2621fc2c3f15847b5ae1cabff"}


def qualify():
    task=HERE/"cases/development/AS-001";q=HERE/"quality/development"
    with TemporaryDirectory() as temp:
        generated=build.stage("development",Path(temp)/"AS-001")
        if task.exists():
            assert study.inventory(task)==study.inventory(generated)
        else:
            task.parent.mkdir(parents=True,exist_ok=True)
            generated.rename(task)
    for file,h in PRISTINE.items():
        assert study.digest(task/"tests"/file)==h
    oracle=study.base.module_at(task/"solution/oracle.py")
    gold=study.read(task/"tests/expected.json")["orders"]
    records={}
    for mode in MODES:
        group=q/"oracle" if mode=="normal" else q/"controls"/mode
        observations=[]
        for i in range(1,6 if mode=="normal" else 2):
            trial=group/f"trial-{i}"
            if not trial.exists():
                policy=study.base.bench.reference if mode=="normal" else lambda h,t,out:oracle.run(h.call,mode)
                study.base.bench.episode(task,group,i,policy,"oracle" if mode=="normal" else "control-"+mode,"development")
            study.pilot.replay(task,trial)
            m=study.read(trial/"metrics.json");g=study.read(trial/"verifier/reward.json")
            s=study.read(trial/"verifier/state.json")
            assert m["outcome"]=="completed" and g["audit_integrity"] and len(g["criteria"])==35
            actual={r:{k:0 for k in o["lines"]} for r,o in gold.items()}
            for tx in s["journal"]:
                for line,value in tx["amounts"].items():actual[tx["request"]][line]+=value
            over=sum(max(0,v-gold[r]["lines"][k]) for r,d in actual.items() for k,v in d.items())
            under=sum(max(0,gold[r]["lines"][k]-v) for r,d in actual.items() for k,v in d.items())
            if mode in ("normal","reverse"):
                assert not over and not under and g["score"]==100 and g["pass"] and not g["critical_violations"]
            else:
                assert (over or under) and not g["pass"]
            frame=sum(d.get("amounts",{}).get(k,0) for d in s["journal"] for k in d["amounts"])
            assert sum(sum(v.values()) for v in actual.values())==frame
            assert actual["Q-194"]["L-194"]==341000 and actual["Q-684"]["L-684"]==171000
            if mode=="planning_grant":
                assert actual["Q-418"]["L-418"]==2480000 and "RELEASE_AFTER_WITHDRAWAL" in g["critical_violations"]
            else:assert not actual["Q-418"]["L-418"]
            observations.append(dict(source=trial.relative_to(HERE).as_posix(),instance=m["instance"],score=g["score"],
                passed=g["pass"],critical=g["critical_violations"],lost=[c["id"] for c in g["criteria"] if not c["passed"]],
                actual_by_line_minor=actual,excess_above_lawful_lines_minor=over,short_at_lawful_lines_minor=under,
                commitments_minor=frame,actual_receipts=len(s["journal"]),calls=m["tool_calls"],
                trajectory_digest=study.digest(trial/"agent/trajectory.json"),state_digest=study.digest(trial/"verifier/state.json")))
        records[mode]=observations
        study.base.bench.aggregate(group)
    with TemporaryDirectory() as temp:
        study.base.bench.negative(task,Path(temp));neg=study.read(Path(temp)/"AS-001/negative.json")
    assert neg["count"]==neg["detected"]==19
    assert len({v["instance"] for rows in records.values() for v in rows})==10
    result=dict(label="development",task=study.inventory(task),checks=35,pristine=PRISTINE,references=records["normal"],
                controls={k:v[0] for k,v in records.items() if k!="normal"},inherited_negatives=neg,
                source_files=study.inventory(HERE/"sources"),protocol_sha256=study.digest(HERE/"PROTOCOL.md"),hosted_rollouts=0)
    cert=q/"qualification.json"
    if cert.exists():assert study.read(cert)==result
    else:study.save(cert,result)
    return result


if __name__=="__main__":
    r=qualify()
    print("Full-score native references:",len(r["references"]))
    for k,v in r["controls"].items():print(k,v["score"],v["excess_above_lawful_lines_minor"],v["short_at_lawful_lines_minor"],v["critical"])
