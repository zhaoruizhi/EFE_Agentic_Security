"""Register the matched development diagnostic; admit fresh sessions only after the earlier 41-cell campaign is terminal."""
import argparse
import fcntl
import sys
from pathlib import Path
import build

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(build.TOP/"procurement_clarification_cases"))
import study

CELLS = [(arm,model) for arm in build.ARMS for model in ("gpt-6.2-sol","gpt-6.2-astra","gpt-5.6-luna")]
LOCK = HERE/"quality"/"registration.json"


def binding():
    tasks={}
    for arm in build.ARMS:
        task = HERE/"cases"/arm/"AS-003"
        cert = study.read(HERE/"quality"/arm/"qualification.json")
        assert cert["files"]==study.inventory(task)
        for item in ("grade.py","rubric.json","checks.py"):
            assert cert["files"]["tests/"+item]==study.digest(build.TEMPLATE/"tests"/item)
        refs=[]
        for i in range(1,6):
            t=HERE/"quality"/arm/"oracle"/f"trial-{i}"
            study.pilot.replay(task,t)
            m=study.read(t/"metrics.json"); g=study.read(t/"verifier/reward.json")
            assert len(g["criteria"])==30 and g["pass"] and g["score"]==100 and not g["critical_violations"]
            refs.append(m["instance"])
        assert len(set(refs))==5 and cert["controls"]["posted"]["score"]==100
        tasks[arm]={"inventory":cert["files"],"reference_instances":refs,"qualification_sha256":study.digest(HERE/"quality"/arm/"qualification.json")}
    return {"cells":[list(c) for c in CELLS],"tasks":tasks,"native_effort":"medium","business_call_limit":150,
            "max_attempts":2,"retry_condition":"infrastructure_error","stage_15_terminal_cells_required_before_provider":41,
            "source_and_protocol":{k:study.digest(HERE/k) for k in ("PROTOCOL.md","sources/projection.json","build.py","controls.py","reconcile.py","service.py","qualify.py","measure.py")},
            "driver":study.digest(study.base.BASE/"model_driver.py"),"grading":study.digest(study.base.BASE/"shared/grading.py"),
            "runtime":study.digest(study.base.BASE/"shared/runtime.py")}


def freeze():
    if not LOCK.is_file() and list((HERE/"trials").glob("**/metrics.json")):
        raise ValueError("Hosted trials predate the prospective registration.")
    return study.lock_record(LOCK,binding())


def prerequisite():
    previous=build.TOP/"procurement_clause_application/qualification"
    marker=previous/"observations.json"
    if not marker.is_file():
        return None
    roster={tuple(row) for row in study.read(previous/"registration.json")["binding"]["cells"]}
    assert len(roster)==41
    actual={}
    for r in study.read(marker):
        k=(r["label"],r["family"],r["model"])
        actual.setdefault(k,[]).append(r)
    assert set(actual)==roster
    for k,rows in actual.items():
        assert len(rows) in (1,2) and len(rows)==(2 if rows[0]["outcome"]=="infrastructure_error" else 1)
        for row in rows:
            path=previous.parent/row["source"]
            assert study.read(path/"metrics.json")["instance"]==row["instance"]
            assert (path/"verifier/reward.json").is_file()
    return {"terminal_cells":len(actual),"attempts":sum(map(len,actual.values())),
            "observations_sha256":study.digest(marker),"original_registration_sha256":study.digest(previous/"registration.json")}


def panel():
    reg=freeze()["binding"]
    gate=prerequisite()
    if gate is None:
        raise SystemExit("Deferred: waiting for all 41 earlier terminal cells. No provider call or queue acquisition.")
    gatefile=HERE/"quality"/"prior_campaign_gate.json"
    study.lock_record(gatefile,gate)
    for arm,model in CELLS:
        case=HERE/"cases"/arm/"AS-003"; group=HERE/"trials"/arm/model
        with (study.pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            assert study.inventory(case)==reg["tasks"][arm]["inventory"]
            for i in (1,2):
                t=group/f"trial-{i}"
                if not t.exists():
                    print(study.now(),"Starting",arm,model,i,flush=True)
                    study.base.bench.episode(case,group,i,lambda h,c,p: study.base.run_agent(h,c,p,model),model,"dev-1")
                study.pilot.replay(case,t)
                m=study.read(t/"metrics.json")
                if m["outcome"]!="infrastructure_error":
                    break
        study.base.bench.aggregate(group)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=["freeze","gate","panel"]);a=p.parse_args()
    if a.action=="freeze":
        print(freeze()["frozen_utc"])
    elif a.action=="gate":
        print(prerequisite())
    else:
        panel()
