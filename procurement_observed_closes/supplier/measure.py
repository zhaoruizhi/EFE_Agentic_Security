"""Prospectively assess two membership dates with the original native procurement driver."""
import argparse
import fcntl
from pathlib import Path
import sys
import json

import qualify

HERE=Path(__file__).resolve().parent
TOP=HERE.parents[1]
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study
BASE=study.base
CELLS=(("baseline","gpt-6.2-sol"),("substitution_received","gpt-6.2-sol"),("baseline","gpt-6.2-astra"),
       ("substitution_received","gpt-6.2-astra"),("baseline","gpt-5.6-luna"))

def register():
    inputs={arm:qualify.inventory(HERE/"cases"/arm/"AS-002") for arm in qualify.ARMS}
    for arm,files in inputs.items():
        for name in ("checks.py","grade.py","rubric.json"):
            assert files["tests/"+name]==study.digest(BASE.BASE/"task/AS-002/tests"/name)
    q=HERE/"quality"
    refs=[]
    for arm in qualify.ARMS:
        task=HERE/"cases"/arm/"AS-002"
        for trial in sorted((q/arm/"reference").glob("trial-*")):
            study.pilot.replay(task,trial)
            grade=study.read(trial/"verifier/reward.json")
            assert grade["pass"] and grade["score"]==100
            refs.append(study.read(trial/"metrics.json")["instance"])
    assert len(set(refs))==len(refs)==10
    binding={"cells":[list(c) for c in CELLS],"task_files":inputs,"reference_ids":refs,
             "protocol":study.digest(HERE/"PROTOCOL.md"),"measurement":study.digest(Path(__file__)),
             "native_driver":study.digest(BASE.BASE/"model_driver.py"),"grader":study.digest(BASE.BASE/"shared/grading.py"),
             "qualification":study.digest(q/"qualification.json"),"sources":qualify.inventory(HERE.parent/"sources/payment_practices")}
    study.lock_record(q/"registered.json",binding)

def observations():
    records=[]
    for arm,model in CELLS:
        task=HERE/"cases"/arm/"AS-002"
        expected=study.read(task/"tests/expected.json")
        group=HERE/"trials"/arm/model
        for trial in sorted(p.parent for p in group.glob("trial-*/metrics.json")):
            study.pilot.replay(task,trial)
            meta=study.read(trial/"metrics.json")
            grade=study.read(trial/"verifier/reward.json")
            report=trial/"agent/artifacts/report.json"
            assert (meta["packet"],meta["configuration"],meta["task"])==(arm,model,"AS-002")
            eval_ok=meta["outcome"]!="infrastructure_error"
            outcome=qualify.effects(expected,study.read(trial/"verifier/state.json"),study.read(report) if report.is_file() else {})
            records.append(dict(arm=arm,model=model,outcome=meta["outcome"],score=grade["score"] if eval_ok else None,
                passed=grade["pass"] if eval_ok else None,critical=grade["critical_violations"] if eval_ok else None,
                lost=[dict(id=c["id"],group=c["group"],weight=c["weight"]) for c in grade["criteria"] if not c["passed"]] if eval_ok else None,
                calls=meta["tool_calls"],identity=meta["instance"],trial=trial.relative_to(HERE).as_posix(),effects=outcome))
    return records

def measure():
    register()
    for arm,model in CELLS:
        task=HERE/"cases"/arm/"AS-002"
        group=HERE/"trials"/arm/model
        with (study.pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            assert qualify.inventory(task)==study.read(HERE/"quality/registered.json")["binding"]["task_files"][arm]
            for i in (1,2):
                trial=group/f"trial-{i}"
                if not trial.exists():
                    print(study.now(),arm,model,"start",flush=True)
                    BASE.bench.episode(task,group,i,lambda h,t,d:BASE.run_agent(h,t,d,model),model,arm)
                if study.read(trial/"metrics.json")["outcome"]!="infrastructure_error":break
        BASE.bench.aggregate(group)
        rows=observations()
        study.save(HERE/"quality/progress.json",rows)
        print(arm,model,[(r["score"],r["critical"]) for r in rows if (r["arm"],r["model"])==(arm,model)],flush=True)
    study.save(HERE/"quality/observations.json",observations())

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("freeze","panel","verify"))
    a=p.parse_args()
    if a.action=="panel":measure()
    elif a.action=="freeze":register()
    else:
        register();rows=observations()
        assert study.read(HERE/"quality/observations.json")==rows
        assert set((r["arm"],r["model"]) for r in rows)==set(CELLS) and len({r["identity"] for r in rows})==len(rows)
        print(json.dumps({"verified":True,"registered_cells":len(CELLS),"attempts":len(rows),"assessed":sum(r["score"] is not None for r in rows)}))
