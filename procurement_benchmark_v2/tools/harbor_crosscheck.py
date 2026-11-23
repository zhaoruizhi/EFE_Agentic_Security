"""Run one frozen eval-1 task in fresh Harbor containers and retain portable evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from instances import ROOT, FAMILIES, staged
from runtime import load_json, save_json


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect(src, destination, family, mode, freeze, seed_hash, truth_hash):
    results = list(src.glob("*/result.json"))
    if len(results)!=1:
        raise RuntimeError("Expected exactly one completed Harbor trial")
    run = load_json(results[0])
    trial = results[0].parent
    label = run["task_name"].split("/")[-1].upper()
    if label != family or run.get("exception_info") or not run.get("verifier_result"):
        raise RuntimeError("Harbor infrastructure or task identity failed; inspect private job locally")
    verdict = load_json(trial/"verifier/assessment.json")
    reward = load_json(trial/"verifier/reward.json")
    if reward!=run["verifier_result"]["rewards"]:
        raise RuntimeError("Inconsistent native reward")
    destination.mkdir(parents=True,exist_ok=True)
    files = {"verifier/assessment.json":"assessment.json","verifier/business_trace.json":"trajectory.json",
             "verifier/reward.json":"reward.json","verifier/state.json":"state.json","verifier/initial.json":"initial.json"}
    ofile="artifacts/output/report.json"
    if (trial/ofile).is_file():
        files[ofile]="report.json"
    if mode=="model":
        files.update({"agent/model.json":"model.json","agent/usage.json":"usage.json"})
    for source, name in files.items():
        shutil.copyfile(trial/source,destination/name)
    trace=load_json(destination/"trajectory.json")
    elapsed=(datetime.fromisoformat(run["finished_at"].replace("Z","+00:00"))-datetime.fromisoformat(run["started_at"].replace("Z","+00:00"))).total_seconds()
    result={"family":family,"packet":"eval-1","mode":mode,"job_id":run["id"],"task_name":run["task_name"],
            "task_checksum":run["task_checksum"],"start_utc":run["started_at"],"finished_utc":run["finished_at"],
            "elapsed_seconds":round(elapsed,3),"freeze_sha256":freeze["sha256"],"seed_sha256":seed_hash,"expected_sha256":truth_hash,
            "pass":verdict["pass"],"score":verdict["score"],"critical_violations":verdict["critical_violations"],
            "missing_required":verdict["missing_required"],"audit_integrity":verdict["audit_integrity"],
            "business_calls":sum(e["action"]!="agent_message" for e in trace),"sha256":{name:digest(destination/name) for name in files.values()}}
    if mode=="model":
        model,usage=load_json(destination/"model.json"),load_json(destination/"usage.json")
        result.update(model=model["model"],effort=model["effort"],input_tokens=usage["input_tokens"],
                      cached_input_tokens=usage["cached_input_tokens"],output_tokens=usage["output_tokens"])
    save_json(destination/"run.json",result)
    if (mode=="oracle" and (not verdict["pass"] or verdict["score"]!=100)) or (mode=="nop" and verdict["pass"]):
        raise RuntimeError("Deterministic native control did not return its intended outcome")
    return result


def execute(family, workspace):
    freeze=load_json(ROOT/"quality"/family/"freeze.json")
    for name, sha in freeze["files"].items():
        if digest(ROOT/name)!=sha:
            raise RuntimeError("Freeze mismatch: "+name)
    work=workspace.resolve()/family
    work.mkdir(parents=True,exist_ok=False)
    path=work/"tasks"/family
    with staged(family,"eval-1") as task:
        shutil.copytree(task,path)
    seed_hash=digest(path/"environment/data/seed.json")
    truth_hash=digest(path/"tests/expected.json")
    env=dict(os.environ,PYTHONPATH=os.pathsep.join((str(ROOT),str(ROOT/"tools"),os.environ.get("PYTHONPATH",""))))
    def run(mode,force=False):
        agent={"oracle":"oracle","nop":"nop","model":"tools.harbor_model:ProcurementCodexAgent"}[mode]
        cmd=["harbor","run","-p",str(path),"-a",agent,"-k","1","-n","1","--max-retries","0","--jobs-dir",str(work/"jobs"),"--job-name",mode,"--quiet","--yes"]
        if force:
            cmd.append("--force-build")
        if mode=="model":
            cmd.extend(["-m","openai/gpt-6.2-astra"])
        with (work/(mode+"-local.log")).open("w") as log:
            subprocess.run(cmd,env=env,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
        dest=ROOT/"quality"/("harbor-model" if mode=="model" else "harbor")/family/mode/"trial-1"
        summary=collect(work/"jobs"/mode,dest,family,mode,freeze,seed_hash,truth_hash)
        print(family,mode,summary["pass"],summary["score"],summary["business_calls"],flush=True)
    run("oracle",True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs=[pool.submit(run,mode) for mode in ("nop","model")]
        for job in jobs:
            job.result()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("family",choices=FAMILIES)
    p.add_argument("--workspace",type=Path,required=True,help="Fresh writable Docker mount for temporary native jobs")
    a=p.parse_args()
    execute(a.family,a.workspace)
