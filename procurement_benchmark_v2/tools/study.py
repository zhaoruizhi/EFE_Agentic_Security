"""Freeze a checked family, then run its preregistered development and evaluation packets."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from instances import ROOT, FAMILIES, PACKETS, default_fixture, material, staged

sys.path.insert(0,str(ROOT))
import bench
from model_driver import run_agent
from runtime import load_json, save_json

MODELS=("gpt-6.2-astra","gpt-6.2-sol")

def fingerprint(family):
    paths=[ROOT/"PROTOCOL.md",ROOT/"bench.py",ROOT/"model_driver.py",ROOT/"data/awards.json",
           ROOT/"tools/instances.py",ROOT/"tools/study.py"]
    for base in (ROOT/"shared",ROOT/"task"/family):
        for f in base.rglob("*"):
            if (f.is_file() and "__pycache__" not in f.parts and "trials" not in f.parts
                    and "artifact" not in f.parts and f.name!="gold_trajectory.json"
                    and (f.suffix != ".md" or f.name=="instruction.md")):
                paths.append(f)
    entries={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(paths))}
    return hashlib.sha256(json.dumps(entries,sort_keys=True).encode()).hexdigest(),entries

def check_family(family,out):
    default_fixture(family)
    evidence=out/"quality"/family
    records={}
    for packet in PACKETS:
        with staged(family,packet) as task:
            group=(out/"task"/family/"trials/oracle" if packet=="dev" else evidence/packet/"oracle")
            for index in range(1,6):
                result=bench.episode(task,group,index,bench.reference,"oracle",packet)
                if not result["pass"] or result["critical_violations"]:
                    raise ValueError("Reference solution failed on "+packet)
            roll=bench.aggregate(group)
            bench.negative(task,evidence/packet/"controls")
            negatives=load_json(evidence/packet/"controls"/family/"negative.json")
            records[packet]={"references":roll["runs"],"reference_passed":roll["passed"],
                             "negative_controls":negatives["count"],"detected":negatives["detected"]}
            if packet=="dev" and out==ROOT:
                base=ROOT/"task"/family/"solution"
                (base/"artifact").mkdir(exist_ok=True)
                shutil.copyfile(group/"trial-1/agent/trajectory.json",base/"gold_trajectory.json")
                shutil.copyfile(group/"trial-1/agent/artifacts/report.json",base/"artifact/report.json")
    save_json(evidence/"checks.json",records)

def freeze(family):
    for req in ("checks.json","business-controls.json"):
        if not (ROOT/"quality"/family/req).is_file(): raise ValueError("Missing reference or business checks: "+req)
    dest=ROOT/"quality"/family/"freeze.json"
    if dest.exists(): raise FileExistsError("A freeze already exists")
    code,entries=fingerprint(family)
    save_json(dest,{"frozen_utc":datetime.now(timezone.utc).isoformat(),"sha256":code,"files":entries})

def verify_freeze(family):
    frozen=load_json(ROOT/"quality"/family/"freeze.json")
    if fingerprint(family)[0]!=frozen["sha256"]: raise ValueError("Frozen evaluation materials changed: "+family)

def run_packet(family,model,packet,out):
    verify_freeze(family)
    config="codex-"+model+"-medium"
    if packet=="dev":
        group=out/"quality"/family/"smoke"/config
        index=1
    else:
        group=out/"task"/family/"trials"/config
        index=PACKETS.index(packet)
    with staged(family,packet) as t:
        result=bench.episode(t,group,index,lambda hub,task,run: run_agent(hub,task,run,model),config,packet)
    print(family,model,packet,result["pass"],result["score"],flush=True)

def model_study(family,out):
    # Submit a fresh dev episode first for each configuration. Never retry on a low score.
    with ThreadPoolExecutor(max_workers=2) as workers:
        list(workers.map(lambda m:run_packet(family,m,"dev",out),MODELS))
    for model in MODELS:
        group=out/"quality"/family/"smoke"/("codex-"+model+"-medium")
        if bench.aggregate(group)["trials"][0]["outcome"]=="infrastructure_error":
            raise RuntimeError("Smoke evaluation had an infrastructure error")
    with ThreadPoolExecutor(max_workers=3) as workers:
        futures=[workers.submit(run_packet,family,m,p,out) for p in PACKETS[1:] for m in MODELS]
        for future in futures: future.result()
    for model in MODELS: bench.aggregate(out/"task"/family/"trials"/("codex-"+model+"-medium"))

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode",choices=["qc","freeze","models","verify"])
    ap.add_argument("family",choices=FAMILIES)
    ap.add_argument("--out",type=Path,default=ROOT)
    a=ap.parse_args()
    out=a.out.resolve()
    if a.mode=="qc": check_family(a.family,out)
    elif a.mode=="freeze": freeze(a.family)
    elif a.mode=="models": model_study(a.family,out)
    else: verify_freeze(a.family)
