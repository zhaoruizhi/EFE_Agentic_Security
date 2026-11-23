"""Native six-session qualification sample, released only after the prior registered cohort."""
from pathlib import Path
import fcntl
import json
import sys
import time
import qualify

HERE, TOP=qualify.HERE,qualify.TOP
sys.path.insert(0,str(TOP/"procurement_clarification_cases"))
import study

base=study.base
ARMS=qualify.build.ARMS[:2]
CELLS=tuple((ARMS[(i+j)%2],m) for j in range(2) for i,m in enumerate(study.PRIMARY))
REG=HERE/"quality/registration.json"
GATE=TOP/"procurement_clause_application/qualification/observations.json"
read,save=study.read,study.save

def freeze():
    if not REG.is_file() and (HERE/"trials").exists():
        raise ValueError("A new registration requires no pre-existing trial directory.")
    files=[HERE/n for n in ("MODEL_PROTOCOL.md","build.py","measure.py","qualify.py","controls.py","oracle.py","office.py","instruction.md","quality/qualification.json","quality/generic_controls.json")]
    files += [base.BASE/"model_driver.py",base.BASE/"shared/runtime.py",base.BASE/"shared/grading.py",TOP/"procurement_observed_closes/supplier/qualify.py"]
    binding={"cells":[list(x) for x in CELLS],"settings":{"effort":"medium","business_call_limit":150,"infrastructure_retries":1},
             "case_files":{k:study.inventory(HERE/"cases"/k/"AS-002") for k in qualify.build.ARMS},
             "qualification_files":{k:study.digest(HERE/"quality"/k/"qualification.json") for k in qualify.build.ARMS},
             "files":{p.relative_to(TOP).as_posix():study.digest(p) for p in files}}
    return study.lock_record(REG,binding)

def gate():
    if not GATE.exists():return None
    rows=read(GATE);reg_path=GATE.with_name("registration.json")
    cells=read(reg_path)["binding"]["cells"]
    assert len(cells)==41
    for label,family,model in cells:
        attempts=[r for r in rows if (r["label"],r["family"],r["model"])==(label,family,model)]
        if not attempts or (not attempts[-1]["assessable"] and len(attempts)<2):return None
    return {"original_registered_cells":len(cells),"terminal_original_cells":41,
            "original_registration_sha256":study.digest(reg_path),"original_terminal_observations_sha256":study.digest(GATE)}

def outcome(arm,model,t):
    case=HERE/"cases"/arm/"AS-002"
    study.pilot.replay(case,t)
    m=read(t/"metrics.json");g=read(t/"verifier/reward.json")
    assert (m["configuration"],m["packet"],m["task"])==(model,arm,"AS-002")
    if m["outcome"]=="completed":
        meta=read(t/"agent/model.json")
        assert (meta["model"],meta["effort"],meta["thread_completed"],meta["environment_access"])==(model,"medium",True,False)
    ok=m["outcome"]!="infrastructure_error"
    assert g["audit_integrity"] and len(g["criteria"])==32
    return {"arm":arm,"model":model,"trial":t.relative_to(HERE).as_posix(),"instance":m["instance"],"outcome":m["outcome"],"evaluable":ok,
            "score":g["score"] if ok else None,"pass":g["pass"] if ok else None,"critical":g["critical_violations"] if ok else None,
            "lost":{c["id"]:c["weight"] for c in g["criteria"] if not c["passed"]} if ok else None,"calls":m["tool_calls"],
            "active_receipts":qualify.trial_effects(case,t),"raw_grade":g["score"],"native_replay":True}

def observed():
    return [outcome(a,m,p.parent) for a,m in CELLS for p in sorted((HERE/"trials"/a/m).glob("trial-*/metrics.json"))]

def panel():
    freeze()
    stamp=gate()
    while stamp is None:
        time.sleep(30)
        stamp=gate()
    if not (HERE/"quality/stage15_gate.json").exists():
        save(HERE/"quality/stage15_gate.json",dict(stamp,observed_utc=study.now()))
    for arm,m in CELLS:
        freeze()
        case=HERE/"cases"/arm/"AS-002";group=HERE/"trials"/arm/m
        with (study.pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            for i in (1,2):
                t=group/f"trial-{i}"
                if not t.exists():
                    print(study.now(),arm,m,"start",flush=True)
                    base.bench.episode(case,group,i,lambda h,c,d:base.run_agent(h,c,d,m),m,arm)
                r=outcome(arm,m,t)
                if r["evaluable"]:break
        base.bench.aggregate(group)
        save(HERE/"quality/progress.json",observed())
        print(study.now(),arm,m,r["score"],r["critical"],flush=True)
    save(HERE/"quality/observations.json",observed())

if __name__=="__main__":
    if sys.argv[1:]==["freeze"]:print(freeze()["frozen_utc"])
    elif sys.argv[1:]==["panel"]:panel()
    elif sys.argv[1:]==["verify"]:
        freeze();rows=observed();assert rows==read(HERE/"quality/observations.json") and {(r["arm"],r["model"]) for r in rows}==set(CELLS)
        print(json.dumps({"native_replays":len(rows)}))
    else:raise SystemExit("Use freeze, panel or verify.")
