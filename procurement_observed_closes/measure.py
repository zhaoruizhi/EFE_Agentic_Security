"""Measure the registered published-tender development case using the previous native driver."""
import fcntl
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/"procurement_clarification_cases"))
import study
base=study.base
LABEL="dev-1"
FAMILY="AS-001"
CASE=ROOT/"case"/FAMILY
QUALITY=ROOT/"qualification"
NAMESPACE="observed-tender-development-01"

def generate(path):
    import importlib.util
    directory=ROOT/"purchasing"
    sys.path.insert(0,str(directory))
    spec=importlib.util.spec_from_file_location("public_tender_generator",directory/"build.py")
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.stage(LABEL,path,NAMESPACE)

def qualify():
    if not CASE.exists():
        CASE.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=CASE.parent) as temp:
            path=Path(temp)/FAMILY
            subprocess.run([sys.executable,"-B",__file__,"generate",str(path)],check=True)
            path.rename(CASE)
    files=study.inventory(CASE)
    for name in ("checks.py","rubric.json","grade.py"):
        assert files["tests/"+name]==study.digest(base.BASE/"task"/FAMILY/"tests"/name)
    ref=QUALITY/"oracle"
    ids=[]
    for i in range(1,6):
        trial=ref/f"trial-{i}"
        if not trial.exists():
            base.bench.episode(CASE,ref,i,base.bench.reference,"oracle",LABEL)
        study.pilot.replay(CASE,trial)
        m,g=study.read(trial/"metrics.json"),study.read(trial/"verifier/reward.json")
        assert g["score"]==100 and g["pass"] and m["tool_calls"]<=150
        ids.append(m["instance"])
    assert len(set(ids))==5
    base.bench.aggregate(ref)
    binding=dict(files=files,protocol=study.digest(ROOT/"DIAGNOSTIC.md"),runner=study.digest(Path(__file__)),
                 grader=study.digest(base.BASE/"shared/grading.py"),driver=study.digest(base.BASE/"model_driver.py"),
                 models=list(study.PRIMARY),references=ids)
    study.lock_record(QUALITY/"freeze.json",binding)

def measure():
    qualify()
    for model in study.PRIMARY:
        group=ROOT/"trials"/model
        with (study.pilot.ROOT/".model-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            assert study.read(QUALITY/"freeze.json")["binding"]["files"]==study.inventory(CASE)
            for i in (1,2):
                trial=group/f"trial-{i}"
                if not trial.exists():
                    print(study.now(),"Starting",model,flush=True)
                    base.bench.episode(CASE,group,i,lambda h,t,d:base.run_agent(h,t,d,model),model,LABEL)
                study.pilot.replay(CASE,trial)
                m,g=study.read(trial/"metrics.json"),study.read(trial/"verifier/reward.json")
                print(model,m["outcome"],g["score"],g["critical_violations"],flush=True)
                if m["outcome"]!="infrastructure_error":break
        base.bench.aggregate(group)
    results=[]
    for p in sorted((ROOT/"trials").glob("*/trial-*/metrics.json")):
        m=study.read(p);g=study.read(p.parent/"verifier/reward.json")
        results.append({"model":m["configuration"],"attempt":p.parent.name,"outcome":m["outcome"],
                        "score":g["score"] if m["outcome"]!="infrastructure_error" else None,
                        "critical":g["critical_violations"] if m["outcome"]!="infrastructure_error" else None,
                        "source":p.parent.relative_to(ROOT).as_posix()})
    study.save(QUALITY/"results.json",results)

if __name__=="__main__":
    if sys.argv[1]=="generate":generate(Path(sys.argv[2]))
    elif sys.argv[1]=="qualify":qualify()
    elif sys.argv[1]=="panel":measure()
    else:raise SystemExit("Expected generate, qualify or panel")
