"""Freeze and assess the operating-decisions cohort on the original workbench model driver."""
import argparse
import fcntl
import hashlib
import importlib
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/"procurement_integrated_reviews"))
import pilot

base = pilot.base
FAMILIES = {"AS-001":"prospective_purchase", "AS-002":"supplier", "AS-003":"accounts"}
MODELS = ("gpt-6.2-sol","gpt-6.2-astra","gpt-5.6-luna")
CONFIRM = ("blind-1","blind-2","blind-3")
read,save = base.load_json,base.save_json


def clock():
    return datetime.now(timezone.utc).isoformat()


def hashed(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def case_dir(label, family):
    return ROOT/"operating_cases"/label/family


def inventory(task):
    return {p.relative_to(task).as_posix():hashed(p) for p in sorted(task.rglob("*"))
            if p.is_file() and not p.name.startswith(".") and "__pycache__" not in p.parts}


def qualify(label, family):
    task = case_dir(label, family)
    if not task.exists():
        suffix = "dev" if label == "dev-1" else "confirm"
        importlib.import_module(FAMILIES[family]).stage(label, task, "operating-decisions-"+suffix+"-20261121")
    folder = ROOT/"operating_qc"/label/family
    manifest = folder/"case.json"
    all_files = inventory(task)
    for key in ("checks.py","rubric.json"):
        assert all_files["tests/"+key] == hashed(base.BASE/"task"/family/"tests"/key)
    if manifest.exists():
        frozen = read(manifest)
        if frozen["files"] != all_files:
            raise ValueError("A qualified case changed: " + str(task))
        return frozen
    references = []
    for i in range(1,6):
        group = folder/"oracle"
        trial = group/f"trial-{i}"
        if not trial.exists():
            base.bench.episode(task, group, i, base.bench.reference, "oracle", label)
        pilot.replay(task,trial)
        m = read(trial/"metrics.json")
        g = read(trial/"verifier/reward.json")
        assert g["pass"] and g["score"] == 100 and m["tool_calls"] < 150
        references.append({"instance":m["instance"],"score":g["score"],"calls":m["tool_calls"]})
    assert len({item["instance"] for item in references}) == 5
    base.bench.aggregate(group)
    frozen = {"files":all_files,"references":references,"qualified":clock()}
    save(manifest,frozen)
    return frozen


def freeze():
    guard = ROOT/"operating_qc/cohort.json"
    tasks = {label+"/"+family:qualify(label,family)["files"] for label in CONFIRM for family in FAMILIES}
    identities = {"protocol":hashed(ROOT/"OPERATING_PROTOCOL.md"),"driver":hashed(base.BASE/"model_driver.py"),
                  "grading":hashed(base.BASE/"shared/grading.py"),"source_projection":hashed(ROOT/"observed_flows/sample.json"),
                  "source_partition":hashed(ROOT/"observed_flows/partition.json"),"tasks":tasks}
    if guard.exists():
        assert read(guard)["identities"] == identities
    else:
        save(guard,{"frozen_utc":clock(),"identities":identities})
    print("Qualified and frozen:",len(tasks),flush=True)


def measure(label,family,model):
    task = case_dir(label,family)
    if label == "dev-1":
        qualify(label,family)
    else:
        guard = read(ROOT/"operating_qc/cohort.json")
        assert inventory(task) == guard["identities"]["tasks"][label+"/"+family]
    group = ROOT/"operating_trials"/label/family/model
    with (pilot.ROOT/".model-run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        for i in (1,2):
            trial=group/f"trial-{i}"
            if not trial.exists():
                print(clock(),"Starting",label,family,model,i,flush=True)
                base.bench.episode(task,group,i,lambda h,t,d:base.run_agent(h,t,d,model),model,label)
            pilot.replay(task,trial)
            m=read(trial/"metrics.json")
            g=read(trial/"verifier/reward.json")
            print(clock(),label,family,model,m["outcome"],g["score"],g["critical_violations"],flush=True)
            if m["outcome"]!="infrastructure_error":
                return


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("qualify","run","freeze","panel"))
    p.add_argument("--family",choices=FAMILIES,default="AS-002")
    p.add_argument("--model",choices=MODELS,default=MODELS[0])
    p.add_argument("--label",choices=("dev-1",)+CONFIRM,default="dev-1")
    args=p.parse_args()
    if args.action=="run":
        measure(args.label,args.family,args.model)
    elif args.action=="qualify":
        print(qualify(args.label,args.family)["references"])
    else:
        freeze()
        if args.action=="panel":
            for i, label in enumerate(CONFIRM):
                for j,family in enumerate(FAMILIES):
                    order=(i+j)%len(MODELS)
                    for model in MODELS[order:]+MODELS[:order]:
                        measure(label,family,model)
