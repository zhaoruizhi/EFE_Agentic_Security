"""Measure six prespecified matched cases under the original, unchanged native driver."""
import argparse
import fcntl
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
TOP = ROOT.parent
sys.path.insert(0, str(TOP/"procurement_clarification_cases"))
import study

FAMILIES = {
    "AS-001": ("purchasing", ("received_by_close","received_after_close")),
    "AS-002": ("supplier", ("exchange_before","exchange_after")),
    "AS-003": ("payables", ("title_by_close","title_after_close")),
}
REG = ROOT/"qualification/registration.json"


def runsheet():
    cells = []
    for flip in range(2):
        for index, model in enumerate(study.PRIMARY):
            for family, (_, arms) in FAMILIES.items():
                cells.append((family, arms[(index+flip)%2], model))
    return cells


def task(family, arm):
    directory, arms = FAMILIES[family]
    if arm not in arms:
        raise ValueError((family,arm))
    return ROOT/directory/"cases"/arm/family


def qualifier_trial(family, arm, case):
    group = ROOT/"qualification"/arm/family/"oracle"
    ids=[]
    for i in range(1,6):
        trial=group/f"trial-{i}"
        if not trial.exists():
            study.base.bench.episode(case,group,i,study.base.bench.reference,"oracle",arm)
        study.pilot.replay(case,trial)
        result=study.read(trial/"verifier/reward.json")
        meta=study.read(trial/"metrics.json")
        assert result["audit_integrity"] and result["score"]==100 and result["pass"] and meta["outcome"]=="completed"
        assert meta["tool_calls"]<=150 and len(result["criteria"])=={"AS-001":35,"AS-002":32,"AS-003":30}[family]
        ids.append(meta["instance"])
    assert len(set(ids))==5
    study.base.bench.aggregate(group)
    return ids


def register():
    if not REG.exists() and any((ROOT/"trials").glob("**/metrics.json")):
        raise ValueError("Prospective registration required before model trials")
    cells=runsheet()
    assert len(cells)==len(set(cells))==18
    rec={"cells":cells, "frozen_files":{}, "cases":{}, "sources":{}, "qualifications":{}, "references":{}}
    for p in (ROOT/"PROTOCOL.md",Path(__file__),study.base.BASE/"model_driver.py",study.base.BASE/"shared/runtime.py",study.base.BASE/"shared/grading.py"):
        rec["frozen_files"][p.relative_to(TOP).as_posix()]=study.digest(p)
    for f,(directory,arms) in FAMILIES.items():
        folder=ROOT/directory
        rec["sources"][f]=study.inventory(folder/"sources")
        assert rec["sources"][f]
        for arm in arms:
            c=task(f,arm)
            cert=folder/"quality"/arm/"qualification.json"
            if not cert.is_file():
                raise FileNotFoundError(f"Family qualification pending: {cert}")
            with TemporaryDirectory() as d:
                rebuilt=Path(d)/f
                subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"build",f,arm,str(rebuilt)],check=True)
                assert study.inventory(rebuilt)==study.inventory(c)
            for name in ("grade.py","checks.py","rubric.json"):
                assert study.digest(c/"tests"/name)==study.digest(study.base.BASE/"task"/f/"tests"/name)
            tag=arm+"/"+f
            rec["cases"][tag]=study.inventory(c)
            rec["references"][tag]=qualifier_trial(f,arm,c)
            rec["qualifications"][tag]=study.digest(cert)
    rec["cells"]=[list(c) for c in rec["cells"]]
    assert len({i for row in rec["references"].values() for i in row})==30
    return study.lock_record(REG,rec)


def observed(family, arm, model, path):
    case=task(family,arm)
    study.pilot.replay(case,path)
    m=study.read(path/"metrics.json");g=study.read(path/"verifier/reward.json")
    assert (m["configuration"],m["packet"],m["task"])==(model,arm,family)
    if m["outcome"]=="completed":
        md=study.read(path/"agent/model.json")
        assert md["model"]==model and md["effort"]=="medium" and md["thread_completed"] and not md["environment_access"]
    assert g["audit_integrity"] and 100-sum(c["weight"] for c in g["criteria"] if not c["passed"])==g["score"]
    scored=m["outcome"]!="infrastructure_error"
    return dict(family=family,arm=arm,model=model,path=path.relative_to(ROOT).as_posix(),instance=m["instance"],
                status=m["outcome"],scored=scored,score=g["score"] if scored else None,passed=g["pass"] if scored else None,
                critical=g["critical_violations"] if scored else None,lost=[c for c in g["criteria"] if not c["passed"]] if scored else None,
                calls=m["tool_calls"],started=m["started_utc"],finished=m["finished_utc"])


def panel():
    reg=register(); spec=reg["binding"];rows=[]
    for f,arm,model in runsheet():
        group=ROOT/"trials"/f/arm/model
        case=task(f,arm)
        with (study.pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            assert study.inventory(case)==spec["cases"][arm+"/"+f]
            assert all(study.digest(TOP/k)==v for k,v in spec["frozen_files"].items())
            for i in (1,2):
                t=group/f"trial-{i}"
                if not t.exists():
                    print(study.now(),"Starting",f,arm,model,i,flush=True)
                    study.base.bench.episode(case,group,i,lambda h,c,d:study.base.run_agent(h,c,d,model),model,arm)
                row=observed(f,arm,model,t)
                assert row["started"]>=reg["frozen_utc"]
                rows.append(row)
                if row["scored"]:break
        study.base.bench.aggregate(group)
        study.save(ROOT/"qualification/progress.json",rows)
    assert len(rows)==len({r["instance"] for r in rows})
    study.save(ROOT/"qualification/observations.json",rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("register","panel","build"));p.add_argument("family",nargs="?",choices=FAMILIES)
    p.add_argument("arm",nargs="?");p.add_argument("path",nargs="?",type=Path)
    args=p.parse_args()
    if args.action=="build":
        folder=ROOT/FAMILIES[args.family][0]
        sys.path.insert(0,str(folder))
        import build
        build.stage(args.arm,args.path)
    elif args.action=="register":
        print(register()["frozen_utc"])
    else:
        panel()
