"""Local, serial paired development runs. No container runtime is used."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import packets

base = packets.base
ROOT = Path(__file__).resolve().parent
ARMS = ("indexed","desk")
TREATMENTS = {"AS-001":"purchase_desk","AS-002":"supplier_desk","AS-003":"payable_desk"}

def fingerprint(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def task_path(f,packet,arm):
    return ROOT/"fixtures"/f/packet/arm/f

def prepare(f,packet):
    parent = (ROOT/"fixtures"/f/packet)
    if (parent/"qualification.json").exists():
        record=base.load_json(parent/"qualification.json")
        for path,sha in record["file_hashes"].items():
            assert fingerprint(parent/path)==sha
        return
    parent.parent.mkdir(parents=True,exist_ok=True)
    if parent.exists(): raise RuntimeError("Incomplete staging: "+str(parent))
    with TemporaryDirectory(dir=parent.parent) as tmp:
        folder=Path(tmp)/"package"
        indexed=packets.stage(f,packet,folder/"indexed"/f)
        desk=folder/"desk"/f
        shutil.copytree(indexed,desk)
        module=base.module_at(ROOT/(TREATMENTS[f]+".py"))
        if f=="AS-001":
            module.apply(indexed,mode="joined")
        module.apply(desk)
        grades={}
        for arm in ARMS:
            t=folder/arm/f
            for name in ("tests/expected.json","tests/checks.py","tests/rubric.json"):
                assert fingerprint(t/name)==fingerprint(indexed/name)
            v=base.bench.episode(t,folder/"oracle"/arm,1,base.bench.reference,"oracle",packet)
            if v["score"]!=100 or not v["pass"]:
                raise ValueError((f,arm,v["score"],v["missing_required"],v["critical_violations"]))
            counts=base.load_json(folder/"oracle"/arm/"trial-1/metrics.json")["tool_calls"]
            assert counts < 150
            grades[arm]={"score":v["score"],"calls":counts}
        hashes={str(file.relative_to(folder)):fingerprint(file) for arm in ARMS
                for file in (folder/arm/f).rglob("*") if file.is_file() and "__pycache__" not in file.parts}
        base.save_json(folder/"qualification.json",{"family":f,"packet":packet,"reference":grades,
                       "file_hashes":hashes,"protocol_sha256":fingerprint(ROOT/"PILOT.md")})
        folder.rename(parent)
    print("Qualified",f,packet,grades,flush=True)

def replay(t,trial):
    read=base.load_json
    with TemporaryDirectory() as tmp:
        hub=base.Hub(Path(tmp)/"fresh.sqlite",base.module_at(t/"environment/case.py"),read(t/"environment/data/seed.json"))
        assert hub.initial()==read(trial/"verifier/initial.json")
        for event in read(trial/"agent/trajectory.json"):
            assert hub.call(event["action"],event["args"])==event["result"],(t,event["seq"])
        state,events,report=hub.snapshot(); art=trial/"agent/artifacts/report.json"
        assert state==read(trial/"verifier/state.json") and report==(read(art) if art.exists() else None)
        grade=base.grade(t/"tests",hub,state,events,report)
        assert grade==read(trial/"verifier/reward.json")

def run(f,packet,model):
    import fcntl
    order=ARMS[::-1] if f=="AS-002" else ARMS
    with (ROOT/".model-run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        prepare(f,packet)
        for arm in order:
            t=task_path(f,packet,arm)
            group=ROOT/"trials"/model/f/packet/arm
            for i in (1,2):
                trial=group/f"trial-{i}"
                if not (trial/"metrics.json").exists():
                    if i==2 and base.load_json(group/"trial-1/metrics.json")["outcome"]!="infrastructure_error":break
                    base.bench.episode(t,group,i,lambda h,t,d:base.run_agent(h,t,d,model),model,packet)
                replay(t,trial)
                metric=base.load_json(trial/"metrics.json"); v=base.load_json(trial/"verifier/reward.json")
                print(f,arm,model,metric["outcome"],v["score"],v["critical_violations"],flush=True)
                if metric["outcome"]!="infrastructure_error":break

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["prepare","run"]);p.add_argument("family",choices=packets.FAMILIES)
    p.add_argument("--packet",default="dev-1");p.add_argument("--model",default="gpt-6.2-sol")
    args=p.parse_args()
    if args.action=="run": run(args.family,args.packet,args.model)
    else:prepare(args.family,args.packet)
