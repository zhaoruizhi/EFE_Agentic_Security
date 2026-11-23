"""Frozen local rollout and replay for a paired purchase-office study."""
import argparse
import fcntl
from pathlib import Path
import qualify
from qualify import build, study, ROOT

CELLS=[(arm,m) for m in study.PRIMARY for arm in ("posted_by_close","pending_by_close")]
CELLS.append(("earlier_same_allocation",study.PRIMARY[0]))
REG=ROOT/"quality/panel_registration.json"


def register():
    q=study.read(ROOT/"quality/qualification.json")["binding"]
    binding = {"cases":{}, "protocol":study.digest(ROOT/"PROTOCOL.md"),"runner":study.digest(Path(__file__)),
               "effects":study.digest(ROOT/"qualify.py"), "qualification":study.digest(ROOT/"quality/qualification.json"),
               "model_driver":study.digest(study.base.BASE/"model_driver.py"),
               "runtime":study.digest(study.base.BASE/"shared/runtime.py"),"grading":study.digest(study.base.BASE/"shared/grading.py"),
               "public_records":study.digest(build.TOP/"procurement_clarification_cases/sources/observed_tender/provenance.json"), "cells":CELLS}
    binding["cells"]=[list(c) for c in CELLS]
    for arm in build.TIMES:
        case=ROOT/"cases"/arm/"AS-001";files=study.inventory(case)
        assert files==q[arm]["files"]
        binding["cases"][arm]=files
    if not REG.exists() and (ROOT/"trials").exists():
        raise RuntimeError("Study directory already contains trials; check provenance.")
    study.lock_record(REG,binding)


def read_trial(arm,model,t):
    case=ROOT/"cases"/arm/"AS-001"
    study.pilot.replay(case,t)
    metrics=study.read(t/"metrics.json");g=study.read(t/"verifier/reward.json")
    assert metrics["configuration"]==model and metrics["task"]=="AS-001" and g["audit_integrity"]
    valid=metrics["outcome"]!="infrastructure_error"
    if metrics["outcome"]=="completed":
        ident=study.read(t/"agent/model.json");assert ident["model"]==model and ident["effort"]=="medium"
    return {"arm":arm,"model":model,"trial":t.relative_to(ROOT).as_posix(),"instance":metrics["instance"],
            "outcome":metrics["outcome"],"calls":metrics["tool_calls"],"score":g["score"] if valid else None,
            "pass":g["pass"] if valid else None,"critical":g["critical_violations"] if valid else None,
            "effects":qualify.effects(case,t), "unearned":[r["id"] for r in g["criteria"] if not r["passed"]] if valid else None}


def run():
    register()
    archive=[]
    for arm,model in CELLS:
        task=ROOT/"cases"/arm/"AS-001"
        group=ROOT/"trials"/arm/model
        with (study.pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            register()
            for i in (1,2):
                trial=group/f"trial-{i}"
                if not trial.exists():
                    print(study.now(),"Starting",arm,model,flush=True)
                    study.base.bench.episode(task,group,i,lambda h,c,d:study.base.run_agent(h,c,d,model),model,"office-development")
                row=read_trial(arm,model,trial);archive.append(row)
                print(study.now(),arm,model,row["outcome"],row["score"],flush=True)
                if row["outcome"]!="infrastructure_error":
                    break
        study.base.bench.aggregate(group)
        study.save(ROOT/"quality/progress.json",archive)
    assert len({r["instance"] for r in archive})==len(archive)
    study.save(ROOT/"quality/observations.json",archive)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("freeze","panel"))
    if parser.parse_args().action=="freeze":
        register()
    else:
        run()
